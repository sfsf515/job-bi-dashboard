# -*- coding: utf-8 -*-
"""SQLite 连接与查询封装：所有页面共用同一个 WHERE 过滤逻辑。"""
import sqlite3
from pathlib import Path

import pandas as pd

DB_PATH = Path(__file__).parent / "db" / "job.db"


def get_conn() -> sqlite3.Connection:
    """只读连接：看板场景不允许误写数据库。"""
    return sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True,
                           check_same_thread=False)


def get_dimensions() -> dict:
    """侧边栏筛选项的候选值。"""
    with get_conn() as conn:
        return {
            "城市": pd.read_sql(
                "SELECT DISTINCT 城市 FROM jobs WHERE 城市 IS NOT NULL ORDER BY 城市", conn
            )["城市"].tolist(),
            "关键词": pd.read_sql(
                "SELECT DISTINCT 关键词 FROM jobs WHERE 关键词 IS NOT NULL ORDER BY 关键词", conn
            )["关键词"].tolist(),
            "经验": pd.read_sql(
                "SELECT DISTINCT 经验 FROM jobs WHERE 经验 IS NOT NULL ORDER BY 经验", conn
            )["经验"].tolist(),
            "学历": pd.read_sql(
                "SELECT DISTINCT 学历 FROM jobs WHERE 学历 IS NOT NULL ORDER BY 学历", conn
            )["学历"].tolist(),
        }


def build_where(cities, keywords, exps, edus, has_salary) -> tuple[str, tuple]:
    """把筛选条件编译成参数化 WHERE 子句，杜绝 SQL 注入。"""
    conds, params = [], []
    for col, vals in (("城市", cities), ("关键词", keywords), ("经验", exps), ("学历", edus)):
        if vals:
            conds.append(f"{col} IN ({','.join('?' * len(vals))})")
            params.extend(vals)
    if has_salary:
        conds.append("薪资均值 IS NOT NULL")
    where = ("WHERE " + " AND ".join(conds)) if conds else ""
    return where, tuple(params)


def load_jobs(where: str, params: tuple) -> pd.DataFrame:
    query = f"SELECT * FROM jobs {where}"
    with get_conn() as conn:
        return pd.read_sql(query, conn, params=params)


def load_skills(where: str, params: tuple) -> pd.DataFrame:
    query = f"""
        SELECT s.skill
        FROM skills s JOIN jobs j ON s.id = j.id
        {where}
    """
    with get_conn() as conn:
        return pd.read_sql(query, conn, params=params)


def load_benefits(where: str, params: tuple) -> pd.DataFrame:
    query = f"""
        SELECT b.benefit
        FROM benefits b JOIN jobs j ON b.id = j.id
        {where}
    """
    with get_conn() as conn:
        return pd.read_sql(query, conn, params=params)