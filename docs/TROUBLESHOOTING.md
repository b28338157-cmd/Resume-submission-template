# 排障与风控避坑日志

> 以下为已实测验证的高频环境坑位，新用户遇到类似现象可直接对号入座：

- [Windows UIPI 提权拦截] 现象「Chrome UIA 仅返回 TitleBar 1 个元素、click 报 `0x80070005`（拒绝访问）、输入落空」→ 根因「浏览器经由管理员权限快捷启动器被被动提权，触发 Windows UIPI 拦截普通权限 `cua-driver`」→ 解法「彻底退出旧浏览器，用普通权限启动或直接让 AI 调用 `cua-driver:launch_app` 拉起原生 Edge/Chrome」
- [Chromium 前后台边界] 现象「后台点击前端 JS `<div>` 岗位卡片无跳转、后台 `scroll`/`press_key` 被 Edge/Chrome 拒绝」→ 根因「`Chrome_WidgetWin_1` 内核不支持后台滚轮/按键，非原生链接 `Group` 不响应后台 Invoke」→ 解法「读页/填原生输入框/点原生按钮走后台静默；点离屏/JS 卡片、滚动和按键使用 `delivery_mode: "foreground"`」
- [BOSS 薪资字体反爬] 现象「BOSS 职位页 UIA 薪资显示私有字体乱码（如 `-K`）」→ 根因「BOSS 薪资数字做字体加密」→ 解法「调用 `get_window_state(include_screenshot=true)` 通过截图视觉通道精准解码真实薪资」
- [macOS TCC 与 Space 坑] 现象「macOS 上 `health_report` 权限失败或找不到浏览器窗口」→ 根因「TCC 权限未同时授予 `CuaDriver.app` 与 AI 客户端，或浏览器进入了全屏独立 Space」→ 解法「同时勾选辅助功能与录屏权限后 `Cmd+Q` 完全重启客户端；浏览器保持普通桌面窗口不点绿灯全屏」
