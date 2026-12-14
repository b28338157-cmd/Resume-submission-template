#!/usr/bin/env python3
"""Unit test suite for delivery-method/scripts/jobctl.py (zero external dependencies)."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "jobctl.py"


def run_cli(*args: str) -> tuple[int, dict]:
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    payload = json.loads(proc.stdout) if proc.stdout.strip() else {}
    return proc.returncode, payload


class TestJobCtl(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_01_preflight_and_circuit_breaker(self) -> None:
        rc, res = run_cli("preflight", "--base-dir", str(self.base), "--window", "早窗09:30-11:30", "--date", "2026-12-14")
        self.assertEqual(rc, 0)
        self.assertTrue(res["ok"])
        self.assertEqual(res["data"]["remaining_daily"], 30)

        # Trip P0 circuit breaker
        rc, res = run_cli("trip-breaker", "--base-dir", str(self.base), "--platform", "BOSS", "--reason", "触发滑块验证")
        self.assertEqual(rc, 0)
        self.assertEqual(res["code"], "BREAKER_TRIPPED")

        # Subsequent preflight MUST be hard-blocked with exit 2
        rc, res = run_cli("preflight", "--base-dir", str(self.base), "--window", "午窗14:00-16:00", "--date", "2026-12-14")
        self.assertEqual(rc, 2)
        self.assertEqual(res["code"], "P0_CIRCUIT_BREAKER_ACTIVE")

        # Reset breaker restores access
        rc, res = run_cli("reset-breaker", "--base-dir", str(self.base), "--note", "人工已过滑块并冷却24h")
        self.assertEqual(rc, 0)
        rc, res = run_cli("preflight", "--base-dir", str(self.base), "--window", "午窗14:00-16:00", "--date", "2026-12-14")
        self.assertEqual(rc, 0)

    def test_02_negative_context_jd_filter_and_three_table_dedup(self) -> None:
        # Negative context: "非外包、拒绝大小周" must NOT false-positive
        rc, res = run_cli(
            "check-dup",
            "--base-dir",
            str(self.base),
            "--company",
            "示例科技A",
            "--job-title",
            "活动策划",
            "--jd-text",
            "我们是品牌自研市场团队，非外包、不涉及驻场，真双休拒绝大小周。",
        )
        self.assertEqual(rc, 0, msg=res)
        self.assertEqual(res["code"], "CLEAR")

        # True red flag: "驻场外包" must be blocked
        rc, res = run_cli(
            "check-dup",
            "--base-dir",
            str(self.base),
            "--company",
            "某外包公司",
            "--job-title",
            "AI产品经理",
            "--jd-text",
            "本岗位为银行驻场外包项目，能接受大小周。",
        )
        self.assertEqual(rc, 2)
        self.assertEqual(res["code"], "JD_RED_FLAG_DETECTED")

        # Log blacklisted skip -> dynamic company blacklist blocks different job title at same company
        rc, _ = run_cli(
            "log-skip",
            "--base-dir",
            str(self.base),
            "--platform",
            "BOSS",
            "--search-keyword",
            "AI产品经理",
            "--company",
            "示例异常公司",
            "--job-title",
            "品牌策划",
            "--skip-reason",
            "背调异常",
            "--date",
            "2026-12-14",
        )
        self.assertEqual(rc, 0)

        rc, res = run_cli(
            "check-dup",
            "--base-dir",
            str(self.base),
            "--company",
            "示例异常公司",
            "--job-title",
            "高级策划经理",
        )
        self.assertEqual(rc, 2)
        self.assertEqual(res["code"], "COMPANY_BLACKLISTED")

    def test_03_lint_text_cliches_privacy_and_adjacent_dedup(self) -> None:
        # Banned cliché + tilde + foreign tool
        rc, res = run_cli(
            "lint-text",
            "--kind",
            "greeting",
            "--text",
            "您好，对贵司岗位深度契合~我用ChatGPT赋能业务闭环，期待您的回复。",
        )
        self.assertEqual(rc, 2)
        rules = {i["rule"] for i in res["data"]["issues"]}
        self.assertIn("BANNED_CLICHE", rules)
        self.assertIn("BANNED_TILDE", rules)
        self.assertIn("BANNED_FOREIGN_TOOL", rules)

        # Info card privacy leak
        rc, res = run_cli(
            "lint-text",
            "--kind",
            "l2_info_card",
            "--text",
            "刚发简历了，我原薪资10K，住在阳光小区3号楼，随时可到岗。",
        )
        self.assertEqual(rc, 2)
        rules = {i["rule"] for i in res["data"]["issues"]}
        self.assertIn("INFO_CARD_PRIVACY_LEAK", rules)

        # Valid greeting passes
        g1 = "您好，看您在招AI应用产品，挺对口的。我独立用扣子和Dify做过2款已上线AI产品，做过RAG防幻觉和控本限流，已离职随时到岗，方便发份简历给您看看吗？"
        rc, res = run_cli("lint-text", "--base-dir", str(self.base), "--kind", "greeting", "--text", g1, "--date", "2026-12-14")
        self.assertEqual(rc, 0, msg=res)

    def test_04_two_stage_pool_commit_cooldown_and_adjacent_block(self) -> None:
        # Stage A: add 2 jobs to pool (A tier 80, S tier 90)
        rc, _ = run_cli(
            "pool-add",
            "--base-dir",
            str(self.base),
            "--platform",
            "BOSS",
            "--search-keyword",
            "AI产品经理",
            "--company",
            "测试公司A",
            "--job-title",
            "B端产品经理",
            "--salary-range",
            "10-14K",
            "--hr-activity",
            "今日活跃",
            "--match-tier",
            "A",
            "--match-score",
            "80",
            "--date",
            "2026-12-14",
        )
        self.assertEqual(rc, 0)

        rc, _ = run_cli(
            "pool-add",
            "--base-dir",
            str(self.base),
            "--platform",
            "BOSS",
            "--search-keyword",
            "AI产品经理",
            "--company",
            "测试公司S",
            "--job-title",
            "AI应用产品经理",
            "--salary-range",
            "12-16K",
            "--hr-activity",
            "刚刚活跃",
            "--match-tier",
            "S",
            "--match-score",
            "90",
            "--date",
            "2026-12-14",
        )
        self.assertEqual(rc, 0)

        # pool-next must return S tier first
        rc, res = run_cli("pool-next", "--base-dir", str(self.base), "--limit", "5")
        self.assertEqual(rc, 0)
        self.assertEqual(res["data"]["jobs"][0]["company"], "测试公司S")

        # Stage B: commit delivery 1
        g1 = "您好，看您在招AI应用产品，挺对口的。我独立用扣子和Dify做过2款已上线AI产品，做过RAG防幻觉和控本限流，已离职随时到岗，方便发份简历给您看看吗？"
        rc, res = run_cli(
            "commit-delivery",
            "--base-dir",
            str(self.base),
            "--window",
            "早窗09:30-11:30",
            "--platform",
            "BOSS",
            "--search-keyword",
            "AI产品经理",
            "--company",
            "测试公司S",
            "--job-title",
            "AI应用产品经理",
            "--hr-name",
            "张女士",
            "--salary-range",
            "12-16K",
            "--hr-activity",
            "刚刚活跃",
            "--match-tier",
            "S",
            "--match-score",
            "90",
            "--resume-version",
            "版本A_AI",
            "--opening-style",
            "骨架A-痛点直切",
            "--greeting-sent",
            g1,
            "--jd-key-needs",
            "RAG;Agent;控本",
            "--due-diligence",
            "工商正常/无异常",
            "--jd-body",
            "# 测试公司S - AI应用产品经理\n完整JD测试快照。",
            "--date",
            "2026-12-14",
            "--now",
            "2026-12-14 09:40:00",
        )
        self.assertEqual(rc, 0, msg=res)
        self.assertTrue(res["data"]["pool_updated"])
        self.assertIn("[12-16K] | [工商正常/无异常] | [90/S档] | [版本A_AI] | [已写CSV第2行]", res["data"]["echo_line"])
        self.assertTrue(Path(res["data"]["archive_path"]).is_file())

        # Cooldown block if next delivery is only 5 seconds later
        g2_dup_head = "您好，看您在招品牌策划，之前主导过3场商业快闪和线上大促全案，单场曝光80万，已离职随时到岗，方便发份简历给您看看吗？"
        rc, res = run_cli(
            "commit-delivery",
            "--base-dir",
            str(self.base),
            "--window",
            "早窗09:30-11:30",
            "--platform",
            "BOSS",
            "--search-keyword",
            "AI产品经理",
            "--company",
            "测试公司A",
            "--job-title",
            "B端产品经理",
            "--salary-range",
            "10-14K",
            "--hr-activity",
            "今日活跃",
            "--match-tier",
            "A",
            "--match-score",
            "80",
            "--resume-version",
            "版本B_传统BG",
            "--opening-style",
            "骨架C-政企共鸣",
            "--greeting-sent",
            g2_dup_head,
            "--date",
            "2026-12-14",
            "--now",
            "2026-12-14 09:40:05",
        )
        self.assertEqual(rc, 2)
        self.assertEqual(res["code"], "COOLDOWN_ACTIVE")

        # After 30s cooldown, adjacent head8 + tail duplicate MUST be blocked
        rc, res = run_cli(
            "commit-delivery",
            "--base-dir",
            str(self.base),
            "--window",
            "早窗09:30-11:30",
            "--platform",
            "BOSS",
            "--search-keyword",
            "AI产品经理",
            "--company",
            "测试公司A",
            "--job-title",
            "B端产品经理",
            "--salary-range",
            "10-14K",
            "--hr-activity",
            "今日活跃",
            "--match-tier",
            "A",
            "--match-score",
            "80",
            "--resume-version",
            "版本B_传统BG",
            "--opening-style",
            "骨架C-政企共鸣",
            "--greeting-sent",
            g2_dup_head,
            "--date",
            "2026-12-14",
            "--now",
            "2026-12-14 09:40:30",
        )
        self.assertEqual(rc, 2)
        self.assertEqual(res["code"], "GREETING_LINT_FAILED")
        rules = {i["rule"] for i in res["data"]["issues"]}
        self.assertIn("ADJACENT_HEAD8_DUPLICATE", rules)
        self.assertIn("ADJACENT_TAIL_DUPLICATE", rules)

        # Distinct greeting passes!
        g2_ok = "张老师好，看到活动策划岗，我之前主导过3场商业快闪和品牌大促全案，单场预算30万做到核销率提升25%，随时可到岗，方便交流下吗？"
        rc, res = run_cli(
            "commit-delivery",
            "--base-dir",
            str(self.base),
            "--window",
            "早窗09:30-11:30",
            "--platform",
            "BOSS",
            "--search-keyword",
            "AI产品经理",
            "--company",
            "测试公司A",
            "--job-title",
            "B端产品经理",
            "--salary-range",
            "10-14K",
            "--hr-activity",
            "今日活跃",
            "--match-tier",
            "A",
            "--match-score",
            "80",
            "--resume-version",
            "版本B_传统BG",
            "--opening-style",
            "骨架C-政企共鸣",
            "--greeting-sent",
            g2_ok,
            "--date",
            "2026-12-14",
            "--now",
            "2026-12-14 09:40:30",
        )
        self.assertEqual(rc, 0, msg=res)
        self.assertEqual(res["data"]["delivered_today"], 2)

        # Update reply (Mode B) and test 48h wakeup + funnel report (Mode C)
        rc, res = run_cli(
            "update-reply",
            "--base-dir",
            str(self.base),
            "--company",
            "测试公司S",
            "--status",
            "已发简历",
            "--reply-at",
            "2026-12-14 10:15",
            "--committed-facts",
            "发版本A; 报AI 10-13K",
            "--notes",
            "HR已收简历",
        )
        self.assertEqual(rc, 0, msg=res)

        rc, res = run_cli("funnel-report", "--base-dir", str(self.base), "--now", "2026-12-16 10:30:00")
        self.assertEqual(rc, 0, msg=res)
        self.assertEqual(res["data"]["total_delivered"], 2)
        self.assertEqual(res["data"]["wakeup_due_count"], 1)
        self.assertEqual(res["data"]["wakeup_due"][0]["company"], "测试公司S")

    def test_05_custom_profile_rules_for_planning_role(self) -> None:
        # Custom profile_rules.json for a 策划 (Planning) candidate
        (self.base / "profile_rules.json").write_text(
            json.dumps(
                {
                    "extra_red_flags": ["纯地推", "无责底薪3000"],
                    "extra_banned_words": ["鄙人"],
                    "check_foreign_tools": False,
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        rc, res = run_cli(
            "check-dup",
            "--base-dir",
            str(self.base),
            "--company",
            "某地推公司",
            "--job-title",
            "活动策划",
            "--jd-text",
            "需要周末纯地推发传单，无责底薪3000加提成。",
        )
        self.assertEqual(rc, 2)
        self.assertEqual(res["code"], "JD_RED_FLAG_DETECTED")

        # check_foreign_tools=False allows mentioning Photoshop/Midjourney if desired, while custom banned word blocks
        rc, res = run_cli(
            "lint-text",
            "--base-dir",
            str(self.base),
            "--kind",
            "greeting",
            "--text",
            "您好，看到活动策划岗，鄙人之前用Midjourney辅助做过3场品牌快闪视觉提案，单场曝光80万，随时到岗方便看下作品吗？",
        )
        self.assertEqual(rc, 2)
        rules = {i["rule"] for i in res["data"]["issues"]}
        self.assertIn("BANNED_CLICHE", rules)
        self.assertNotIn("BANNED_FOREIGN_TOOL", rules)


if __name__ == "__main__":
    unittest.main()
