# 菜谱库的加载和清洗。
#
# 原始数据里同一个食材在不同菜里估价差得挺多（番茄有的写 1.2 有的写 2.0），
# 这样加起来的总价就会飘。所以统一按"同名同单位取库里中位数"重新定一次价，
# 保证 30 道菜用的是同一套价目表。

import json
from collections import defaultdict
from pathlib import Path

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "recipes_v2.json"


def load_recipes(path=DATA_FILE):
    recipes = json.loads(Path(path).read_text(encoding="utf-8"))

    pool = defaultdict(list)
    for r in recipes:
        for name, (q, unit, price) in r["ing"].items():
            pool[(name, unit)].append(price)
    med = {k: round(sorted(v)[len(v) // 2], 4) for k, v in pool.items()}

    for r in recipes:
        r["ing"] = {n: (q, u, med[(n, u)]) for n, (q, u, _) in r["ing"].items()}
    return recipes


RECIPES = load_recipes()
BY_NAME = {r["name"]: r for r in RECIPES}
ALL_ING = sorted({i for r in RECIPES for i in r["ing"]}, key=len, reverse=True)


def doc_text(r):
    """把一道菜摊平成一段文字，喂给检索。"""
    ing = "、".join(r["ing"].keys())
    return (f"菜名：{r['name']}\n菜系：{r['cuisine']}\n口味：{r['taste']}\n"
            f"耗时：{r['minutes']} 分钟\n热量：{r['kcal']} 千卡（{r['servings']} 人份整道菜）\n"
            f"标签：{'、'.join(r['tags'])}\n食材：{ing}\n做法：{r['steps']}")


DOCS = [{"title": r["name"], "text": doc_text(r)} for r in RECIPES]
