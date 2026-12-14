# 06. GitHub 开源求职自动化与防封技术拆解及完备性审计

> 本审计报告用于横向对标 GitHub 主流开源求职投递/防封方案，提炼已验证的工程机制，识别本仓库（`Resume-submission`）原有“纯 Markdown 软规范”的稳定性缺口，并给出面向 **Antigravity + WorkBuddy** 的确定性工程补齐方案。

---

## 一、GitHub 6 大代表性开源方案技术拆解

| 项目 | 浏览器/执行引擎 | 防封与隐身机制 | 去重与过滤设计 | 状态持久化与断点续跑 | 已知软肋（GitHub Issues 实证） |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **[loks666/get_jobs](https://github.com/loks666/get_jobs)** (10k+ Stars) | Java + Selenium / Chrome 驱动 | 超长 Cookie 复用、随机延时、过滤不活跃 HR 与猎头 | 本地黑名单 + 关键词/薪资过滤 | SQLite (`db/getjobs.db`) 记录投递历史与黑名单 | BOSS 端对 WebDriver/CDP 检测严，原作者亦建议 BOSS 仅作低频辅助；Java 环境重 |
| **[vvvsrx/get_jobs](https://github.com/vvvsrx/get_jobs)** | Python + Playwright + **Camoufox** | Camoufox 反检测浏览器内核改写底层指纹，规避 `navigator.webdriver` | 本地 SQLite 去重 + AI 过滤 | FastAPI + SQLite 持久化 | 仍属外部驱动浏览器，且 BOSS 前端改版易导致 DOM 选择器失效 |
| **[longsizhuo/BossZhiPin_Job_Search](https://github.com/longsizhuo/BossZhiPin_Job_Search)** | Python + **`nodriver`** | 从 Selenium 迁移至 `nodriver` 规避 WebDriver 标记 | 黑名单 + 公司/关键词过滤 + LLM 生成招呼语 | 本地文件持久化 Cookie/历史 | 底层仍走 CDP 通道，高频刷页仍会触发 BOSS 行为风控 |
| **[yangfeng20/boss_batch_push](https://github.com/yangfeng20/boss_batch_push)** | Tampermonkey 油猴脚本（真实浏览器内） | 复用日常真实浏览器指纹；过滤不活跃 Boss 省额度 | **否定语境排除**（识别“不是外包/非外包”防误杀）+ 多维过滤 | 浏览器 LocalStorage | 仅跑在前端 JS，高频批量点击触发行为序列模型；大量 Issue 反馈封号 |
| **[Ocyss/boss-helper](https://github.com/Ocyss/boss-helper)** 及衍生版 `boss-helper-ai-greeting` | Chrome 扩展（WXT + Vue3） | 真实浏览器原生环境，无 9222 端口 | 高级筛选 + 地理距离 + AI 打招呼；衍生版加**发送队列与送达通道诊断** | 浏览器存储 | 批量连点仍有封号反馈；BOSS 前端 class 改版即瘫痪，维护成本高 |
| **[can4hou6joeng4/boss-agent-cli](https://github.com/can4hou6joeng4/boss-agent-cli)** | Python CLI + 浏览器接管 | **JSON Envelope + 平台风险停止控制（`platform-risk stop controls`）**；新版对高危写操作主动设 `COMPLIANCE_BLOCKED` | 本地结构化状态校验 | **可恢复工作流（Resumable Workflows）**，中断后 `resume` 续跑 | 面向极客 CLI，缺少多表业务复盘、背调排雷与防 AI 味话术闭环 |

---

## 二、对标社区后，我们识别出的 6 大完备性缺口与工程吸收

对比上述 6 个成熟项目，本仓库此前的 **“0-CDP `cua-driver` + 四表一档 + L2 分级边界 + 钉钉告警”** 在防环境检测与产品化业务设计上已经领先社区，但在**“软规范 → 确定性执行”**之间存在 6 个关键缺口，现全部吸收并落入 `delivery-method/scripts/jobctl.py`：

| # | 社区最佳实践来源 | 原方案缺口（软规范漂移风险） | 本仓库确定性补齐方案（`jobctl.py` 硬约束） |
| :-: | :--- | :--- | :--- |
| 1 | `boss-agent-cli` 风险停机控制 | P0 熔断仅发钉钉告警，**无持久化锁文件**；10:45 / 14:05 的 WorkBuddy 定时任务仍会继续盲跑撞风控 | 新增 **`delivery/circuit_breaker.json` 全局熔断锁**：`trip-breaker` 落盘锁文件后，后续所有 `preflight` / `commit-delivery` 均返回 `exit 2 (P0_CIRCUIT_BREAKER_ACTIVE)` 硬拦截，直至人工 `reset-breaker` |
| 2 | `get_jobs` / `boss-agent-cli` 断点续跑 | 让 `GLM-5.3-Flash` 一口气在长上下文里循环 10~15 个岗位，容易忘步骤、点偏或中途断连重投 | **两阶段短链路 + 5 个一批（Micro-Batch）**：阶段 A 探岗结果通过 `pool-add` 落盘 `job_pool.csv`，阶段 B 用 `pool-next --limit 5` 按 S/A 优先级每次只取 5 个执行，中断后自动续跑 |
| 3 | `get_jobs` 三表去重 + 动态拉黑 | 靠小模型肉眼读 3 张 CSV 记公司名，超 30 行极易漏查重或重复撩同一家公司 | **`check-dup` 代码级三表联合去重 + 公司级动态拉黑**：自动扫描 `delivery_log` / `job_pool` / `skipped_log`，命中即 `exit 2` 拦截；对背调异常/外包/大小周公司自动触发公司级黑名单拦截 |
| 4 | `boss_batch_push` 否定语境防误杀 | 简单匹配关键词“外包/大小周”容易误杀写着“非外包/不是外包/拒绝大小周”的好岗位 | **`check-dup --jd-text` 否定语境正则过滤**：排雷词前 6 字出现 `非/不是/无/不涉及/拒绝/严禁/绝非/告别/无需` 时自动豁免不误杀 |
| 5 | `boss-helper-ai-greeting` 质量与防查重 | `02_ai_prompts.md` 写了禁用词、禁用国外工具名、禁用波浪号、相邻 2 岗前 8 字与结尾问句不重复，但靠小模型自觉极易违背 | **`lint-text` 确定性文本质检**：发前自动拦截禁用词、波浪号、国外 AI 工具名、长度越界、信息卡隐私泄露（原薪/期望薪资/小区名），并自动比对当日最近 2 条 BOSS 话术的前 8 字与结尾问句 |
| 6 | 额度硬锁 + 冷却硬校验 + 精确漏斗 | 靠小模型心算今日已投数、时间间隔和漏斗转化率，极易算错或连发触发限流 | **`preflight` + `commit-delivery` + `funnel-report`**：代码硬卡日上限（默认 30）、窗上限（默认 12）、相邻发送最小冷却间隔（≥15s），原子写入 UTF-8-SIG CSV 并精确输出 48h 唤醒名单与转化漏斗 |

---

## 三、WorkBuddy 标准化执行保障（4 层防漂移架构）

针对“WorkBuddy（尤其是 `GLM-5.3-Flash` 经济池）能否严格按规范稳定落地”的核心顾虑，采用 **4 层防漂移防线**：

1. **第 1 层（确定性 CLI 硬闸门）**：所有“容易忘、不能错”的硬逻辑（P0 锁、三表去重、否定语境排雷、日/窗配额、发送冷却、话术质检、四表原子落盘、漏斗计算）全部收口到 **`delivery-method/scripts/jobctl.py`**，任何违规直接返回非零 `exit 2` + 结构化 JSON 错误，模型无法绕过。
2. **第 2 层（短链路 Micro-Batch）**：每次精投通过 `pool-next --limit 5` 严格控制在 **5 个一组**，避免长上下文导致的注意力衰减与步骤遗漏。
3. **第 3 层（`workbuddy-claw` `PreToolUse` 运行时拦截）**：Antigravity 协同派工时，可通过 `wb_steer_rule` 对越界写入、非法命令或未过闸门的危险动作做 `PreToolUse` 实时阻断（`exit 2` 立即纠偏）。
4. **第 4 层（发送后二次送达核验）**：借鉴 `boss-helper-ai-greeting`，点击发送后必须再读一次界面确认“消息气泡/继续沟通/已投递”状态真实出现，再调用 `jobctl.py commit-delivery` 落盘，杜绝假成功。

---

## 四、选型结论（为什么我们的组合更完备）
* **防环境风控**：`cua-driver`（0 CDP / 0 WebDriver / 复用日常真实浏览器） > `Chrome 扩展`（`chrome.debugger` 风险） > `Camoufox / nodriver` > `Selenium`。
* **防行为风控**：`jobctl.py` 硬锁（日上限 30 + 窗上限 12 + ≥15s 冷却 + 否定语境排雷 + 相邻话术去重 + P0 持久化锁）覆盖了开源社区所有高频封号根因。
* **跨平台与低维护**：纯 Python 3 标准库（0 外部依赖）+ `cua-driver` 视觉/UIA 双通道，Win 与 macOS 通吃，天然免疫前端小改版与 BOSS 薪资字体加密。
