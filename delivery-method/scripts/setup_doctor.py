#!/usr/bin/env python3
"""
setup_doctor.py — 跨平台（macOS / Windows）0-CDP 环境一键体检与傻瓜式设置引导脚本（零外部依赖）。

用途：
  1. 自动识别当前操作系统（macOS / Windows）与 Python 环境；
  2. 自动检测 cua-driver 安装状态、绝对路径，以及 ~/.workbuddy/mcp.json 是否已挂载；
  3. 自动检测本机 Edge / Chrome 安装状态；在 Windows 上自动探测浏览器是否被管理员提权（UIPI 风险）；
  4. 输出对应操作系统的“逐项点击设置引导”（macOS 支持 --open-mac-settings 一键弹出系统权限设置窗口）。

用法：
  python delivery-method/scripts/setup_doctor.py
  python3 delivery-method/scripts/setup_doctor.py --open-mac-settings   # macOS 一键弹出权限设置面板
  python delivery-method/scripts/setup_doctor.py --json                # 供 AI 读取结构化体检结果
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8")
        except Exception:
            pass


MAC_ACCESSIBILITY_URL = "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"
MAC_SCREEN_CAPTURE_URL = "x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture"


def find_cua_driver(os_name: str) -> str | None:
    found = shutil.which("cua-driver")
    if found:
        return str(Path(found).resolve())
    home = Path.home()
    candidates: list[Path] = []
    if os_name == "windows":
        local_app = Path(os.environ.get("LOCALAPPDATA", home / "AppData/Local"))
        candidates = [
            local_app / "Programs/Cua/cua-driver/bin/cua-driver.exe",
            home / ".local/bin/cua-driver.exe",
        ]
    elif os_name == "darwin":
        candidates = [
            Path("/usr/local/bin/cua-driver"),
            Path("/opt/homebrew/bin/cua-driver"),
            home / ".local/bin/cua-driver",
            Path("/Applications/CuaDriver.app/Contents/MacOS/cua-driver"),
        ]
    for p in candidates:
        if p.is_file():
            return str(p)
    return None


def check_workbuddy_mcp() -> dict[str, Any]:
    mcp_path = Path.home() / ".workbuddy" / "mcp.json"
    if not mcp_path.is_file():
        return {"exists": False, "path": str(mcp_path), "has_cua_driver": False}
    try:
        data = json.loads(mcp_path.read_text(encoding="utf-8"))
        servers = data.get("mcpServers", {})
        cua_cfg = servers.get("cua-driver")
        return {
            "exists": True,
            "path": str(mcp_path),
            "has_cua_driver": bool(cua_cfg),
            "disabled": bool(cua_cfg.get("disabled")) if isinstance(cua_cfg, dict) else False,
            "command": cua_cfg.get("command") if isinstance(cua_cfg, dict) else None,
        }
    except Exception as exc:
        return {"exists": True, "path": str(mcp_path), "has_cua_driver": False, "parse_error": str(exc)}


def check_browsers(os_name: str, simulated: bool) -> dict[str, Any]:
    if os_name == "darwin":
        if simulated:
            return {"edge_installed": None, "chrome_installed": None, "note": "模拟 macOS 模式"}
        return {
            "edge_installed": Path("/Applications/Microsoft Edge.app").exists(),
            "chrome_installed": Path("/Applications/Google Chrome.app").exists(),
        }
    if os_name == "windows":
        edge_paths = [
            Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")) / r"Microsoft\Edge\Application\msedge.exe",
            Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / r"Microsoft\Edge\Application\msedge.exe",
        ]
        chrome_paths = [
            Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / r"Google\Chrome\Application\chrome.exe",
            Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")) / r"Google\Chrome\Application\chrome.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / r"Google\Chrome\Application\chrome.exe",
        ]
        res: dict[str, Any] = {
            "edge_installed": any(p.is_file() for p in edge_paths),
            "chrome_installed": any(p.is_file() for p in chrome_paths),
            "uipi_warnings": [],
        }
        if not simulated:
            for proc_name, label in (("chrome.exe", "Chrome"), ("msedge.exe", "Edge")):
                try:
                    ps = subprocess.run(
                        [
                            "pwsh",
                            "-NoProfile",
                            "-Command",
                            f"$p = Get-CimInstance Win32_Process -Filter \"Name='{proc_name}'\" | Select-Object -First 1; "
                            f"if ($p) {{ if ([bool]$p.CommandLine) {{ 'NORMAL' }} else {{ 'ELEVATED' }} }} else {{ 'NOT_RUNNING' }}",
                        ],
                        capture_output=True,
                        text=True,
                        timeout=6,
                    )
                    state = (ps.stdout or "").strip()
                    if state == "ELEVATED":
                        res["uipi_warnings"].append(
                            f"检测到当前运行中的 {label} 处于管理员权限（高完整性），会被 Windows UIPI 拦截报 0x80070005！请完全退出后用普通权限重开，或直接让 AI 调 launch_app 拉起。"
                        )
                except Exception:
                    pass
        return res
    return {}


def build_os_checklist(os_name: str, cua_path: str | None) -> list[dict[str, str]]:
    if os_name == "darwin":
        cmd_path = cua_path or "/替换为你终端运行 which cua-driver 输出的绝对路径"
        return [
            {
                "step": "1. 安装 cua-driver",
                "action": '在「终端」运行：/bin/bash -c "$(curl -fsSL https://cua.ai/driver/install.sh)"，再跑 which cua-driver 记下绝对路径。',
            },
            {
                "step": "2. 打开辅助功能权限（必做）",
                "action": f'终端运行 open "{MAC_ACCESSIBILITY_URL}"（或手动进 系统设置 → 隐私与安全性 → 辅助功能），同时勾选「CuaDriver」和「WorkBuddy」。',
            },
            {
                "step": "3. 打开录屏与系统录音权限（必做）",
                "action": f'终端运行 open "{MAC_SCREEN_CAPTURE_URL}"（或手动进 系统设置 → 隐私与安全性 → 录屏与系统录音），同时勾选「CuaDriver」和「WorkBuddy」。',
            },
            {
                "step": "4. 完全退出并重启 WorkBuddy（极易漏！）",
                "action": "在 Mac 上点左上角红叉叉不算退出！必须按快捷键 Cmd + Q 彻底退出 WorkBuddy 再重新打开，刚给的系统权限才会生效。",
            },
            {
                "step": "5. 挂载 MCP 配置",
                "action": f'编辑 ~/.workbuddy/mcp.json，加入 "cua-driver": {{"command": "{cmd_path}", "args": ["mcp"]}} 并刷新 MCP。',
            },
            {
                "step": "6. 浏览器与窗口规范（极易踩坑）",
                "action": "推荐装原生 Mac 版 Edge 或 Chrome 专门登录 BOSS/智联；保持普通桌面窗口铺满，严禁点左上角绿色按钮进入全屏独立桌面（Space）！挂机期间终端可跑 caffeinate -d 防自动锁屏休眠。",
            },
        ]
    else:
        cmd_path = (cua_path or r"C:\Users\<用户名>\AppData\Local\Programs\Cua\cua-driver\bin\cua-driver.exe").replace("\\", "\\\\")
        return [
            {
                "step": "1. 安装 cua-driver",
                "action": "在 PowerShell 运行：irm https://cua.ai/driver/install.ps1 | iex",
            },
            {
                "step": "2. 挂载 MCP 配置",
                "action": f'编辑 %USERPROFILE%\\.workbuddy\\mcp.json，加入 "cua-driver": {{"command": "{cmd_path}", "args": ["mcp"]}} 并重启 WorkBuddy。',
            },
            {
                "step": "3. 严防浏览器被管理员提权（UIPI 坑）",
                "action": "推荐用普通权限打开原生 Edge 或 Chrome（严禁勾选“以管理员身份运行”，也不要用管理员权限的桌面快捷启动器拉起），保持窗口不最小化。",
            },
            {
                "step": "4. 网络分流与防休眠",
                "action": "代理软件切至规则分流模式（Rule/PAC），确保 BOSS/智联走国内直连；定时跑任务期间关闭 Windows 自动息屏休眠。",
            },
        ]


def open_mac_settings_panes() -> list[str]:
    opened: list[str] = []
    for label, url in (("辅助功能", MAC_ACCESSIBILITY_URL), ("录屏与系统录音", MAC_SCREEN_CAPTURE_URL)):
        try:
            subprocess.run(["open", url], check=False)
            opened.append(label)
        except Exception:
            pass
    return opened


def main() -> int:
    parser = argparse.ArgumentParser(description="跨平台（macOS / Windows）0-CDP 环境一键体检与设置引导")
    parser.add_argument("--json", action="store_true", help="输出结构化 JSON（供 AI 读取）")
    parser.add_argument("--open-mac-settings", action="store_true", help="在 macOS 上自动弹出辅助功能与录屏权限设置面板")
    parser.add_argument("--simulate-os", choices=["darwin", "windows"], help="仅用于跨平台测试输出")
    args = parser.parse_args()

    real_sys = platform.system().lower()
    os_name = args.simulate_os if args.simulate_os else ("darwin" if "darwin" in real_sys else "windows")
    simulated = bool(args.simulate_os and args.simulate_os != ("darwin" if "darwin" in real_sys else "windows"))

    cua_path = None if simulated else find_cua_driver(os_name)
    wb_mcp = {"exists": None, "has_cua_driver": None} if simulated else check_workbuddy_mcp()
    browsers = check_browsers(os_name, simulated)
    repo_root = Path(__file__).resolve().parents[2]
    jobctl_exists = (repo_root / "delivery-method/scripts/jobctl.py").is_file()
    env_exists = (repo_root / ".env").is_file() or (repo_root / ".env.local").is_file()

    opened_panes: list[str] = []
    if args.open_mac_settings and os_name == "darwin" and not simulated:
        opened_panes = open_mac_settings_panes()

    checklist = build_os_checklist(os_name, cua_path)

    report = {
        "os": os_name,
        "python_version": platform.python_version(),
        "cua_driver_installed": bool(cua_path),
        "cua_driver_path": cua_path,
        "workbuddy_mcp": wb_mcp,
        "browsers": browsers,
        "jobctl_ready": jobctl_exists,
        "dingtalk_env_configured": env_exists,
        "opened_mac_settings": opened_panes,
        "checklist": checklist,
    }

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    print(f"=== Resume-submission 跨平台环境体检 ({os_name.upper()} / Python {report['python_version']}) ===")
    print(f"[{'OK' if jobctl_exists else 'MISSING'}] 确定性硬闸门 jobctl.py")
    print(f"[{'OK' if cua_path else 'TODO'}] cua-driver: {cua_path or '未检测到，请按下方第1步安装'}")
    if not simulated:
        mcp_ok = wb_mcp.get("has_cua_driver") and not wb_mcp.get("disabled")
        print(f"[{'OK' if mcp_ok else 'TODO'}] WorkBuddy mcp.json: {wb_mcp.get('path')} (已挂载={wb_mcp.get('has_cua_driver')})")
        print(f"[INFO] 浏览器安装: Edge={browsers.get('edge_installed')} | Chrome={browsers.get('chrome_installed')}")
        for warn in browsers.get("uipi_warnings", []):
            print(f"[WARN] {warn}")
    print(f"[{'OK' if env_exists else 'OPTIONAL'}] 钉钉告警 .env 配置（可选）")
    if opened_panes:
        print(f"[INFO] 已自动为你弹出 macOS 系统设置面板: {', '.join(opened_panes)}")
    print("\n--- 请按以下顺序核对本机设置 ---")
    for item in checklist:
        print(f"{item['step']}\n  -> {item['action']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
