# Resume-submission-template（通用全岗位 0-CDP 高防封 AI 精准求职与面战系统）

一套**面向任意行业与岗位**（策划、运营、产品、设计、研发、市场、财务、行政等）的 **0-CDP 高防封 AI 精准求职工作流模板**。
依托 **WorkBuddy / Antigravity / Claude / Cursor + `cua-driver` MCP + 确定性硬闸门脚本 `jobctl.py`**，帮求职者从 0 到 1 完成：**浏览器 0-CDP 自检 → 对话式个人适配与简历优化 → 黄金时段 5 岗微批精投 → 上云联网背调排雷 → L2 边界内即时自动回复 → 漏斗复盘与面经备战闭环**。

> [!CAUTION]
> **隐私保护必读（Fork 与私有库的区别）**
> 1. **最推荐**：点击本仓库右上角建立自己的 **Private（私有）仓库**（克隆本库后推送到你自己的私有库），既可跨设备同步个人简历与台账，又绝对私密。
> 2. **如果你直接点击了 Fork**：GitHub 强制公开仓库的 Fork **仍为公开（Public）**！为保护你的隐私，本仓库 `.gitignore` **已默认屏蔽 `candidates/<你的姓名>/` 及所有 `.pdf/.docx/.env` 文件**——你只需在本地使用，**严禁取消 `.gitignore` 屏蔽并把真实简历/手机号推送到公开 Fork 中**！

---

## 一、这套系统能帮你做什么？（全生命周期闭环）

```mermaid
flowchart LR
    P0["Phase 0: 环境自检<br/>cua-driver 0-CDP 验通<br/>jobctl.py 闸门就绪"] --> P1["Phase 1: 对话式适配<br/>简历诊断优化 + 岗位词库<br/>开场白骨架 + L2红线"]
    P1 --> P2["Phase 2: 日常精投闭环<br/>早窗保活 + 5岗微批精投<br/>联网背调 + L2即时回复"]
    P2 --> P3["Phase 3: 复盘与面战<br/>漏斗诊断 + 48h二次唤醒<br/>面经Skill + 一页纸面战包"]
```

1. **为什么不用常规爬虫/浏览器插件？**
   - 传统 Selenium / Playwright / 调试扩展容易触发 BOSS 直聘的 `navigator.webdriver`、`chrome.debugger` 或本地端口检测，伤及唯一实名账号。
   - 本方案采用开源 **`cua-driver` MCP**（OS 级无障碍接口 UIA/AX + 截图双通道），直接操控你平时正常打开的 **原生 Edge / Chrome**——**0 CDP、0 WebDriver、无“正在调试”横幅、100% 复用真实日常指纹与登录态**。
2. **为什么不怕小模型（如 WorkBuddy `GLM-5.3-Flash`）跑偏？**
   - 所有“不能忘、不能错”的硬约束全部封装在零依赖 Python 引擎 [jobctl.py](delivery-method/scripts/jobctl.py) 中：P0 熔断持久化锁、三表联合去重、否定语境排雷（不误杀“非外包/拒绝大小周”）、日/窗配额锁、≥15s 发送冷却、禁用词/隐私泄露/相邻话术防查重质检、5 岗微批断点续跑与精确漏斗统计。
3. **全岗位通用（不只是技术/产品岗）**：
   - 无论你是 **活动策划、品牌策划、游戏策划、新媒体运营、产品经理、UI/UX 设计还是研发工程师**，AI 都会在 Phase 1 通过对话为你量身定制专属的**简历优化策略、30/70 岗位评分尺子、3 套无 AI 味开场白骨架、L2 沟通底牌与面试准备 Skill**。

---

## 二、3 分钟快速上手指南（Win / macOS 通吃）

### 第 1 步：安装 `cua-driver` MCP（无需 Node/npm，Python 3 用于硬闸门脚本）
* **macOS（终端）**：
  ```bash
  /bin/bash -c "$(curl -fsSL https://cua.ai/driver/install.sh)"
  which cua-driver   # 记下输出的完整绝对路径！
  ```
  > **macOS 必做权限**：终端运行 `cua-driver permissions grant`，随后在 `系统设置 → 隐私与安全性` 中，将 **辅助功能（Accessibility）** 和 **录屏与系统录音（Screen Recording）** 同时勾选给 **`CuaDriver.app`** 与 **`WorkBuddy.app`**（或你的 AI 客户端），然后 **`Cmd + Q` 完全退出并重启**。
* **Windows（PowerShell）**：
  ```powershell
  irm https://cua.ai/driver/install.ps1 | iex
  (Get-Command cua-driver).Source   # 记下输出的完整绝对路径
  ```

### 第 2 步：在 WorkBuddy（或其他 MCP 客户端）挂载 `cua-driver`
打开 `~/.workbuddy/mcp.json`（Windows 在 `C:\Users\<用户名>\.workbuddy\mcp.json`），在 `mcpServers` 中加入：
```json
"cua-driver": {
  "command": "这里填第1步查出的 cua-driver 绝对路径",
  "args": ["mcp"]
}
```
保存后重启 WorkBuddy，确认 MCP 列表已发现 `cua-driver`。

### 第 3 步：准备原生浏览器（推荐专号专用）
* **推荐浏览器**：**Microsoft Edge** 或 **Google Chrome**（macOS 也可直接装原生版 Edge 或 Chrome，不优先 Safari；若日常用 Safari/Chrome 上网，建议专门用 Edge 登求职账号实现物理轻隔离）。
* **2 条核心避坑**：
  - **Windows**：浏览器必须以**普通用户权限**启动（严禁经由管理员权限快捷启动器拉起，否则触发系统 UIPI 报 `0x80070005`）；
  - **macOS**：保持普通桌面窗口铺满，**不要点左上角绿灯进入全屏独立桌面（Space）**；
  - 挂代理请切到 **规则分流模式（Rule）**，确保 BOSS/智联走本地宽带直连。

### 第 4 步：一键体检 + 唤醒 AI（先测浏览器 → 再做专属适配）
> **不懂 Mac/Win 底层设置？完全没关系！** 仓库内置了跨平台一键体检脚本 `setup_doctor.py`：
> * 你可以直接让 AI 跑，或在终端/PowerShell 里运行 `python3 delivery-method/scripts/setup_doctor.py`（macOS 加 `--open-mac-settings` 可直接把需要勾选的系统权限窗口弹到屏幕上！）。

在普通权限浏览器里手动扫码登录 **BOSS 直聘 / 智联招聘**，用 **WorkBuddy / Antigravity** 打开本仓库目录，直接发送下面这句启动口令：

> **“请先阅读 AGENTS.md，按 Phase 0 测试我本机的 `jobctl.py` 与浏览器操控（0-CDP）可用性；验证通过后，启动 Phase 1 对话式个人适配，帮我定制专属的简历优化、投递档案、开场白与面试备战方案。”**

---

## 三、仓库目录与三分支架构

```text
Resume-submission-template/
├── AGENTS.md                                 # AI 接手必读总契约（含 Phase 0 强制自检 + Phase 1 适配 + Phase 2 铁律）
├── README.md                                 # 本使用手册
├── .env.example                              # 钉钉 P0/P1 告警机器人配置模板（可选）
├── skills/
│   └── interview-prep/
│       └── SKILL.md                          # 通用全岗位「简历优化 + 面经检索 + 模拟面试 + 一页纸面战包」Skill
├── delivery-method/                          # 通用方法论与确定性脚本（源分支：delivery-method）
│   ├── README.md
│   ├── 00_onboarding_interview.md            # Phase 1：全岗位对话式个人适配引擎（策划/运营/产品/研发/设计通用）
│   ├── 01_cua_execution_sop.md               # 0-CDP 执行 SOP、黄金时段、双平台操作与 P0/P1 熔断
│   ├── 02_ai_prompts.md                      # 通用 30/70 评分、去 AI 味开场白公式、L2 三区自动回复规范
│   ├── 03_review_and_funnel.md               # 四表一档后台记录、漏斗阈值诊断与知识盲区联动
│   ├── 04_macos_setup_and_test.md            # macOS 浏览器选型、TCC 权限、独立私有建仓与 5 步验收指南
│   ├── 05_workbuddy_schedules.md             # WorkBuddy 白天定时任务一键复制提示词（已接入 jobctl.py）
│   ├── 06_github_benchmark_audit.md          # GitHub 6 大开源防封方案技术拆解与完备性审计
│   ├── 07_resume_and_interview_playbook.md   # 全岗位简历优化手册（含策划/运营/产品/技术专项清单）与面战体系
│   └── scripts/
│       ├── jobctl.py                         # 零依赖确定性硬闸门引擎（Python 3 标准库）
│       ├── test_jobctl.py                    # 自动化单元测试套件
│       └── notify_dingtalk.py                # 零依赖钉钉 P0/P1 告警脚本
├── candidates/                               # 个人档案与四表一档（源分支：candidates，公开库默认 .gitignore 屏蔽个人目录）
│   ├── README.md
│   └── _template/                            # 新用户标准目录模板
│       ├── profile.md                        # 个人档案与 L2 边界底牌模板
│       ├── profile_rules.json                # 个人可定制的 jobctl.py 排雷词/禁用词规则
│       ├── resumes/                          # 多版本分流简历目录
│       ├── knowledge/                        # 个人项目库、面试题库与 JD 盲区清单
│       └── delivery/                         # 个人四表一档（job_pool / delivery_log / skipped_log / jd_archive / review_report）
└── docs/
    ├── STATUS.md
    └── TROUBLESHOOTING.md
```

### 三分支协同说明
* **`main`**：总入口与执行主干（合并 `delivery-method` 与 `candidates` 模板）；
* **`delivery-method`**：专门维护通用 SOP、Prompt、Skill 与确定性脚本；
* **`candidates`**：按姓名维护个人档案、简历、知识库与四表一档（私有库使用）。

---

## 四、免责与合规声明
本项目仅限用于个人求职效率辅助、简历优化与面试准备，严禁用于商业群发、高频爬虫或恶意骚扰。请严格遵守平台用户协议与内置低频精投红线（每日上限 ≤30 个、遇验证码必须人工处理）。
