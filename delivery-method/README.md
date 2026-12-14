# 投递方式与通用执行规范（`delivery-method` 分支）

本目录沉淀与个人隐私完全解耦的**全岗位通用精投方法论、对话式适配引擎、风控硬闸门脚本与面战体系**：

- [00_onboarding_interview.md](./00_onboarding_interview.md)：Phase 1 全岗位对话式个人适配引擎（策划/运营/产品/设计/研发/职能通用）
- [01_cua_execution_sop.md](./01_cua_execution_sop.md)：0-CDP 执行 SOP（`cua-driver` MCP）、宽检索探岗入池、4 维简历权重保活、WorkBuddy 定时排班与 P0/P1 熔断规范
- [02_ai_prompts.md](./02_ai_prompts.md)：通用 30/70 评分尺子、去 AI 味开场白骨架公式（含策划/产品等示范）、L2 边界内自动回复与高效基础信息卡
- [03_review_and_funnel.md](./03_review_and_funnel.md)：四表一档后台记录模块（`job_pool` / `delivery_log` / `skipped_log` / `jd_archive` / `review_report`）与漏斗诊断阈值
- [04_macos_setup_and_test.md](./04_macos_setup_and_test.md)：macOS 端浏览器选型、TCC 权限与 `cua-driver` 绝对路径配置、独立建仓与 5 步验收清单
- [05_workbuddy_schedules.md](./05_workbuddy_schedules.md)：WorkBuddy 白天定时任务一键复制提示词清单（已全面接入 `jobctl.py` 确定性硬闸门）
- [06_github_benchmark_audit.md](./06_github_benchmark_audit.md)：GitHub 6 大开源防封方案技术拆解与 WorkBuddy 4 层防漂移架构
- [07_resume_and_interview_playbook.md](./07_resume_and_interview_playbook.md)：全岗位简历优化、作品集包装与面试备战手册（配合 `skills/interview-prep/SKILL.md`）
- [scripts/setup_doctor.py](./scripts/setup_doctor.py)：跨平台（macOS / Windows）0-CDP 环境一键体检与傻瓜式设置引导脚本（自动查路径、查 `mcp.json`、查 Win UIPI 提权、macOS 支持 `--open-mac-settings` 一键弹出辅助功能与录屏权限窗口）
- [scripts/jobctl.py](./scripts/jobctl.py)：零依赖确定性硬闸门引擎 CLI（支持通过 `profile_rules.json` 自定义个人排雷词与禁用词）
- [scripts/test_jobctl.py](./scripts/test_jobctl.py)：`jobctl.py` 自动化单元测试套件
- [scripts/notify_dingtalk.py](./scripts/notify_dingtalk.py)：零依赖钉钉群机器人 Webhook 推送脚本
