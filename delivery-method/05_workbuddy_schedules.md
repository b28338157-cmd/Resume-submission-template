# 05. WorkBuddy 白天定时任务一键复制提示词清单

本清单与 `01_cua_execution_sop.md` 第 4.1–4.4 节及 `03_review_and_funnel.md`（四表一档）完全对齐，供你在 WorkBuddy「定时任务」界面直接复制粘贴使用。

> **建任务前通用检查（每条任务必做）**：
> 1. **模型选择**：手动锁定 **`GLM-5.3-Flash`**（**严禁选 `Auto`**）；
> 2. **工作空间**：指向本地 `Resume-submission` 仓库根目录，并确保 `cua-driver` MCP 已挂载、`.env` 已配好钉钉机器人；
> 3. **替换占位符**：将提示词中的 `<姓名>` 替换为你在 `candidates/` 下建立的实际目录名；
> 4. **硬闸门脚本联动（必做）**：所有定时任务启动前统一调用 `python delivery-method/scripts/jobctl.py preflight --candidate <姓名>`；若命中 P0 熔断锁（`exit 2`）直接终止不碰浏览器；
> 5. **电脑与浏览器状态**：工作日保持电脑开机不休眠（macOS 挂 `caffeinate -d`），日常浏览器保持普通桌面窗口可见、不得最小化，网络规则分流确保招聘站点直连。

---

## 任务 1（工作日必开）：早窗无损置顶保活
- **建议触发时间**：工作日 `09:05`
- **锁定模型**：`GLM-5.3-Flash`

```text
请先随机静默等待 1~8 分钟（避免固定整点机械刷新），再开始操作浏览器。

执行任务：早窗在线简历无损置顶保活｜人员：<姓名>。

严格按 delivery-method/01_cua_execution_sop.md 第 4.2 节执行（全程 0 CDP）：
0. 先运行 `python delivery-method/scripts/jobctl.py preflight --candidate <姓名>` 检查 P0 熔断锁；若返回 exit 2 直接中止。
1. BOSS 直聘：进入 /web/geek/resume → 前台点击「个人优势」进入编辑态 → 末尾无损标点/空格交替微调（或无改动直接点「完成」保存）→ 核验编辑态关闭 → 顺手点开 1~2 个高匹配岗位页停留 10~15 秒点亮“刚刚活跃”。
2. 智联招聘：进入 https://i.zhaopin.com/resume → 优先点击刷新或无损微调「个人优势」末尾点击「保存并更新」→ 核验时间戳刷新为当日 → 浏览 1~2 个匹配岗位。
3. 严禁修改简历实质内容；遇登录过期或 P0 验证码立刻停手并运行 `python delivery-method/scripts/jobctl.py trip-breaker --candidate <姓名> --platform BOSS --reason "验证码/异常" --notify`。
```

---

## 任务 2：早窗探岗入池 & 精准投递（模式 A）
- **建议触发时间**：工作日 `09:35`
- **锁定模型**：`GLM-5.3-Flash`

```text
请先随机静默等待 1~5 分钟（打破整点机械感），再开始操作浏览器。

执行任务：模式 A（探岗入池 & 精准投递）｜人员：<姓名>｜窗口：早窗｜本轮投递上限：10 个（最多 12 个；不硬凑 KPI）。

严格按 AGENTS.md 执行（硬约束全部通过 `delivery-method/scripts/jobctl.py` 校验）：
1. 先运行 `python delivery-method/scripts/jobctl.py preflight --candidate <姓名> --window 早窗09:30-11:30 --window-cap 10 --daily-cap 30`，若返回 exit 2（P0 锁或配额满）直接结束。
2. 仅加载模式 A 所需上下文：delivery-method/01_cua_execution_sop.md、delivery-method/02_ai_prompts.md（第 1–2 节）与 candidates/<姓名>/profile.md；全程坚持 0 CDP 铁律（仅用 cua-driver OS 级交互），BOSS 薪资必须 UIA + 截图双通道视觉解码。
3. 宽检索轮换 + 代码级三表去重：
   - 从 profile.md 轮换词库选 2~3 个关键词（早窗优先主攻线词）+ 平台推荐流前 1~2 页扫岗，翻页最多 3 页防反爬；
   - 每个候选岗位先调用 `jobctl.py check-dup --candidate <姓名> --company ... --job-title ... --jd-text ...`（自动含否定语境防误杀与动态黑名单），返回 exit 2 直接略过并用 `jobctl.py log-skip` 留痕。
4. 探岗入池与 5 个微批投递：
   - 通过初筛与上云联网工商背调的 S/A 级好岗，全部先调用 `jobctl.py pool-add` 入池；
   - 调用 `jobctl.py pool-next --candidate <姓名> --limit 5` 每次只取 5 个微批执行（新岗不足自动捞历史存货补投），防长上下文漂移。
5. 话术质检、送达核验与原子落盘：
   - BOSS 开场白发前必须过 `jobctl.py lint-text --candidate <姓名> --kind greeting --text "..."`（自动拦截禁用词、波浪号、国外工具名及相邻 2 岗前 6 字/结尾问句重复）；
   - 点击发送后二次核验界面出现送达态，再调用 `jobctl.py commit-delivery` 原子写 delivery_log.csv、更新 job_pool.csv、落盘 jd_archive/ 快照，并输出脚本返回的 `echo_line`。
6. 遇 P0 验证码或账号异常立刻全局中止，运行 `jobctl.py trip-breaker --candidate <姓名> --platform BOSS --reason "..." --notify` 落盘硬锁并推钉钉，记入 docs/TROUBLESHOOTING.md。
7. 结束时汇总本轮数据与池内剩余存量，并将当日 JD 考点盲区追加至 knowledge/jd_gap_tracker.md。
```

---

## 任务 3：午窗探岗入池 & 精准投递（模式 A）
- **建议触发时间**：工作日 `14:05`
- **锁定模型**：`GLM-5.3-Flash`

```text
请先随机静默等待 1~5 分钟（打破整点机械感），再开始操作浏览器。

执行任务：模式 A（探岗入池 & 精准投递）｜人员：<姓名>｜窗口：午窗｜本轮上限：10 个（与早窗合计当日总量严格不超过 25~30 个；不硬凑 KPI）。

严格按 AGENTS.md 执行（硬约束全部通过 `delivery-method/scripts/jobctl.py` 校验）：
1. 先运行 `python delivery-method/scripts/jobctl.py preflight --candidate <姓名> --window 午窗14:00-16:00 --window-cap 10 --daily-cap 30`，若返回 exit 2（P0 锁或已达日上限）直接结束。
2. 仅加载模式 A 所需上下文：delivery-method/01_cua_execution_sop.md、delivery-method/02_ai_prompts.md（第 1–2 节）与 candidates/<姓名>/profile.md。
3. 从 profile.md 轮换词库选择与早窗错开的 2~3 个关键词（如兜底线/细分方向词）+ 推荐/最新流前 1~2 页扫岗，统一调用 `jobctl.py check-dup` 去重排雷、BOSS 薪资视觉解码与上云联网背调。
4. 垃圾岗调 `jobctl.py log-skip`，S/A 级好岗调 `jobctl.py pool-add`；调用 `jobctl.py pool-next --limit 5` 按 5 个微批择优投递与补投。
5. 发前必过 `jobctl.py lint-text`，送达核验后调 `jobctl.py commit-delivery` 原子落盘并输出 `echo_line`。
6. 遇 P0 验证码或账号异常立刻全局中止，运行 `jobctl.py trip-breaker --candidate <姓名> --platform BOSS --reason "..." --notify` 落盘硬锁并推钉钉，记入 docs/TROUBLESHOOTING.md。
7. 结束时汇总本轮数据与池内剩余存量，补充当日 JD 考点盲区至 knowledge/jd_gap_tracker.md。
```

---

## 任务 4：白天未读巡检 & L2 边界内自动回复（模式 B）
- **建议触发时间**：工作日 `10:45`、`11:30`、`15:15`、`16:15`、`17:15`（与精投窗严格错开，防止抢浏览器）
- **锁定模型**：`GLM-5.3-Flash`

```text
请先随机静默等待 1~3 分钟，再开始操作浏览器。

执行任务：模式 B（低频未读巡检 & L2 边界内自动回复）｜人员：<姓名>。

严格按 AGENTS.md 执行：
0. 先运行 `python delivery-method/scripts/jobctl.py preflight --candidate <姓名>`，若 P0 熔断锁激活（exit 2）直接结束。
1. 仅加载模式 B 所需上下文：delivery-method/01_cua_execution_sop.md（第 7–8 节）、delivery-method/02_ai_prompts.md（第 3 节）、candidates/<姓名>/profile.md（第 5–6 节）与 candidates/<姓名>/delivery/delivery_log.csv。
2. 进入常驻沟通/消息页低频扫描未读红点（严禁按 F5 整页高频刷新）；若无未读消息直接结束。
3. 处理每一条未读消息前，必须先核对右侧聊天框顶部的公司名与 hr_name，严防列表重排串窗；对照 last_reply_at 避免重复回复。
4. 按 L2 白/灰/红三区精准处置（每条回复前带 15~60 秒拟人延迟，短句逗号平铺、无波浪号）：
   - 白名单（索要简历）：先核对附件文件名包含对应版本标识（严禁盲点第一项）再发送 PDF，随后按 02_ai_prompts.md 分场景附带“高效人味基础信息卡”（微调开头引子防查重，严禁主动写原薪、期望薪资、具体小区名）。
   - 白名单（纯事实/基础意向）：严格按 profile.md 口径自然回复（通勤可自然答大概五六公里、二三十分钟）；若 HR 主动发来外包/不合适岗位，只要非诈骗，礼貌简短婉拒关闭对话（避免已读不回拉低账号回复率权重）。
   - 灰名单（薪资初探/项目浅问）：只报 profile.md 对外锚点，严禁泄露保密兜底线与原薪，将所报口径记入 committed_facts。
   - 红线熔断（P1 单人挂起）：遇约具体面试时间先发缓冲语、遇追问具体小区名/详细住址/压薪/要微信手机号/深度业务追问严禁回复；仅挂起该 HR（status 标为 待人工接管），不阻塞本轮其他未读消息。
5. 发信息卡前必过 `jobctl.py lint-text --kind l2_info_card`（硬防原薪/期望薪资/小区名泄露）；每次回复或挂起后，调用 `jobctl.py update-reply --candidate <姓名> --company ... --hr-name ... --status ... --committed-facts ... --notes ...` 原子留痕，并将重要对话摘录追加至 delivery/jd_archive/ 对应快照文件（如存在）。
6. 通知规则：
   - 遇 P0 验证码或账号异常：立刻全局中止，运行 `python delivery-method/scripts/jobctl.py trip-breaker --candidate <姓名> --platform BOSS --reason "..." --notify` 落盘硬锁并推钉钉。
   - 本轮存在任意 P1 挂起项（约面/追问小区名/压薪等）：本轮巡检结束时，汇总调用 python delivery-method/scripts/notify_dingtalk.py --level P1 按 5 行固定卡片格式推钉钉。
```

---

## 任务 5：状态回填、48h 二次唤醒 & 漏斗复盘（模式 C）
- **建议触发时间**：每周二、周四 `10:30`
- **锁定模型**：`GLM-5.3-Flash`

```text
请先随机静默等待 1~5 分钟，再开始操作浏览器。

执行任务：模式 C（状态回填、48h 二次唤醒 & 漏斗复盘）｜人员：<姓名>。

严格按 AGENTS.md 执行：
1. 仅加载模式 C 所需上下文：delivery-method/03_review_and_funnel.md、delivery-method/02_ai_prompts.md（第 4 节），以及 candidates/<姓名>/delivery/ 下的 delivery_log.csv、job_pool.csv、skipped_log.csv 与 review_report.md。
2. 使用 cua-driver（0 CDP）低频扫描 BOSS/智联沟通与投递记录前 2~3 页，批量更新 delivery_log.csv 中的 status（已读未回/索要简历/不合适等）。
3. 筛选已发简历或已读未回超过 24~48 小时、且 followup_48h 仍为未触发的 S/A 级岗位，先核对右侧聊天框抬头（公司名 + hr_name），按 02_ai_prompts.md 第 4 节补发 1 条 40~60 字高价值增量跟进（绝不催促，无波浪号），带 20~45 秒随机间隔，更新 followup_48h 为已唤醒并写入 last_reply_at。
4. 遇 P0 验证码立即中止并调用 notify_dingtalk.py --level P0 推钉钉。
5. 结束时运行 `python delivery-method/scripts/jobctl.py funnel-report --candidate <姓名>` 精确计算核心漏斗（已读率、索要简历率、约面率）、各 search_keyword 产出与垃圾率、开场白骨架 A/B/C 转化率及 48h 唤醒名单，若距上次复盘满 3 天则将报告同步写入 review_report.md。
```
