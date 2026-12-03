# -*- coding: utf-8 -*-
"""AppTest 冒烟测试：逐页运行看板，检查是否有运行时异常。

用法: python scripts/smoke_test.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from streamlit.testing.v1 import AppTest

PAGES = ["📊 总览", "💰 薪资分析", "🛠️ 技能分析", "🎓 经验与学历",
         "🏢 公司与福利", "🔍 SQL 实验室", "📋 岗位明细"]

at = AppTest.from_file(str(Path(__file__).parent.parent / "app.py"),
                       default_timeout=60)
at.run()
if at.exception:
    print("[FAIL] 初始加载:", [str(e.value) for e in at.exception])
    sys.exit(1)
print("[OK] 初始加载")

for page in PAGES:
    at.sidebar.radio[0].set_value(page).run()
    if at.exception:
        print(f"[FAIL] {page}:", [str(e.value) for e in at.exception])
        sys.exit(1)
    print(f"[OK] {page}")

# SQL 实验室：正常查询 + 非法语句拦截
at.sidebar.radio[0].set_value("🔍 SQL 实验室").run()
at.text_area[0].set_value("SELECT COUNT(*) AS n FROM jobs").run()
at.button[0].click().run()
if at.exception:
    print("[FAIL] SQL 正常查询:", [str(e.value) for e in at.exception])
    sys.exit(1)

at.text_area[0].set_value("DROP TABLE jobs").run()
at.button[0].click().run()
if at.exception:
    print("[FAIL] SQL 拦截:", [str(e.value) for e in at.exception])
    sys.exit(1)
if not any("只允许 SELECT" in str(e.value) for e in at.error):
    print("[FAIL] SQL 拦截提示未出现")
    sys.exit(1)
print("[OK] SQL 正常查询 + 非法语句拦截")

print("全部页面通过。")