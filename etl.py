# -*- coding: utf-8 -*-
"""ETL: BOSS 直聘 CSV 原始数据 -> SQLite (jobs / skills / benefits)。

用法: python etl.py
"""
import re
import sqlite3
from pathlib import Path

import pandas as pd

RAW_DIR = Path(__file__).parent / "data" / "raw"
DB_PATH = Path(__file__).parent / "db" / "job.db"

# 经验描述 -> 统一分组
EXP_MAP = [
    ("10年", "10年以上"),
    ("5-10", "5-10年"),
    ("3-5", "3-5年"),
    ("1-3", "1-3年"),
    ("在校", "应届/在校"),
    ("应届", "应届/在校"),
]

EDU_MAP = [
    ("博", "博士"),
    ("硕", "硕士"),
    ("本", "本科"),
    ("大", "大专"),
    ("高", "高中及以下"),
    ("不限", "不限"),
]

SIZE_MAP = [
    ("10000", "10000人以上"),
    ("1000", "1000-9999人"),
    ("500", "500-999人"),
    ("100", "100-499人"),
    ("20", "20-99人"),
    ("0", "0-20人"),
]


def parse_salary(s):
    """解析薪资 -> (类型, 下限, 上限, 均值, 折算月薪K)。

    日薪: 下限/上限/均值单位为 元/天，折算月薪按 22 天/月估算；
    月薪: 单位为 K/月。
    """
    if not isinstance(s, str):
        return ("面议", None, None, None, None)
    t = s.strip().upper()
    if not t or "面议" in t:
        return ("面议", None, None, None, None)

    daily = "元/天" in t or "每天" in t
    m = re.search(r"(\d+(?:\.\d+)?)\s*[-~至]\s*(\d+(?:\.\d+)?)(?:\s*K)?\s*(?:·\d+薪)?", t)
    if m:
        lo, hi = float(m.group(1)), float(m.group(2))
        mid = (lo + hi) / 2
        if daily:
            return ("日薪", lo, hi, mid, mid / 1000 * 22)
        return ("月薪", lo, hi, mid, mid)

    # 单值薪资，如 "15K" / "1.5万" / "8千"
    for pat, unit in [(r"(\d+(?:\.\d+)?)\s*K", 1.0),
                      (r"(\d+(?:\.\d+)?)\s*万", 10.0),
                      (r"(\d+(?:\.\d+)?)\s*千", 1.0)]:
        m = re.search(pat, t)
        if m:
            v = float(m.group(1)) * unit
            return ("月薪", v, v, v, v)
    return ("未知", None, None, None, None)


def norm_exp(v):
    if not isinstance(v, str):
        return "不限"
    for key, out in EXP_MAP:
        if key in v:
            return out
    return "不限" if "不限" in v else "其他"


def norm_edu(v):
    if not isinstance(v, str):
        return "不限"
    for key, out in EDU_MAP:
        if key in v:
            return out
    return "不限"


def norm_size(v):
    if not isinstance(v, str):
        return "未知"
    for key, out in SIZE_MAP:
        if key in v:
            return out
    return v


def load_raw():
    frames = []
    for f in RAW_DIR.glob("*.csv"):
        keyword, city = f.stem.split("_")[0], f.stem.split("_")[1]
        df = pd.read_csv(f, encoding="utf-8-sig", dtype=str)
        df["关键词"] = keyword
        df["来源城市"] = city
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def clean(df):
    # 去重 + 剔除已失效岗位
    df = df.drop_duplicates(subset="link", keep="first")
    df = df[~df["已失效"].astype(str).str.lower().isin(["true", "1"])]
    df = df.dropna(subset=["link"])

    # 薪资解析
    parsed = df["薪资"].map(parse_salary)
    df["薪资类型"] = parsed.map(lambda x: x[0])
    df["薪资下限"] = parsed.map(lambda x: x[1])
    df["薪资上限"] = parsed.map(lambda x: x[2])
    df["薪资均值"] = parsed.map(lambda x: x[3])
    df["折算月薪"] = parsed.map(lambda x: x[4])

    df["经验"] = df["经验"].map(norm_exp)
    df["学历"] = df["学历"].map(norm_edu)
    df["规模"] = df["规模"].map(norm_size)
    df["公司"] = df["公司"].fillna("未知")
    df["职位"] = df["职位"].fillna("未知")
    return df


def to_sqlite(df):
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    job = df[
        [
            "link", "职位", "城市", "区域", "关键词", "来源城市", "公司",
            "薪资", "薪资类型", "薪资下限", "薪资上限", "薪资均值", "折算月薪",
            "经验", "学历", "领域", "性质", "规模", "技能标签", "福利标签",
            "岗位要求和职责",
        ]
    ]

    conn = sqlite3.connect(DB_PATH)
    job.to_sql("jobs", conn, index=True, index_label="id", if_exists="replace")

    # 技能标签 -> 长表（去掉 "XX经验" 这类描述性词条）
    skills = (
        df[["link", "技能标签"]]
        .dropna(subset=["技能标签"])
        .assign(skill=lambda d: d["技能标签"].str.split())
        .explode("skill")
    )
    skills = skills[~skills["skill"].str.endswith("经验") & (skills["skill"] != "") & skills["skill"].notna()]
    skill_id = pd.read_sql("SELECT id, link FROM jobs", conn)
    skills = skills.merge(skill_id, on="link", how="inner")[["id", "skill"]]
    skills.to_sql("skills", conn, index=False, if_exists="replace")

    # 福利标签 -> 长表
    benefits = (
        df[["link", "福利标签"]]
        .dropna(subset=["福利标签"])
        .assign(benefit=lambda d: d["福利标签"].str.split())
        .explode("benefit")
    )
    benefits = benefits[benefits["benefit"].notna() & (benefits["benefit"] != "")]
    benefits = benefits.merge(skill_id, on="link", how="inner")[["id", "benefit"]]
    benefits.to_sql("benefits", conn, index=False, if_exists="replace")

    conn.executescript(
        """
        CREATE INDEX idx_jobs_city ON jobs(城市);
        CREATE INDEX idx_jobs_keyword ON jobs(关键词);
        CREATE INDEX idx_jobs_exp ON jobs(经验);
        CREATE INDEX idx_skills_skill ON skills(skill);
        CREATE INDEX idx_benefits_benefit ON benefits(benefit);
        """
    )
    conn.commit()
    n_jobs = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
    n_skills = conn.execute("SELECT COUNT(DISTINCT skill) FROM skills").fetchone()[0]
    n_benefits = conn.execute("SELECT COUNT(DISTINCT benefit) FROM benefits").fetchone()[0]
    conn.close()
    print(f"[OK] jobs={n_jobs}, 去重技能={n_skills}, 去重福利={n_benefits} -> {DB_PATH}")


if __name__ == "__main__":
    df = load_raw()
    print(f"[ETL] 原始行数 = {len(df)}")
    df = clean(df)
    print(f"[ETL] 清洗后行数 = {len(df)}")
    to_sqlite(df)
    print(
        df.groupby("薪资类型")["薪资均值"]
        .agg(["count", "mean"])
        .round(1)
        .to_string()
    )