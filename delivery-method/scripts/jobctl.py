#!/usr/bin/env python3
"""
jobctl.py — Resume-submission 确定性执行引擎与风控硬闸门（零外部依赖，Win / macOS 通吃）。

把 AGENTS.md / 01~03 SOP 中的软规范变成不可绕过的代码硬约束：
- P0 全局熔断锁（circuit_breaker.json）：触发后自动阻断后续所有定时/手动任务，直至人工复位
- 三表联合去重（job_pool.csv / delivery_log.csv / skipped_log.csv）+ 公司级黑名单 + 否定语境防误杀
- 日配额（默认30）/ 窗配额（默认12）/ 最小发送冷却间隔（默认15s）硬锁
- 话术与 L2 回复质检（禁用词、波浪号、国外AI工具名、信息卡隐私泄露、相邻2岗前8字与结尾问句去重）
- 两阶段短链路微批（pool-add / pool-next --limit 5）+ 四表一档原子落盘（commit-delivery）
- 精确漏斗转化统计、搜索词垃圾率、骨架 A/B/C 转化榜与 48h 唤醒队列（funnel-report）

退出码规范：
  0 — 执行成功 / 校验通过
  2 — 命中风控/业务硬闸门被拦截（JSON 输出 code 与 error 原因）
  1 — 参数错误或运行时异常
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

# Ensure UTF-8 stdout/stderr on Windows consoles
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8")
        except Exception:
            pass

JOB_POOL_FIELDS = [
    "found_date",
    "platform",
    "search_keyword",
    "company",
    "job_title",
    "salary_range",
    "hr_activity",
    "match_tier",
    "match_score",
    "job_url",
    "pool_status",
]

DELIVERY_LOG_FIELDS = [
    "date",
    "window",
    "platform",
    "search_keyword",
    "company",
    "job_title",
    "hr_name",
    "salary_range",
    "hr_activity",
    "match_tier",
    "match_score",
    "resume_version",
    "opening_style",
    "greeting_sent",
    "jd_key_needs",
    "status",
    "last_reply_at",
    "followup_48h",
    "committed_facts",
    "notes",
]

SKIPPED_LOG_FIELDS = [
    "date",
    "platform",
    "search_keyword",
    "company",
    "job_title",
    "skip_reason",
]

VALID_SKIP_REASONS = {
    "外包驻场",
    "销售招商",
    "大小周单休",
    "薪资不达标",
    "远郊排除",
    "僵尸岗",
    "背调异常",
    "B级低分",
    "技术硬卡",
}

COMPANY_BLACKLIST_REASONS = {"背调异常", "外包驻场", "大小周单休", "销售招商"}

VALID_STATUSES = {
    "已投递",
    "未读",
    "已读未回",
    "索要简历",
    "已发简历",
    "待人工接管",
    "约面",
    "面试中",
    "不合适",
}

BANNED_CLICHES = [
    "贵司",
    "非常荣幸",
    "深耕",
    "深度契合",
    "赋能",
    "抓手",
    "闭环",
    "衷心希望",
    "期待您的回复",
    "我对贵岗位非常感兴趣",
]

BANNED_FOREIGN_TOOLS = [
    "chatgpt",
    "openai",
    "claude",
    "antigravity",
    "cursor",
    "gemini",
    "midjourney",
    "copilot",
]

INFO_CARD_FORBIDDEN = [
    "原薪",
    "上家薪资",
    "期望薪资",
    "目前薪资",
    "底薪",
    "小区",
    "号楼",
    "单元",
]

JD_RED_FLAGS = [
    "外包",
    "驻场",
    "劳务派遣",
    "大小周",
    "单休",
    "月休6天",
    "单双休",
    "纯销售",
    "电销",
    "招商",
    "底薪4000",
]

NEGATION_PREFIXES = (
    "非",
    "不是",
    "无",
    "不涉及",
    "拒绝",
    "严禁",
    "绝非",
    "告别",
    "无需",
    "不用",
    "没有",
    "并非",
)


def now_local() -> dt.datetime:
    return dt.datetime.now()


def today_str(override: str | None = None) -> str:
    return override if override else now_local().strftime("%Y-%m-%d")


def now_ts_str(override: str | None = None) -> str:
    return override if override else now_local().strftime("%Y-%m-%d %H:%M:%S")


def normalize_key(text: str) -> str:
    s = (text or "").strip().lower()
    s = re.sub(r"[\s·•\-_()（）【】\[\]]+", "", s)
    return s


def emit(ok: bool, code: str, data: Any = None, error: str | None = None, exit_code: int = 0) -> int:
    payload: dict[str, Any] = {"ok": ok, "code": code}
    if data is not None:
        payload["data"] = data
    if error is not None:
        payload["error"] = error
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return exit_code


def resolve_delivery_dir(args: argparse.Namespace) -> Path:
    if getattr(args, "base_dir", None):
        return Path(args.base_dir).resolve()
    if not getattr(args, "candidate", None):
        raise ValueError("必须提供 --candidate <姓名> 或 --base-dir <目录路径>")
    repo_root = Path(__file__).resolve().parents[2]
    return repo_root / "candidates" / args.candidate / "delivery"


def ensure_csv(path: Path, fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        write_csv_atomic(path, fieldnames, [])


def read_csv_rows(path: Path, fieldnames: list[str]) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows: list[dict[str, str]] = []
        for row in reader:
            cleaned = {k: (row.get(k) or "").strip() for k in fieldnames}
            if any(cleaned.values()):
                rows.append(cleaned)
        return rows


def write_csv_atomic(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})
    os.replace(tmp, path)


def write_json_atomic(path: Path, obj: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def read_breaker(delivery_dir: Path) -> dict[str, Any]:
    path = delivery_dir / "circuit_breaker.json"
    if not path.exists():
        return {"active": False}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {"active": True, "reason": "circuit_breaker.json 损坏，出于安全默认阻断"}


def parse_timestamp(ts: str) -> dt.datetime | None:
    ts = (ts or "").strip()
    if not ts:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(ts, fmt)
        except ValueError:
            continue
    return None


def load_profile_rules(delivery_dir: Path | None) -> dict[str, Any]:
    """Load optional per-candidate rules from ../profile_rules.json (or delivery_dir/profile_rules.json)."""
    if delivery_dir is None:
        return {}
    for candidate_path in (delivery_dir.parent / "profile_rules.json", delivery_dir / "profile_rules.json"):
        if candidate_path.is_file():
            try:
                return json.loads(candidate_path.read_text(encoding="utf-8"))
            except Exception:
                return {}
    return {}


def scan_jd_red_flags(jd_text: str, extra_flags: list[str] | None = None) -> list[dict[str, str]]:
    """Negative-context-aware JD red-flag scanner (avoids false positives like '非外包/不是外包')."""
    hits: list[dict[str, str]] = []
    if not jd_text:
        return hits
    all_flags = list(dict.fromkeys(JD_RED_FLAGS + (extra_flags or [])))
    for kw in all_flags:
        for m in re.finditer(re.escape(kw), jd_text, flags=re.IGNORECASE):
            start = max(0, m.start() - 6)
            prefix = jd_text[start : m.start()]
            if any(prefix.endswith(neg) or neg in prefix[-5:] for neg in NEGATION_PREFIXES):
                continue
            snippet = jd_text[max(0, m.start() - 10) : min(len(jd_text), m.end() + 10)].replace("\n", " ")
            hits.append({"keyword": kw, "snippet": snippet})
            break
    return hits


def extract_ending_clause(text: str) -> str:
    s = (text or "").strip()
    parts = [p.strip() for p in re.split(r"[。！？!?，,\n]+", s) if p.strip()]
    return parts[-1] if parts else s


def lint_message(
    kind: str,
    text: str,
    recent_boss_greetings: list[str] | None = None,
    rules: dict[str, Any] | None = None,
) -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []
    rules = rules or {}
    t = (text or "").strip()
    if not t:
        return [{"rule": "EMPTY_TEXT", "detail": "文本不能为空"}]

    # Banned clichés (default + user custom)
    for word in list(dict.fromkeys(BANNED_CLICHES + list(rules.get("extra_banned_words", [])))):
        if word in t:
            issues.append({"rule": "BANNED_CLICHE", "detail": f"命中禁用客套词: {word}"})

    # Banned punctuation
    if "~" in t or "～" in t:
        issues.append({"rule": "BANNED_TILDE", "detail": "禁止使用波浪号 ~ / ～"})
    if "!!" in t or "！！" in t:
        issues.append({"rule": "BANNED_EXCLAMATION", "detail": "禁止感叹号堆砌"})

    # Optional banned tool names (configurable via profile_rules.json; default list can be disabled via check_foreign_tools: false)
    if rules.get("check_foreign_tools", True):
        banned_tools = rules.get("banned_tools", BANNED_FOREIGN_TOOLS)
        lower_t = t.lower()
        for tool in banned_tools:
            if re.search(rf"(?<![a-z]){re.escape(str(tool).lower())}(?![a-z])", lower_t):
                issues.append({"rule": "BANNED_FOREIGN_TOOL", "detail": f"对外口径禁止提工具词: {tool}"})

    length = len(t)
    if kind == "greeting":
        if length < 45 or length > 105:
            issues.append(
                {
                    "rule": "LENGTH_OUT_OF_RANGE",
                    "detail": f"BOSS开场白建议55-90字（硬阈值45-105字），当前 {length} 字",
                }
            )
        # Adjacent 2-job anti-duplication
        if recent_boss_greetings:
            head_norm = re.sub(r"[\s，,。！？!?：:]+", "", t)[:6]
            tail_clause = extract_ending_clause(t)
            for idx, prev in enumerate(recent_boss_greetings[-2:], start=1):
                prev_s = prev.strip()
                if not prev_s:
                    continue
                prev_head = re.sub(r"[\s，,。！？!?：:]+", "", prev_s)[:6]
                if head_norm and prev_head == head_norm:
                    issues.append(
                        {
                            "rule": "ADJACENT_HEAD8_DUPLICATE",
                            "detail": f"与最近第{idx}条开场白开头高度重复: '{head_norm}'",
                        }
                    )
                prev_tail = extract_ending_clause(prev_s)
                if tail_clause and prev_tail and tail_clause == prev_tail:
                    issues.append(
                        {
                            "rule": "ADJACENT_TAIL_DUPLICATE",
                            "detail": f"与最近第{idx}条开场白结尾问句重复: '{tail_clause}'",
                        }
                    )
    elif kind == "wakeup_48h":
        if length < 25 or length > 75:
            issues.append(
                {
                    "rule": "LENGTH_OUT_OF_RANGE",
                    "detail": f"48h二次唤醒建议40-60字（硬阈值25-75字），当前 {length} 字",
                }
            )
    elif kind == "l2_info_card":
        for bad in INFO_CARD_FORBIDDEN:
            if bad in t:
                issues.append({"rule": "INFO_CARD_PRIVACY_LEAK", "detail": f"基础信息卡严禁包含: {bad}"})
    elif kind == "l2_reply":
        for bad in ("小区", "号楼", "单元", "身份证", "银行卡"):
            if bad in t:
                issues.append({"rule": "L2_PRIVACY_REDLINE", "detail": f"L2自动回复命中隐私红线词: {bad}"})

    return issues


def check_preflight_state(
    delivery_dir: Path,
    today: str,
    window: str,
    daily_cap: int,
    window_cap: int,
    min_interval_sec: int,
    now_dt: dt.datetime,
) -> tuple[bool, str, dict[str, Any], str | None]:
    breaker = read_breaker(delivery_dir)
    if breaker.get("active"):
        return (
            False,
            "P0_CIRCUIT_BREAKER_ACTIVE",
            {"breaker": breaker},
            f"P0 全局熔断锁激活中（原因: {breaker.get('reason', '未知')}），禁止继续执行，请人工排查后运行 reset-breaker。",
        )

    delivery_rows = read_csv_rows(delivery_dir / "delivery_log.csv", DELIVERY_LOG_FIELDS)
    pool_rows = read_csv_rows(delivery_dir / "job_pool.csv", JOB_POOL_FIELDS)

    today_rows = [r for r in delivery_rows if r.get("date") == today]
    window_rows = [r for r in today_rows if window and r.get("window") == window]

    # Cooldown check using last_reply_at or state timestamp
    cooldown_remaining = 0
    last_sent_ts: dt.datetime | None = None
    state_file = delivery_dir / ".jobctl_state.json"
    if state_file.exists():
        try:
            st = json.loads(state_file.read_text(encoding="utf-8"))
            last_sent_ts = parse_timestamp(st.get("last_delivery_at", ""))
        except Exception:
            last_sent_ts = None

    if last_sent_ts is not None and min_interval_sec > 0:
        elapsed = (now_dt - last_sent_ts).total_seconds()
        if 0 <= elapsed < min_interval_sec:
            cooldown_remaining = int(round(min_interval_sec - elapsed))

    pool_pending = sum(1 for r in pool_rows if r.get("pool_status") == "待投递")
    remaining_daily = max(0, daily_cap - len(today_rows))
    remaining_window = max(0, window_cap - len(window_rows)) if window else remaining_daily

    data = {
        "date": today,
        "window": window or "(未指定)",
        "delivered_today": len(today_rows),
        "daily_cap": daily_cap,
        "remaining_daily": remaining_daily,
        "delivered_in_window": len(window_rows),
        "window_cap": window_cap,
        "remaining_window": remaining_window,
        "cooldown_remaining_sec": cooldown_remaining,
        "pool_pending_count": pool_pending,
        "breaker_active": False,
    }

    if remaining_daily <= 0:
        return False, "DAILY_CAP_REACHED", data, f"今日已投递 {len(today_rows)} 个，已达日上限 {daily_cap}，硬拦截停止。"
    if window and remaining_window <= 0:
        return False, "WINDOW_CAP_REACHED", data, f"当前窗口 {window} 已投递 {len(window_rows)} 个，已达窗口上限 {window_cap}。"
    if cooldown_remaining > 0:
        return False, "COOLDOWN_ACTIVE", data, f"距上次发送间隔不足 {min_interval_sec}s，请再等待 {cooldown_remaining}s。"

    return True, "PREFLIGHT_OK", data, None


def cmd_preflight(args: argparse.Namespace) -> int:
    delivery_dir = resolve_delivery_dir(args)
    ok, code, data, err = check_preflight_state(
        delivery_dir=delivery_dir,
        today=today_str(args.date),
        window=args.window or "",
        daily_cap=args.daily_cap,
        window_cap=args.window_cap,
        min_interval_sec=args.min_interval_sec,
        now_dt=parse_timestamp(args.now) or now_local(),
    )
    return emit(ok, code, data=data, error=err, exit_code=0 if ok else 2)


def run_dup_check(
    delivery_dir: Path,
    company: str,
    job_title: str,
    jd_text: str = "",
) -> tuple[bool, str, dict[str, Any], str | None]:
    c_key = normalize_key(company)
    j_key = normalize_key(job_title)

    delivery_rows = read_csv_rows(delivery_dir / "delivery_log.csv", DELIVERY_LOG_FIELDS)
    pool_rows = read_csv_rows(delivery_dir / "job_pool.csv", JOB_POOL_FIELDS)
    skip_rows = read_csv_rows(delivery_dir / "skipped_log.csv", SKIPPED_LOG_FIELDS)

    for table_name, rows in (
        ("delivery_log.csv", delivery_rows),
        ("job_pool.csv", pool_rows),
        ("skipped_log.csv", skip_rows),
    ):
        for r in rows:
            if normalize_key(r["company"]) == c_key and normalize_key(r["job_title"]) == j_key:
                return (
                    False,
                    "DUPLICATE_JOB",
                    {"matched_table": table_name, "company": company, "job_title": job_title},
                    f"三表去重拦截：{company} - {job_title} 已存在于 {table_name}，列表页直接跳过不点详情。",
                )

    for r in skip_rows:
        if normalize_key(r["company"]) == c_key and r.get("skip_reason") in COMPANY_BLACKLIST_REASONS:
            return (
                False,
                "COMPANY_BLACKLISTED",
                {"company": company, "skip_reason": r["skip_reason"], "date": r["date"]},
                f"公司级动态黑名单拦截：{company} 曾因「{r['skip_reason']}」被排雷，禁止再次投递。",
            )

    rules = load_profile_rules(delivery_dir)
    red_flags = scan_jd_red_flags(jd_text, extra_flags=rules.get("extra_red_flags", []))
    if red_flags:
        return (
            False,
            "JD_RED_FLAG_DETECTED",
            {"company": company, "job_title": job_title, "red_flags": red_flags},
            f"JD 排雷词命中（已排除否定语境）: {[h['keyword'] for h in red_flags]}",
        )

    company_warning = any(normalize_key(r["company"]) == c_key for r in delivery_rows)
    return (
        True,
        "CLEAR",
        {
            "company": company,
            "job_title": job_title,
            "company_already_delivered_other_role": company_warning,
            "red_flags": [],
        },
        None,
    )


def cmd_check_dup(args: argparse.Namespace) -> int:
    delivery_dir = resolve_delivery_dir(args)
    jd_text = args.jd_text or ""
    if args.jd_file:
        jd_text = Path(args.jd_file).read_text(encoding="utf-8")
    ok, code, data, err = run_dup_check(delivery_dir, args.company, args.job_title, jd_text)
    return emit(ok, code, data=data, error=err, exit_code=0 if ok else 2)


def cmd_lint_text(args: argparse.Namespace) -> int:
    text = args.text or ""
    if args.text_file:
        text = Path(args.text_file).read_text(encoding="utf-8")
    recent_boss: list[str] = []
    rules: dict[str, Any] = {}
    if args.candidate or args.base_dir:
        delivery_dir = resolve_delivery_dir(args)
        rules = load_profile_rules(delivery_dir)
        if args.kind == "greeting":
            rows = read_csv_rows(delivery_dir / "delivery_log.csv", DELIVERY_LOG_FIELDS)
            t_day = today_str(args.date)
            recent_boss = [
                r["greeting_sent"]
                for r in rows
                if r.get("date") == t_day and r.get("platform", "").upper() == "BOSS" and r.get("greeting_sent")
            ]
    issues = lint_message(args.kind, text, recent_boss, rules=rules)
    if issues:
        return emit(
            False,
            "LINT_FAILED",
            data={"kind": args.kind, "length": len(text.strip()), "issues": issues},
            error=f"文本质检未通过（共 {len(issues)} 项违规）",
            exit_code=2,
        )
    return emit(True, "LINT_PASSED", data={"kind": args.kind, "length": len(text.strip())})


def cmd_pool_add(args: argparse.Namespace) -> int:
    delivery_dir = resolve_delivery_dir(args)
    if args.match_tier not in ("S", "A") or args.match_score < 75:
        return emit(
            False,
            "TIER_BELOW_THRESHOLD",
            error="仅 S/A 级（评分 >= 75）允许入池，低分岗请调用 log-skip。",
            exit_code=2,
        )
    ok, code, dup_data, err = run_dup_check(delivery_dir, args.company, args.job_title)
    if not ok:
        return emit(False, code, data=dup_data, error=err, exit_code=2)

    pool_path = delivery_dir / "job_pool.csv"
    rows = read_csv_rows(pool_path, JOB_POOL_FIELDS)
    new_row = {
        "found_date": today_str(args.date),
        "platform": args.platform,
        "search_keyword": args.search_keyword,
        "company": args.company,
        "job_title": args.job_title,
        "salary_range": args.salary_range,
        "hr_activity": args.hr_activity,
        "match_tier": args.match_tier,
        "match_score": str(args.match_score),
        "job_url": args.job_url or "",
        "pool_status": "待投递",
    }
    rows.append(new_row)
    write_csv_atomic(pool_path, JOB_POOL_FIELDS, rows)
    return emit(True, "POOL_ADDED", data={"row_number": len(rows) + 1, "record": new_row})


def cmd_pool_next(args: argparse.Namespace) -> int:
    delivery_dir = resolve_delivery_dir(args)
    pool_rows = read_csv_rows(delivery_dir / "job_pool.csv", JOB_POOL_FIELDS)
    pending = [r for r in pool_rows if r.get("pool_status") == "待投递"]
    if args.platform:
        pending = [r for r in pending if r.get("platform", "").upper() == args.platform.upper()]

    def sort_key(r: dict[str, str]) -> tuple[int, int, str]:
        tier_rank = 0 if r.get("match_tier") == "S" else 1
        try:
            score = -int(float(r.get("match_score") or 0))
        except ValueError:
            score = 0
        return (tier_rank, score, r.get("found_date", ""))

    pending.sort(key=sort_key)
    batch = pending[: args.limit]
    return emit(
        True,
        "BATCH_READY",
        data={"total_pending": len(pending), "batch_size": len(batch), "jobs": batch},
    )


def cmd_log_skip(args: argparse.Namespace) -> int:
    delivery_dir = resolve_delivery_dir(args)
    if args.skip_reason not in VALID_SKIP_REASONS:
        return emit(
            False,
            "INVALID_SKIP_REASON",
            error=f"非法跳过原因 '{args.skip_reason}'，允许值: {sorted(VALID_SKIP_REASONS)}",
            exit_code=1,
        )
    skip_path = delivery_dir / "skipped_log.csv"
    rows = read_csv_rows(skip_path, SKIPPED_LOG_FIELDS)
    c_key, j_key = normalize_key(args.company), normalize_key(args.job_title)
    for r in rows:
        if normalize_key(r["company"]) == c_key and normalize_key(r["job_title"]) == j_key:
            return emit(True, "SKIP_ALREADY_LOGGED", data={"company": args.company, "job_title": args.job_title})

    new_row = {
        "date": today_str(args.date),
        "platform": args.platform,
        "search_keyword": args.search_keyword,
        "company": args.company,
        "job_title": args.job_title,
        "skip_reason": args.skip_reason,
    }
    rows.append(new_row)
    write_csv_atomic(skip_path, SKIPPED_LOG_FIELDS, rows)
    return emit(True, "SKIP_LOGGED", data={"row_number": len(rows) + 1, "record": new_row})


def safe_filename(text: str) -> str:
    return re.sub(r'[\\/:*?"<>|\s]+', "_", (text or "").strip())[:40].strip("_") or "unnamed"


def cmd_commit_delivery(args: argparse.Namespace) -> int:
    delivery_dir = resolve_delivery_dir(args)
    t_day = today_str(args.date)
    now_dt = parse_timestamp(args.now) or now_local()

    # 1. Hard preflight check (P0 lock + daily cap + window cap + cooldown)
    ok, code, pf_data, err = check_preflight_state(
        delivery_dir=delivery_dir,
        today=t_day,
        window=args.window,
        daily_cap=args.daily_cap,
        window_cap=args.window_cap,
        min_interval_sec=args.min_interval_sec,
        now_dt=now_dt,
    )
    if not ok:
        return emit(False, code, data=pf_data, error=err, exit_code=2)

    # 2. Check delivery_log & skipped_log dup (note: job_pool match is expected and will be marked 已投递)
    delivery_path = delivery_dir / "delivery_log.csv"
    delivery_rows = read_csv_rows(delivery_path, DELIVERY_LOG_FIELDS)
    c_key, j_key = normalize_key(args.company), normalize_key(args.job_title)
    for r in delivery_rows:
        if normalize_key(r["company"]) == c_key and normalize_key(r["job_title"]) == j_key:
            return emit(
                False,
                "DUPLICATE_DELIVERY",
                error=f"重复投递拦截：{args.company} - {args.job_title} 已在 delivery_log.csv 中。",
                exit_code=2,
            )

    # 3. Greeting lint (mandatory for BOSS unless skipped explicitly for Zhilian direct apply)
    if args.platform.upper() == "BOSS" and not args.skip_lint:
        rules = load_profile_rules(delivery_dir)
        recent_boss = [
            r["greeting_sent"]
            for r in delivery_rows
            if r.get("date") == t_day and r.get("platform", "").upper() == "BOSS" and r.get("greeting_sent")
        ]
        issues = lint_message("greeting", args.greeting_sent or "", recent_boss, rules=rules)
        if issues:
            return emit(
                False,
                "GREETING_LINT_FAILED",
                data={"issues": issues},
                error="BOSS 开场白质检未通过，已拦截落盘",
                exit_code=2,
            )

    # 4. Append delivery_log.csv
    new_row = {
        "date": t_day,
        "window": args.window,
        "platform": args.platform,
        "search_keyword": args.search_keyword,
        "company": args.company,
        "job_title": args.job_title,
        "hr_name": args.hr_name or "",
        "salary_range": args.salary_range,
        "hr_activity": args.hr_activity,
        "match_tier": args.match_tier,
        "match_score": str(args.match_score),
        "resume_version": args.resume_version,
        "opening_style": args.opening_style,
        "greeting_sent": args.greeting_sent or "",
        "jd_key_needs": args.jd_key_needs or "",
        "status": args.status or "已投递",
        "last_reply_at": now_dt.strftime("%Y-%m-%d %H:%M"),
        "followup_48h": "未触发",
        "committed_facts": args.committed_facts or "",
        "notes": args.notes or "",
    }
    delivery_rows.append(new_row)
    write_csv_atomic(delivery_path, DELIVERY_LOG_FIELDS, delivery_rows)
    csv_line_no = len(delivery_rows) + 1  # including header

    # 5. Update job_pool.csv status -> 已投递 if present
    pool_path = delivery_dir / "job_pool.csv"
    pool_updated = False
    if pool_path.exists():
        pool_rows = read_csv_rows(pool_path, JOB_POOL_FIELDS)
        for r in pool_rows:
            if normalize_key(r["company"]) == c_key and normalize_key(r["job_title"]) == j_key:
                r["pool_status"] = "已投递"
                pool_updated = True
        if pool_updated:
            write_csv_atomic(pool_path, JOB_POOL_FIELDS, pool_rows)

    # 6. Write jd_archive snapshot if provided
    archive_path_str = ""
    jd_body = args.jd_body or ""
    if args.jd_snapshot_file:
        jd_body = Path(args.jd_snapshot_file).read_text(encoding="utf-8")
    if jd_body:
        archive_dir = delivery_dir / "jd_archive"
        archive_dir.mkdir(parents=True, exist_ok=True)
        fname = f"{t_day}_{safe_filename(args.company)}_{safe_filename(args.job_title)}.md"
        archive_file = archive_dir / fname
        archive_file.write_text(jd_body, encoding="utf-8")
        archive_path_str = str(archive_file)

    # 7. Persist last delivery timestamp for cooldown lock
    write_json_atomic(
        delivery_dir / ".jobctl_state.json",
        {"last_delivery_at": now_dt.strftime("%Y-%m-%d %H:%M:%S"), "last_company": args.company},
    )

    due_diligence = args.due_diligence or "背调已核"
    echo_line = (
        f"[{args.salary_range}] | [{due_diligence}] | "
        f"[{args.match_score}/{args.match_tier}档] | [{args.resume_version}] | [已写CSV第{csv_line_no}行]"
    )
    return emit(
        True,
        "DELIVERY_COMMITTED",
        data={
            "csv_row": csv_line_no,
            "pool_updated": pool_updated,
            "archive_path": archive_path_str,
            "echo_line": echo_line,
            "delivered_today": pf_data["delivered_today"] + 1,
        },
    )


def cmd_update_reply(args: argparse.Namespace) -> int:
    delivery_dir = resolve_delivery_dir(args)
    if args.status and args.status not in VALID_STATUSES:
        return emit(False, "INVALID_STATUS", error=f"非法状态 '{args.status}'", exit_code=1)

    delivery_path = delivery_dir / "delivery_log.csv"
    rows = read_csv_rows(delivery_path, DELIVERY_LOG_FIELDS)
    c_key = normalize_key(args.company)
    j_key = normalize_key(args.job_title) if args.job_title else ""

    matched_idx = -1
    for i in range(len(rows) - 1, -1, -1):
        r = rows[i]
        if normalize_key(r["company"]) == c_key and (not j_key or normalize_key(r["job_title"]) == j_key):
            matched_idx = i
            break

    if matched_idx < 0:
        return emit(
            False,
            "RECORD_NOT_FOUND",
            error=f"在 delivery_log.csv 中未找到 {args.company}，若为 HR 主动打招呼请先用 commit-delivery 建档。",
            exit_code=2,
        )

    rec = rows[matched_idx]
    if args.hr_name:
        rec["hr_name"] = args.hr_name
    if args.status:
        rec["status"] = args.status
    if args.followup_48h:
        rec["followup_48h"] = args.followup_48h
    rec["last_reply_at"] = args.reply_at or now_local().strftime("%Y-%m-%d %H:%M")
    if args.committed_facts:
        rec["committed_facts"] = (
            f"{rec['committed_facts']}; {args.committed_facts}" if rec["committed_facts"] else args.committed_facts
        )
    if args.notes:
        rec["notes"] = f"{rec['notes']} | {args.notes}" if rec["notes"] else args.notes

    write_csv_atomic(delivery_path, DELIVERY_LOG_FIELDS, rows)
    return emit(True, "REPLY_UPDATED", data={"csv_row": matched_idx + 2, "record": rec})


def cmd_trip_breaker(args: argparse.Namespace) -> int:
    delivery_dir = resolve_delivery_dir(args)
    payload = {
        "active": True,
        "level": "P0",
        "platform": args.platform,
        "reason": args.reason,
        "tripped_at": now_ts_str(args.now),
    }
    write_json_atomic(delivery_dir / "circuit_breaker.json", payload)

    notify_result = None
    if args.notify:
        script = Path(__file__).resolve().parent / "notify_dingtalk.py"
        if script.is_file():
            proc = subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "--level",
                    "P0",
                    "--title",
                    f"{args.platform} 触发全局风控熔断",
                    "--content",
                    f"- **触发原因**：{args.reason}\n- **熔断时间**：{payload['tripped_at']}\n- **状态**：已写入 circuit_breaker.json 硬锁，人工处理后执行 `jobctl.py reset-breaker` 恢复。",
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            notify_result = {"returncode": proc.returncode, "stdout": proc.stdout.strip(), "stderr": proc.stderr.strip()}

    return emit(True, "BREAKER_TRIPPED", data={"breaker": payload, "notify": notify_result})


def cmd_reset_breaker(args: argparse.Namespace) -> int:
    delivery_dir = resolve_delivery_dir(args)
    payload = {
        "active": False,
        "reset_at": now_ts_str(args.now),
        "note": args.note or "人工确认安全并解除熔断",
    }
    write_json_atomic(delivery_dir / "circuit_breaker.json", payload)
    return emit(True, "BREAKER_RESET", data={"breaker": payload})


def cmd_funnel_report(args: argparse.Namespace) -> int:
    delivery_dir = resolve_delivery_dir(args)
    delivery_rows = read_csv_rows(delivery_dir / "delivery_log.csv", DELIVERY_LOG_FIELDS)
    pool_rows = read_csv_rows(delivery_dir / "job_pool.csv", JOB_POOL_FIELDS)
    skip_rows = read_csv_rows(delivery_dir / "skipped_log.csv", SKIPPED_LOG_FIELDS)

    total = len(delivery_rows)
    unread = sum(1 for r in delivery_rows if r.get("status") in ("未读", "已投递"))
    read_plus = sum(
        1
        for r in delivery_rows
        if r.get("status") in ("已读未回", "索要简历", "已发简历", "待人工接管", "约面", "面试中", "不合适")
    )
    resume_req = sum(1 for r in delivery_rows if r.get("status") in ("索要简历", "已发简历", "待人工接管", "约面", "面试中"))
    interview = sum(1 for r in delivery_rows if r.get("status") in ("约面", "面试中"))

    unread_rate = round((unread / total) * 100, 1) if total else 0.0
    read_rate = round((read_plus / total) * 100, 1) if total else 0.0
    read_to_resume = round((resume_req / read_plus) * 100, 1) if read_plus else 0.0
    resume_to_interview = round((interview / resume_req) * 100, 1) if resume_req else 0.0

    warnings: list[str] = []
    if total >= 5 and unread_rate > 50:
        warnings.append(f"未读率 {unread_rate}% > 50%：收紧 HR 活跃度或调整投放窗口")
    if read_plus >= 5 and read_to_resume < 20:
        warnings.append(f"已读→索要简历率 {read_to_resume}% < 20%：优化开场白骨架与在线简历首屏")
    if resume_req >= 5 and resume_to_interview < 15:
        warnings.append(f"发简历→约面率 {resume_to_interview}% < 15%：优化附件简历与 JD 匹配度")

    # Keyword ROI & junk rate
    kw_stats: dict[str, dict[str, int]] = {}
    for r in pool_rows:
        kw = r.get("search_keyword") or "未标记"
        kw_stats.setdefault(kw, {"pool_sa": 0, "skipped": 0})["pool_sa"] += 1
    for r in skip_rows:
        kw = r.get("search_keyword") or "未标记"
        kw_stats.setdefault(kw, {"pool_sa": 0, "skipped": 0})["skipped"] += 1

    keyword_roi = []
    for kw, st in kw_stats.items():
        denom = st["pool_sa"] + st["skipped"]
        junk_rate = round((st["skipped"] / denom) * 100, 1) if denom else 0.0
        keyword_roi.append(
            {
                "search_keyword": kw,
                "pool_sa": st["pool_sa"],
                "skipped": st["skipped"],
                "junk_rate_pct": junk_rate,
                "alert_retire": denom >= 5 and junk_rate > 80.0,
            }
        )

    # Opening style conversion
    style_stats: dict[str, dict[str, int]] = {}
    for r in delivery_rows:
        st_name = r.get("opening_style") or "未标记"
        bucket = style_stats.setdefault(st_name, {"total": 0, "resume_or_better": 0, "interview": 0})
        bucket["total"] += 1
        if r.get("status") in ("索要简历", "已发简历", "待人工接管", "约面", "面试中"):
            bucket["resume_or_better"] += 1
        if r.get("status") in ("约面", "面试中"):
            bucket["interview"] += 1

    # 48h wakeup due list (>= 24h elapsed, status in 已读未回/已发简历, followup_48h == 未触发)
    now_dt = parse_timestamp(args.now) or now_local()
    wakeup_due = []
    for r in delivery_rows:
        if r.get("status") not in ("已读未回", "已发简历"):
            continue
        if r.get("followup_48h") not in ("", "未触发", "待唤醒"):
            continue
        ref_ts = parse_timestamp(r.get("last_reply_at") or r.get("date"))
        if ref_ts and (now_dt - ref_ts).total_seconds() >= 24 * 3600:
            wakeup_due.append(
                {
                    "company": r["company"],
                    "job_title": r["job_title"],
                    "hr_name": r["hr_name"],
                    "match_tier": r["match_tier"],
                    "status": r["status"],
                    "last_reply_at": r["last_reply_at"],
                }
            )

    report = {
        "total_delivered": total,
        "unread_rate_pct": unread_rate,
        "read_rate_pct": read_rate,
        "read_to_resume_pct": read_to_resume,
        "resume_to_interview_pct": resume_to_interview,
        "interview_count": interview,
        "pool_pending_count": sum(1 for r in pool_rows if r.get("pool_status") == "待投递"),
        "warnings": warnings,
        "keyword_roi": keyword_roi,
        "opening_style_stats": style_stats,
        "wakeup_due_count": len(wakeup_due),
        "wakeup_due": wakeup_due,
    }
    return emit(True, "FUNNEL_REPORT", data=report)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Resume-submission 确定性执行引擎与风控硬闸门")
    sub = p.add_subparsers(dest="command", required=True)

    def add_target_args(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("--candidate", help="候选人目录名（candidates/<姓名>）")
        sp.add_argument("--base-dir", help="直接指定 delivery 目录路径（用于测试或沙箱）")

    # preflight
    sp = sub.add_parser("preflight", help="执行前风控锁、日/窗配额与冷却检查")
    add_target_args(sp)
    sp.add_argument("--window", default="", help="当前投递窗口")
    sp.add_argument("--daily-cap", type=int, default=30)
    sp.add_argument("--window-cap", type=int, default=12)
    sp.add_argument("--min-interval-sec", type=int, default=15)
    sp.add_argument("--date", help="覆盖日期 YYYY-MM-DD（测试用）")
    sp.add_argument("--now", help="覆盖当前时间 YYYY-MM-DD HH:MM:SS（测试用）")
    sp.set_defaults(func=cmd_preflight)

    # check-dup
    sp = sub.add_parser("check-dup", help="三表联合去重 + 公司级黑名单 + 否定语境 JD 排雷")
    add_target_args(sp)
    sp.add_argument("--company", required=True)
    sp.add_argument("--job-title", required=True)
    sp.add_argument("--jd-text", default="")
    sp.add_argument("--jd-file", default="")
    sp.set_defaults(func=cmd_check_dup)

    # lint-text
    sp = sub.add_parser("lint-text", help="开场白/L2回复/信息卡/48h唤醒文本质检")
    add_target_args(sp)
    sp.add_argument("--kind", choices=["greeting", "l2_reply", "l2_info_card", "wakeup_48h"], required=True)
    sp.add_argument("--text", default="")
    sp.add_argument("--text-file", default="")
    sp.add_argument("--date", help="覆盖日期 YYYY-MM-DD（测试用）")
    sp.set_defaults(func=cmd_lint_text)

    # pool-add
    sp = sub.add_parser("pool-add", help="将 S/A 级好岗原子入池 job_pool.csv")
    add_target_args(sp)
    sp.add_argument("--platform", required=True, choices=["BOSS", "智联"])
    sp.add_argument("--search-keyword", required=True)
    sp.add_argument("--company", required=True)
    sp.add_argument("--job-title", required=True)
    sp.add_argument("--salary-range", required=True)
    sp.add_argument("--hr-activity", required=True)
    sp.add_argument("--match-tier", required=True, choices=["S", "A"])
    sp.add_argument("--match-score", required=True, type=int)
    sp.add_argument("--job-url", default="")
    sp.add_argument("--date", help="覆盖日期 YYYY-MM-DD")
    sp.set_defaults(func=cmd_pool_add)

    # pool-next
    sp = sub.add_parser("pool-next", help="取出下一批待投 S/A 岗位（默认 5 个微批）")
    add_target_args(sp)
    sp.add_argument("--limit", type=int, default=5)
    sp.add_argument("--platform", default="")
    sp.set_defaults(func=cmd_pool_next)

    # log-skip
    sp = sub.add_parser("log-skip", help="记录排雷跳过岗位到 skipped_log.csv")
    add_target_args(sp)
    sp.add_argument("--platform", required=True, choices=["BOSS", "智联"])
    sp.add_argument("--search-keyword", required=True)
    sp.add_argument("--company", required=True)
    sp.add_argument("--job-title", required=True)
    sp.add_argument("--skip-reason", required=True)
    sp.add_argument("--date", help="覆盖日期 YYYY-MM-DD")
    sp.set_defaults(func=cmd_log_skip)

    # commit-delivery
    sp = sub.add_parser("commit-delivery", help="原子提交一次已送达投递（四表一档联动）")
    add_target_args(sp)
    sp.add_argument("--window", required=True)
    sp.add_argument("--platform", required=True, choices=["BOSS", "智联"])
    sp.add_argument("--search-keyword", required=True)
    sp.add_argument("--company", required=True)
    sp.add_argument("--job-title", required=True)
    sp.add_argument("--hr-name", default="")
    sp.add_argument("--salary-range", required=True)
    sp.add_argument("--hr-activity", required=True)
    sp.add_argument("--match-tier", required=True, choices=["S", "A"])
    sp.add_argument("--match-score", required=True, type=int)
    sp.add_argument("--resume-version", required=True)
    sp.add_argument("--opening-style", required=True)
    sp.add_argument("--greeting-sent", default="")
    sp.add_argument("--jd-key-needs", default="")
    sp.add_argument("--status", default="已投递")
    sp.add_argument("--committed-facts", default="")
    sp.add_argument("--notes", default="")
    sp.add_argument("--due-diligence", default="")
    sp.add_argument("--jd-body", default="")
    sp.add_argument("--jd-snapshot-file", default="")
    sp.add_argument("--daily-cap", type=int, default=30)
    sp.add_argument("--window-cap", type=int, default=12)
    sp.add_argument("--min-interval-sec", type=int, default=15)
    sp.add_argument("--skip-lint", action="store_true")
    sp.add_argument("--date", help="覆盖日期 YYYY-MM-DD")
    sp.add_argument("--now", help="覆盖当前时间 YYYY-MM-DD HH:MM:SS")
    sp.set_defaults(func=cmd_commit_delivery)

    # update-reply
    sp = sub.add_parser("update-reply", help="模式 B 更新 L2 回复/挂起状态")
    add_target_args(sp)
    sp.add_argument("--company", required=True)
    sp.add_argument("--job-title", default="")
    sp.add_argument("--hr-name", default="")
    sp.add_argument("--status", default="")
    sp.add_argument("--followup-48h", default="")
    sp.add_argument("--reply-at", default="")
    sp.add_argument("--committed-facts", default="")
    sp.add_argument("--notes", default="")
    sp.set_defaults(func=cmd_update_reply)

    # trip-breaker & reset-breaker
    sp = sub.add_parser("trip-breaker", help="触发 P0 全局熔断锁")
    add_target_args(sp)
    sp.add_argument("--platform", required=True)
    sp.add_argument("--reason", required=True)
    sp.add_argument("--notify", action="store_true", help="同时调用 notify_dingtalk.py --level P0")
    sp.add_argument("--now", help="覆盖当前时间")
    sp.set_defaults(func=cmd_trip_breaker)

    sp = sub.add_parser("reset-breaker", help="人工排查安全后解除 P0 熔断锁")
    add_target_args(sp)
    sp.add_argument("--note", default="")
    sp.add_argument("--now", help="覆盖当前时间")
    sp.set_defaults(func=cmd_reset_breaker)

    # funnel-report
    sp = sub.add_parser("funnel-report", help="模式 C 精确漏斗转化、词效与 48h 唤醒队列")
    add_target_args(sp)
    sp.add_argument("--now", help="覆盖当前时间 YYYY-MM-DD HH:MM:SS")
    sp.set_defaults(func=cmd_funnel_report)

    return p


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        return args.func(args)
    except Exception as exc:
        return emit(False, "RUNTIME_ERROR", error=str(exc), exit_code=1)


if __name__ == "__main__":
    raise SystemExit(main())
