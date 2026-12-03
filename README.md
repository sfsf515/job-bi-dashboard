# 招聘市场数据分析看板（Job Market BI Dashboard）

基于 **Python + SQLite + Streamlit** 的 BI 数据分析看板，对 BOSS 直聘爬取的招聘数据进行
ETL 清洗、入库、多维分析与交互式可视化。

## 看板预览

![看板总览页](assets/screenshot.png)

## 功能特性

- **SQL 为核心**：所有筛选与聚合均通过参数化 SQL 查询 SQLite 完成（`db_helper.py`）
- **7 个看板页面**：
  - 📊 总览：KPI 指标卡、城市 / 关键词维度统计、关键词 × 城市热力图
  - 💰 薪资分析：薪资分布直方图 + 箱线图、分城市 / 分关键词箱线对比、高薪岗位 Top 10
  - 🛠️ 技能分析：全库技能 Top 20、分关键词 / 分城市技能 Top 15、技能明细表
  - 🎓 经验与学历：要求分布 + 各分组平均薪资
  - 🏢 公司与福利：招聘大户 Top 15、福利标签 Top 20、公司规模分布
  - 🔍 SQL 实验室：直接对只读连接执行 SQL（仅允许 SELECT / WITH / EXPLAIN）
  - 📋 岗位明细：关键词搜索 + 可点击跳转岗位链接
- **安全**：侧边栏筛选与 SQL 实验室全程参数化 / 语句白名单，杜绝注入；数据库以只读模式打开
- **冒烟测试**：`scripts/smoke_test.py` 基于 Streamlit AppTest 逐页回归，含 SQL 拦截用例

## 技术栈

| 层 | 选型 |
|---|---|
| 语言 | Python 3.13 |
| 数据库 | SQLite（`db/job.db`，ETL 生成） |
| BI 展示 | Streamlit |
| 可视化 | Plotly |
| 数据处理 | Pandas |

## 架构与数据流

```
data/raw/*.csv (BOSS 直聘原始爬取)
        │  etl.py
        ▼
清洗: 去重 / 剔除失效岗位 / 薪资解析 / 经验·学历·规模归一化 / 技能·福利拆长表
        │
        ▼
db/job.db  ── jobs (岗位宽表)
           ├── skills (技能长表, job_id → skill)
           └── benefits (福利长表, job_id → benefit)
        │  db_helper.py (参数化 SQL)
        ▼
app.py (Streamlit 看板, 7 页面)
```

## 数据库设计

- `jobs`：岗位宽表（职位 / 公司 / 城市 / 关键词 / 薪资类型 / 薪资下限·上限·均值 /
  折算月薪 / 经验 / 学历 / 领域 / 性质 / 规模 / 技能标签 / 福利标签 / JD 全文等）
- `skills`：`(id, skill)` 长表，技能标签按空格拆分，剔除「XX经验」类描述词条
- `benefits`：`(id, benefit)` 长表

薪资口径说明：日薪岗位保留「元/天」原生口径，另按 22 天/月折算月薪列（`折算月薪`）
用于跨薪资类型的横向对比；月薪岗位单位为 K/月。

## 快速开始

```bash
pip install -r requirements.txt

# 1. ETL 入库（数据已在 data/raw/ 下，可直接跑）
python etl.py

# 2. 可选：冒烟测试
python scripts/smoke_test.py

# 3. 启动看板
streamlit run app.py
```

## 数据说明

数据为 2026-11-21 爬取的 BOSS 直聘岗位：5 个关键词（大数据开发 / 实时计算 / 数据仓库 /
数据工程师 / 数据开发 / Flink）× 4 城市（杭州 / 深圳 / 广州 / 无锡），共 21 个 CSV、
清洗后 325 条岗位。**当前全部为实习岗位（日薪口径）**，重新爬取全职岗位后无需改动代码，
`etl.py` 已支持月薪（K/月）与日薪混合解析。

隐私说明：入库的原始 CSV 已剔除招聘者个人标识字段（HR 姓名、HR 活跃状态等），
仅保留岗位公开信息。

## 与 GitHub 同类项目对比

调研于 2026-12-03：

| 项目 | Stars | 与本项目的区别 |
|---|---|---|
| apache/superset | 75.8k | 企业级通用 BI 平台（工具型），非个人分析项目 |
| streamlit/streamlit | 46.6k | 本项目使用的看板框架 |
| plotly/dash | 24.5k | 备选看板框架 |
| xxlong2333/Recruitment-data-analysis-... | 8 | 招聘分析方向最接近，但无 SQLite 建模与 SQL 实验室，代码组织较散 |
| VinsonGuo/BossZhipinAnalysis | 6 | 同源数据（BOSS 直聘），仅静态分析脚本，无交互看板 |
| congjimi814-spec/boss-analysis | 1 | Flask 版，缺少 ETL 分层与测试 |

本项目的差异化：ETL / SQL 建模 / 看板分层清晰、参数化 SQL 贯穿全链路、附带自动化冒烟测试，
可直接作为课程设计或求职作品运行演示。

## 目录结构

```
job-bi-dashboard/
├── app.py               # Streamlit 看板入口（7 页面）
├── etl.py               # ETL：CSV -> 清洗 -> SQLite
├── db_helper.py         # SQLite 只读连接 + 参数化查询封装
├── requirements.txt
├── data/raw/            # 21 个原始 CSV（不入库版本控制亦可）
├── db/job.db            # ETL 产物（gitignore）
└── scripts/smoke_test.py # AppTest 冒烟测试
```

## 后续可扩展

- 定时爬取增量入库（apscheduler），看板展示历史趋势
- 引入 LLM 对 JD 做岗位职责主题抽取
- 薪资预测 / 岗位推荐模型（对标 [xxlong2333](https://github.com/xxlong2333/Recruitment-data-analysis-visualization-prediction-and-recommendation-system)）
- 部署到 Streamlit Community Cloud / 云服务器