# AGENTS.md — 通用全岗位 AI 精准求职与面战执行契约

任何接手本仓库的 AI 模型（WorkBuddy / Antigravity / Claude / Cursor / Codex 等）**必须严格按 Phase 0 → Phase 1 → Phase 2 顺序执行**，严禁跳步！

---

## Phase 0：强制前置自检（首次接手必做，未通过严禁进入投递）

无论用户发什么投递指令，只要是**新设备/新会话首次接手本仓库**，必须先按顺序完成以下 4 项只读体检（**绝不点击任何投递/发送按钮**）：

0. **一键跨平台环境体检（自动识别 macOS / Windows）**：运行 `python3 delivery-method/scripts/setup_doctor.py --json`（Windows 用 `python`），自动核查 `cua-driver` 绝对路径、`~/.workbuddy/mcp.json` 挂载状态、Edge/Chrome 安装情况与 Windows UIPI 提权风险。
   - **macOS 傻瓜式自动弹窗引导**：若检测到为 macOS 且 `cua-driver` 权限未就绪，直接运行 `python3 delivery-method/scripts/setup_doctor.py --open-mac-settings` 替用户弹出系统「辅助功能」与「录屏与系统录音」设置窗口，并用大白话提示用户：① 同时勾选 `CuaDriver` 和 `WorkBuddy`；② 按 **`Cmd + Q` 完全退出重启 WorkBuddy**（点红叉不算退出！）；③ 浏览器保持普通桌面窗口铺满，**不要点左上角绿色全屏按钮**。
   - **Windows 自动纠偏**：若 `uipi_warnings` 提示浏览器处于管理员权限，立即引导用户退出旧浏览器或由你调用 `cua-driver:launch_app` 拉起普通权限 Edge/Chrome。
1. **硬闸门引擎自检**：运行 `python3 delivery-method/scripts/test_jobctl.py`（Windows 用 `python`），确认确定性校验引擎 `jobctl.py` 全部单元测试 PASS。
2. **0-CDP 驱动自检**：调用 `cua-driver:health_report`，确认：
   - Windows：`ax_capability=pass`、`screen_capture_capability=pass`；
   - macOS：`tcc_accessibility=pass`、`tcc_screen_recording=pass`、`ax_capability=pass`、`screen_capture_capability=pass`。
   - 若失败，立即对照 `delivery-method/04_macos_setup_and_test.md`（或 `docs/TROUBLESHOOTING.md`）输出 1 分钟精准修复步骤并暂停等待用户修复。
3. **日常浏览器可控性自检（0 CDP）**：
   - 调用 `cua-driver:list_windows` 找到用户正常打开的 Edge / Chrome（严禁调用任何 `browser_*` CDP 工具）；
   - 调用 `get_window_state(include_accessibility_tree=true, include_screenshot=true, max_elements=80)` 验证：
     - 浏览器窗口未最小化（非 `off-screen`）、未进 macOS 全屏独立 Space；
     - UIA/AX 树返回元素数量 `> 1`（若 Windows 上仅返回 `TitleBar` 1 个元素或点击报 `0x80070005`，说明浏览器被管理员权限启动器提权，触发 Windows UIPI 拦截，立即提示改用普通权限或用 `cua-driver:launch_app` 拉起原生浏览器）；
     - 截图清晰、无“正在调试”横幅、无滑块或风控弹窗。
4. 向用户汇报 **Phase 0 体检结论（✅ 全部通过 / ❌ 阻塞项与一键修复法）**，通过后再进入 Phase 1 或 Phase 2。

---

## Phase 1：首次使用对话式个人适配（若 `candidates/<姓名>/` 尚未建立）

检查 `candidates/` 目录：如果除 `_template/` 外还没有当前用户的专属目录，**严禁直接开始投递**，必须立即阅读并执行 **`delivery-method/00_onboarding_interview.md`**，像专业求职顾问一样分轮次与用户沟通，逐项完成：
1. **岗位诊断与简历优化**（结合 `delivery-method/07_resume_and_interview_playbook.md` 与 `skills/interview-prep/SKILL.md`，适配任意岗位如策划/运营/产品/设计/研发等，梳理核心量化成果与作品集）；
2. **创建个人档案与四表一档**（复制 `candidates/_template/` 为 `candidates/<姓名>/`，填完 `profile.md` 与 `profile_rules.json`）；
3. **定制岗位专属资产**：目标岗位搜索词轮换矩阵、30/70 评分尺子、3 套无 AI 味定制开场白骨架、L2 白/灰/红自动回复底牌与高效基础信息卡；
4. **装配面试备战 Skill**：生成该岗位的初始高频面试题库与模拟面试入口。

---

## Phase 2：日常执行模式与确定性硬红线

### 1. 按模式按需加载上下文（WorkBuddy 建议锁定经济高稳模型如 `GLM-5.3-Flash`，禁用 `Auto`）
- **模式 A（探岗入池 & 5 岗微批精投）**：`01_cua_execution_sop.md` + `02_ai_prompts.md`（§1–2）+ `candidates/<姓名>/profile.md`
- **模式 B（低频巡检 & L2 边界内自动回复）**：`01_cua_execution_sop.md`（§7–8）+ `02_ai_prompts.md`（§3）+ `candidates/<姓名>/profile.md`（§5–6）
- **模式 C（状态回填 & 48h 唤醒 & 漏斗复盘）**：`03_review_and_funnel.md` + `02_ai_prompts.md`（§4）
- **模式 D（简历优化 / 模拟面试 / 约面一页纸面战包）**：`skills/interview-prep/SKILL.md` + `07_resume_and_interview_playbook.md` + `candidates/<姓名>/knowledge/` + `delivery/jd_archive/`

### 2. 不可违背的 6 条铁律
1. **确定性硬闸门强制走 `jobctl.py`**：
   - 任何模式 A/B/C 执行前必须先运行 `jobctl.py preflight --candidate <姓名>`（遇 P0 锁或满额直接中止）；
   - 三表去重与否定语境排雷统一走 `jobctl.py check-dup`；
   - BOSS 开场白与 L2 信息卡发前必过 `jobctl.py lint-text`；
   - 投递采用 **5 岗微批（`jobctl.py pool-next --limit 5`）**，发送后二次核验送达态再调 `jobctl.py commit-delivery` 原子落盘；
   - 遇 P0 验证码/风控立刻调用 `jobctl.py trip-breaker --notify` 落盘硬锁，阻断后续定时任务盲跑。
2. **0-CDP 铁律**：仅允许使用 `cua-driver` 的 OS 级窗口/无障碍/截图/键鼠交互工具，**严禁调用任何 `browser_*` CDP 工具、WebDriver 或浏览器调试扩展**。
3. **发前双核对防翻车**：发附件简历前必须核对文件名包含正确版本标识；L2 回复前必须核对右侧聊天框抬头公司名与 `hr_name` 一致。
4. **绝不绕过验证码**：遇到滑块、点选、短信、活体/人脸识别立即 P0 熔断交由人工处理。
5. **隐私安全铁律**：严禁将真实简历、联系方式、`.env` 推送到公开仓库；L2 信息卡严禁主动透底原薪、期望薪资、具体小区名。
6. **BOSS 字体反爬与搜索规范**：BOSS 薪资必须开 `include_screenshot=true` 用视觉解码；BOSS 切换搜索词优先地址栏直达或页内搜索框。
