# 人员资料与个人投递复盘目录（`candidates` 分支）

按**人员姓名**划分独立目录，每个人的**档案、多版本简历、专属知识库、投递记录与复盘报告**严格归属在本人名下，确保任何 AI 模型读取时精确对应、绝不串台。

## 新增人员方式
复制 `_template/` 并重命名为 `candidates/<姓名>/`，填完 `profile.md` 并放入简历文件即可投入使用：

```text
candidates/<姓名>/
├── profile.md                   # 目标岗位、城市、薪资底牌、排雷项、在线简历 SEO 词、绑定浏览器
├── resumes/                     # 简历母版与多版本分流简历（PDF/Word/MD）
├── knowledge/                   # 个人项目知识库 + 每日 JD 盲区补强清单
│   ├── README.md
│   └── jd_gap_tracker.md
└── delivery/                    # 个人专属投递记录与复盘模块
    ├── delivery_log.csv         # 标准化投递台账（每投必记、防重、追踪状态）
    └── review_report.md         # 阶段性漏斗转化复盘报告
```
