#!/usr/bin/env python3
"""
零依赖钉钉群机器人 Webhook 推送脚本（Win / macOS 通吃，仅用 Python 标准库）。
支持：
1) 环境变量或仓库根目录 .env 读取 DINGTALK_WEBHOOK 与可选的 DINGTALK_SECRET（加签模式）；
2) 未配置 DINGTALK_SECRET 时，自动在标题中包含关键词 [求职熔断]，兼容钉钉“自定义关键词”安全设置；
3) P0 级风控熔断默认开启 @所有人 强提醒，P1 级待人工接管常规推送。

用法示例：
  python delivery-method/scripts/notify_dingtalk.py --level P0 --title "BOSS触发滑块验证" --content "..."
  python delivery-method/scripts/notify_dingtalk.py --level P1 --title "HR约面待确认" --content "..."
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path


def load_dotenv_if_needed() -> None:
    if os.environ.get("DINGTALK_WEBHOOK"):
        return
    repo_root = Path(__file__).resolve().parents[2]
    for env_name in (".env.local", ".env"):
        env_path = repo_root / env_name
        if not env_path.is_file():
            continue
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val


def build_signed_url(webhook: str, secret: str) -> str:
    if not secret:
        return webhook
    timestamp = str(round(time.time() * 1000))
    string_to_sign = f"{timestamp}\n{secret}".encode("utf-8")
    hmac_code = hmac.new(secret.encode("utf-8"), string_to_sign, digestmod=hashlib.sha256).digest()
    sign = urllib.parse.quote_plus(base64.b64encode(hmac_code))
    sep = "&" if "?" in webhook else "?"
    return f"{webhook}{sep}timestamp={timestamp}&sign={sign}"


def send_markdown(level: str, title: str, content: str, at_all: bool) -> dict:
    load_dotenv_if_needed()
    webhook = os.environ.get("DINGTALK_WEBHOOK", "").strip()
    secret = os.environ.get("DINGTALK_SECRET", "").strip()
    if not webhook:
        raise RuntimeError("未检测到 DINGTALK_WEBHOOK，请在仓库根目录 .env 或系统环境变量中配置。")

    tag = "[求职熔断]"
    full_title = f"{tag} [{level}] {title}"
    markdown_text = f"### {full_title}\n\n{content.strip()}"

    payload = {
        "msgtype": "markdown",
        "markdown": {
            "title": full_title,
            "text": markdown_text,
        },
        "at": {
            "isAtAll": at_all,
        },
    }

    url = build_signed_url(webhook, secret)
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        body = resp.read().decode("utf-8", errors="replace")
    result = json.loads(body)
    if result.get("errcode") != 0:
        raise RuntimeError(f"钉钉推送失败: {result}")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="发送求职熔断/待人工接管告警到钉钉群机器人")
    parser.add_argument("--level", choices=["P0", "P1"], required=True, help="告警级别：P0 全局熔断 / P1 单人挂起")
    parser.add_argument("--title", required=True, help="告警简短标题")
    parser.add_argument("--content", required=True, help="Markdown 格式告警正文（支持 \\n 换行）")
    parser.add_argument("--no-at-all", action="store_true", help="即使为 P0 也不 @所有人")
    args = parser.parse_args()

    content = args.content.replace("\\n", "\n")
    at_all = (args.level == "P0") and (not args.no_at_all)

    try:
        res = send_markdown(args.level, args.title, content, at_all)
        print(f"OK: {json.dumps(res, ensure_ascii=False)}")
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
