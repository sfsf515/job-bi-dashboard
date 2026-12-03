# -*- coding: utf-8 -*-
"""招聘市场数据分析看板 — Streamlit 入口。

运行: streamlit run app.py
数据: db/job.db（由 etl.py 生成）
"""
import sqlite3
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

import db_helper as dbh

st.set_page_config(page_title="招聘市场数据分析看板", page_icon="📊", layout="wide")
px.defaults.color_discrete_sequence = px.colors.qualitative.Set2


# ---------------------------------------------------------------- 公共部分

@st.cache_data(ttl=3600, show_spinner=False)
def cached_jobs(where: str, params: tuple) -> pd.DataFrame:
    return dbh.load_jobs(where, params)


@st.cache_data(ttl=3600, show_spinner=False)
def cached_skills(where: str, params: tuple) -> pd.DataFrame:
    return dbh.load_skills(where, params)


@st.cache_data(ttl=3600, show_spinner=False)
def cached_benefits(where: str, params: tuple) -> pd.DataFrame:
    return dbh.load_benefits(where, params)


def salary_unit(df: pd.DataFrame):
    """根据当前数据的薪资类型决定展示口径。"""
    types = set(df["薪资类型"].dropna())
    if types == {"日薪"}:
        return "薪资均值", "日薪(元/天)"
    if types == {"月薪"}:
        return "薪资均值", "月薪(K/月)"
    return "折算月薪", "折算月薪(K/月)"


def empty_guard(df: pd.DataFrame):
    if df.empty:
        st.warning("当前筛选条件下没有岗位数据，请在左侧调整筛选。")
        st.stop()


# ---------------------------------------------------------------- 各页面

def render_overview(df: pd.DataFrame, col: str, label: str):
    st.header("📊 总览")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("岗位总数", f"{len(df):,}")
    c2.metric("公司数", f"{df['公司'].nunique():,}")
    c3.metric("城市数", f"{df['城市'].nunique():,}")
    mean_salary = df[col].mean() if df[col].notna().any() else float("nan")
    c4.metric(f"平均{label.split('(')[0]}", f"{mean_salary:.1f}")

    st.divider()
    st.subheader("城市维度")
    c1, c2 = st.columns(2)
    city_stats = (
        df.groupby("城市")
        .agg(岗位数=("link", "count"), 平均薪资=(col, "mean"))
        .reset_index()
        .sort_values("岗位数", ascending=False)
    )
    c1.plotly_chart(
        px.bar(city_stats, x="城市", y="岗位数", color="城市",
               text_auto=True, title="各城市岗位数"),
        width="stretch",
    )
    c2.plotly_chart(
        px.bar(city_stats.sort_values("平均薪资", ascending=False),
               x="城市", y="平均薪资", color="城市", text_auto=".1f",
               title=f"各城市平均{label}"),
        width="stretch",
    )

    st.divider()
    st.subheader("关键词维度")
    c1, c2 = st.columns(2)
    kw_stats = (
        df.groupby("关键词")
        .agg(岗位数=("link", "count"), 平均薪资=(col, "mean"))
        .reset_index()
        .sort_values("岗位数", ascending=False)
    )
    c1.plotly_chart(
        px.bar(kw_stats, x="关键词", y="岗位数", color="关键词",
               text_auto=True, title="各关键词岗位数"),
        width="stretch",
    )
    c2.plotly_chart(
        px.bar(kw_stats.sort_values("平均薪资", ascending=False),
               x="关键词", y="平均薪资", color="关键词", text_auto=".1f",
               title=f"各关键词平均{label}"),
        width="stretch",
    )

    st.divider()
    st.subheader("关键词 × 城市 岗位分布")
    pivot = df.pivot_table(index="关键词", columns="城市", values="link",
                           aggfunc="count", fill_value=0)
    if pivot.shape[0] > 1 and pivot.shape[1] > 1:
        st.plotly_chart(
            px.imshow(pivot, text_auto=True, aspect="auto",
                      color_continuous_scale="Blues",
                      labels=dict(x="城市", y="关键词", color="岗位数")),
            width="stretch",
        )


def render_salary(df: pd.DataFrame, col: str, label: str):
    st.header("💰 薪资分析")
    valid = df[df[col].notna()]
    if valid.empty:
        st.warning("当前筛选下没有可统计的薪资数据。")
        return

    st.subheader(f"{label} 分布")
    st.plotly_chart(
        px.histogram(valid, x=col, nbins=24, marginal="box",
                     labels={col: label}, title=f"{label}分布·箱线"),
        width="stretch",
    )

    st.divider()
    st.subheader("薪资对比")
    c1, c2 = st.columns(2)
    c1.plotly_chart(
        px.box(valid, x="城市", y=col, color="城市", points="all",
               labels={col: label}, title=f"各城市{label}分布"),
        width="stretch",
    )
    c2.plotly_chart(
        px.box(valid, x="关键词", y=col, color="关键词", points="all",
               labels={col: label}, title=f"各关键词{label}分布"),
        width="stretch",
    )

    st.divider()
    st.subheader("高薪岗位 Top 10")
    top = valid.sort_values("薪资上限", ascending=False).head(10)
    st.dataframe(
        top[["职位", "公司", "城市", "关键词", "薪资", "经验", "学历"]],
        width="stretch", hide_index=True,
    )


def render_skills(df: pd.DataFrame, where: str, params: tuple):
    st.header("🛠️ 技能分析")
    skills = cached_skills(where, params)
    if skills.empty:
        st.warning("当前筛选下没有技能标签数据。")
        return
    counts = skills["skill"].value_counts()
    total = len(df)

    st.subheader("全库 Top 20 技能")
    top20 = counts.head(20).sort_values()
    st.plotly_chart(
        px.bar(x=top20.values, y=top20.index, orientation="h",
               text_auto=True, labels={"x": "出现次数", "y": "技能"},
               title="技能出现次数 Top 20"),
        width="stretch",
    )

    st.divider()
    st.subheader("分维度技能 Top 15")
    c1, c2 = st.columns(2)
    kw = c1.selectbox("选择关键词", sorted(df["关键词"].dropna().unique()))
    city = c2.selectbox("选择城市", sorted(df["城市"].dropna().unique()))

    kw_skills = cached_skills(
        *extend_where(where, params, "j.关键词 = ?", (kw,))
    )["skill"].value_counts().head(15)
    city_skills = cached_skills(
        *extend_where(where, params, "j.城市 = ?", (city,))
    )["skill"].value_counts().head(15)

    c1.plotly_chart(
        px.bar(x=kw_skills.values, y=kw_skills.index, orientation="h",
               text_auto=True, labels={"x": "出现次数", "y": "技能"},
               title=f"「{kw}」技能 Top 15"),
        width="stretch",
    )
    c2.plotly_chart(
        px.bar(x=city_skills.values, y=city_skills.index, orientation="h",
               text_auto=True, labels={"x": "出现次数", "y": "技能"},
               title=f"「{city}」技能 Top 15"),
        width="stretch",
    )

    st.divider()
    st.subheader("技能明细 Top 30")
    detail = counts.head(30).rename_axis("技能").reset_index(name="出现次数")
    detail["岗位占比(%)"] = (detail["出现次数"] / total * 100).round(1)
    st.dataframe(detail, width="stretch", hide_index=True)


def extend_where(where: str, params: tuple, cond: str, new_params: tuple):
    """在现有 WHERE 上追加一个 AND 条件，参数顺序保持一致。"""
    new_where = f"{where} AND {cond}" if where else f"WHERE {cond}"
    return new_where, params + new_params


def render_exp_edu(df: pd.DataFrame, col: str, label: str):
    st.header("🎓 经验与学历")
    c1, c2 = st.columns(2)
    exp_counts = df["经验"].value_counts()
    c1.plotly_chart(
        px.bar(x=exp_counts.index, y=exp_counts.values, text_auto=True,
               labels={"x": "经验要求", "y": "岗位数"}, title="经验要求分布"),
        width="stretch",
    )
    edu_counts = df["学历"].value_counts()
    c2.plotly_chart(
        px.bar(x=edu_counts.index, y=edu_counts.values, text_auto=True,
               labels={"x": "学历要求", "y": "岗位数"}, title="学历要求分布"),
        width="stretch",
    )

    st.divider()
    c1, c2 = st.columns(2)
    exp_salary = (
        df.groupby("经验")[col].mean().round(1)
        .reset_index()
        .rename(columns={col: f"平均{label}"})
        .sort_values(f"平均{label}", ascending=False)
    )
    c1.plotly_chart(
        px.bar(exp_salary, x="经验", y=f"平均{label}", text_auto=".1f",
               title=f"各经验要求平均{label}"),
        width="stretch",
    )
    edu_salary = (
        df.groupby("学历")[col].mean().round(1)
        .reset_index()
        .rename(columns={col: f"平均{label}"})
        .sort_values(f"平均{label}", ascending=False)
    )
    c2.plotly_chart(
        px.bar(edu_salary, x="学历", y=f"平均{label}", text_auto=".1f",
               title=f"各学历要求平均{label}"),
        width="stretch",
    )


def render_company(df: pd.DataFrame, where: str, params: tuple):
    st.header("🏢 公司与福利")
    c1, c2 = st.columns(2)
    top_company = df["公司"].value_counts().head(15).sort_values()
    c1.plotly_chart(
        px.bar(x=top_company.values, y=top_company.index, orientation="h",
               text_auto=True, labels={"x": "岗位数", "y": "公司"},
               title="招聘岗位数 Top 15 公司"),
        width="stretch",
    )
    size_counts = df["规模"].value_counts()
    c2.plotly_chart(
        px.bar(x=size_counts.index, y=size_counts.values, text_auto=True,
               labels={"x": "公司规模", "y": "岗位数"}, title="公司规模分布"),
        width="stretch",
    )

    st.divider()
    st.subheader("福利标签 Top 20")
    benefits = cached_benefits(where, params)
    if not benefits.empty:
        top_benefits = benefits["benefit"].value_counts().head(20).sort_values()
        st.plotly_chart(
            px.bar(x=top_benefits.values, y=top_benefits.index, orientation="h",
                   text_auto=True, labels={"x": "出现次数", "y": "福利"},
                   title="福利标签出现次数 Top 20"),
            width="stretch",
        )


def render_sql_lab():
    st.header("🔍 SQL 实验室")
    st.caption("直接对只读 SQLite 连接执行查询（仅允许 SELECT / WITH / EXPLAIN）。")

    with st.expander("查看表结构"):
        with dbh.get_conn() as conn:
            for table in ("jobs", "skills", "benefits"):
                cols = pd.read_sql(f"PRAGMA table_info({table})", conn)
                st.markdown(f"**表 {table}**")
                st.dataframe(cols[["name", "type"]], hide_index=True,
                             width="stretch")

    sql = st.text_area(
        "SQL",
        value="""-- 示例：各关键词岗位数、平均日薪、最高日薪上限
SELECT 关键词,
       COUNT(*)                            AS 岗位数,
       ROUND(AVG(薪资均值), 1)              AS 平均日薪,
       MAX(薪资上限)                        AS 最高日薪上限
FROM jobs
GROUP BY 关键词
ORDER BY 岗位数 DESC;""",
        height=180,
    )

    if st.button("执行", type="primary"):
        stmt = sql.strip().rstrip(";").lstrip()
        head = stmt.split(None, 1)[0].upper() if stmt else ""
        if head not in ("SELECT", "WITH", "EXPLAIN"):
            st.error("只允许 SELECT / WITH / EXPLAIN 查询。")
            return
        try:
            with dbh.get_conn() as conn:
                result = pd.read_sql(stmt, conn)
            st.caption(f"共 {len(result)} 行")
            st.dataframe(result, width="stretch")
        except (sqlite3.Error, pd.errors.DatabaseError) as e:
            st.error(f"SQL 执行失败：{e}")


def render_details(df: pd.DataFrame, where: str, params: tuple):
    st.header("📋 岗位明细")
    search = st.text_input("搜索职位 / 公司 / 技能", placeholder="例如：Flink")
    if search:
        cond = "(职位 LIKE ? OR 公司 LIKE ? OR 技能标签 LIKE ?)"
        like = f"%{search}%"
        where, params = extend_where(where, params, cond, (like, like, like))
        df = cached_jobs(where, params)

    cols = ["职位", "公司", "城市", "关键词", "薪资", "经验", "学历", "规模",
            "技能标签", "link"]
    show = df[cols].rename(columns={"link": "链接"})
    st.caption(f"共 {len(show)} 条岗位")
    st.dataframe(
        show,
        width="stretch",
        hide_index=True,
        height=640,
        column_config={"链接": st.column_config.LinkColumn(
            "链接", display_text="查看岗位",
        )},
    )


# ---------------------------------------------------------------- 主流程

dims = dbh.get_dimensions()
with st.sidebar:
    st.title("📊 招聘数据分析")
    cities = st.multiselect("城市", dims["城市"], default=dims["城市"])
    keywords = st.multiselect("关键词", dims["关键词"], default=dims["关键词"])
    exps = st.multiselect("经验", dims["经验"], default=dims["经验"])
    edus = st.multiselect("学历", dims["学历"], default=dims["学历"])
    has_salary = st.toggle("仅看有薪资岗位", value=False)
    st.divider()
    st.caption("数据来源：BOSS 直聘爬取（2026-11-21）\n"
               "当前数据均为实习岗位（日薪口径）。")

    page = st.radio(
        "页面",
        ["📊 总览", "💰 薪资分析", "🛠️ 技能分析", "🎓 经验与学历",
         "🏢 公司与福利", "🔍 SQL 实验室", "📋 岗位明细"],
    )

where, params = dbh.build_where(cities, keywords, exps, edus, has_salary)
df = cached_jobs(where, params)
col, label = salary_unit(df)

if page == "📊 总览":
    empty_guard(df)
    render_overview(df, col, label)
elif page == "💰 薪资分析":
    empty_guard(df)
    render_salary(df, col, label)
elif page == "🛠️ 技能分析":
    empty_guard(df)
    render_skills(df, where, params)
elif page == "🎓 经验与学历":
    empty_guard(df)
    render_exp_edu(df, col, label)
elif page == "🏢 公司与福利":
    empty_guard(df)
    render_company(df, where, params)
elif page == "🔍 SQL 实验室":
    render_sql_lab()
elif page == "📋 岗位明细":
    empty_guard(df)
    render_details(df, where, params)