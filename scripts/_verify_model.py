"""只读校验：ORM 模型声明 vs 数据库真实结构，逐项对比。

不写任何数据，不调 create_all，只读。
跑法：.venv/Scripts/python.exe _verify_model.py
"""

from sqlalchemy import UniqueConstraint, inspect

from db import engine
from db_models import Favorite, Puzzle, User

insp = inspect(engine)

MODELS = [Puzzle, Favorite, User]
OK = "  [一致]"
BAD = "  [不一致]"


def compare_columns(model) -> bool:
    table = model.__tablename__
    print(f"\n{'=' * 68}\n表 {table}\n{'=' * 68}")

    db = {c["name"]: c for c in insp.get_columns(table)}
    py = {c.name: c for c in model.__table__.columns}

    all_ok = True
    names = sorted(set(db) | set(py))
    print(f"  {'列名':<16}{'模型':<22}{'数据库':<22}结论")
    for name in names:
        if name not in db:
            print(f"  {name:<16}{'有':<22}{'缺失':<22}只在模型里")
            all_ok = False
            continue
        if name not in py:
            print(f"  {name:<16}{'缺失':<22}{'有':<22}只在数据库里")
            all_ok = False
            continue

        d, p = db[name], py[name]
        d_desc = f"{d['type']}{' 非空' if not d['nullable'] else ' 可空'}"
        p_desc = f"{p.type}{' 非空' if not p.nullable else ' 可空'}"
        same = (
            not d["nullable"] != p.nullable
            and str(d["type"]).upper() == str(p.type).upper()
        )
        print(f"  {name:<16}{p_desc:<22}{d_desc:<22}{OK if same else BAD}")
        if not same:
            all_ok = False

    # 主键
    db_pk = sorted(insp.get_pk_constraint(table)["constrained_columns"])
    py_pk = sorted(c.name for c in model.__table__.columns if c.primary_key)
    print(f"\n  主键：模型 {py_pk} / 数据库 {db_pk} {OK if db_pk == py_pk else BAD}")
    if db_pk != py_pk:
        all_ok = False

    # 唯一约束
    py_unique = []
    for c in model.__table__.constraints:
        if isinstance(c, UniqueConstraint):
            py_unique.append(sorted(col.name for col in c.columns))
    py_unique += [[col.name] for col in model.__table__.columns if col.unique]

    db_unique = [sorted(u["column_names"]) for u in insp.get_unique_constraints(table)]
    db_unique += [sorted(i["column_names"]) for i in insp.get_indexes(table) if i["unique"]]

    py_unique = sorted({tuple(u) for u in py_unique})
    db_unique = sorted({tuple(u) for u in db_unique})
    print(f"  唯一：模型 {[list(u) for u in py_unique]}")
    print(f"        库中 {[list(u) for u in db_unique]}"
          f" {OK if py_unique == db_unique else BAD}")
    if py_unique != db_unique:
        all_ok = False

    return all_ok


results = {m.__tablename__: compare_columns(m) for m in MODELS}

print(f"\n{'=' * 68}")
for t, ok in results.items():
    print(f"  {t:<14}{'一致' if ok else '不一致'}")
print("=" * 68)
print("全部一致" if all(results.values()) else "存在差异，模型或数据库有一边要改")
