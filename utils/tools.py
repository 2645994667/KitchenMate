# 四个工具。菜名检索、按现有食材反查、按人数缩放并算钱、安全四则运算。
# 最后一个 calculate 是故意的：把算术交给程序，模型只负责写文案，
# 不然它会自己心算，2.64 元那种离谱结果就是这么来的。

import ast
import re

from langchain.tools import tool

from .recipes import BY_NAME, RECIPES
from .retriever import retriever


@tool
def search_recipe(dish_name: str) -> str:
    """按菜名或一句话需求检索菜谱库，返回最相关的 1-3 道菜的菜系、食材、基准份数与做法。
    用户报菜名或描述想吃什么时调用。"""
    hits = retriever.search(dish_name, k=3)
    if not hits:
        return "未检索到相关菜谱"
    out = []
    for name, s in hits:
        r = BY_NAME[name]
        ing = "、".join(f"{k} {v[0]}{v[1]}" for k, v in r["ing"].items())
        out.append(f"【{name}】（{r['cuisine']}，相似度 {s:.2f}）\n基准份数：{r['servings']} 人份\n"
                   f"食材：{ing}\n做法：{r['steps']}")
    return "\n\n".join(out)


@tool
def search_by_ingredients(ingredients: str, cuisine: str = "") -> str:
    """按手里现成的食材反查能做的菜。ingredients 用逗号分隔，如 "鸡蛋,番茄,豆腐"。
    cuisine 可选 "中式"/"西式"/"日料"，留空表示三菜系都找。"""
    have = [s.strip() for s in re.split(r"[,，、\s]+", ingredients) if s.strip()]
    if not have:
        return "没有识别到食材"

    pool = [r for r in RECIPES if (not cuisine) or r["cuisine"] == cuisine] or RECIPES
    rows = []
    for r in pool:
        need = list(r["ing"].keys())
        miss = [n for n in need if not any(h in n or n in h for h in have)]
        rows.append((len(miss), -(len(need) - len(miss)) / len(need), r["name"], miss))
    rows.sort()

    lines = []
    for n_miss, neg, name, miss in rows[:3]:
        r = BY_NAME[name]
        lines.append(f"【{name}】（{r['cuisine']}，匹配 {int(round(-neg*100))}%，缺 {n_miss} 样）："
                     + ("无，可直接开做" if not miss else "、".join(miss))
                     + f"\n基准 {r['servings']} 人份｜{r['minutes']} 分钟｜{r['taste']}")
    return "\n\n".join(lines)


@tool
def scale_recipe(dish_name: str, servings: int) -> str:
    """按用餐人数缩放某道菜的食材用量并计算花费。servings 为正整数。"""
    r = BY_NAME.get(dish_name)
    if r is None:
        hits = retriever.search(dish_name, k=1)
        r = BY_NAME.get(hits[0][0]) if hits else None
    if r is None:
        return f"菜谱库中没有「{dish_name}」，请先确认菜名"
    if int(servings) <= 0:
        return "人数必须是正整数"

    f = servings / r["servings"]
    lines = [f"{dish_name}（{r['cuisine']}，{servings} 人份；基准 {r['servings']} 人份，×{f:.2f}）"]
    total = 0.0
    for n, (q, u, p) in r["ing"].items():
        qq = round(q * f, 1)
        cost = qq * p
        total += cost
        lines.append(f"- {n} {qq}{u}  约 {cost:.2f} 元")
    lines.append(f"合计 {total:.2f} 元｜人均 {total/servings:.2f} 元｜整道菜约 {round(r['kcal']*f)} 千卡")
    return "\n".join(lines)


@tool
def calculate(expression: str) -> str:
    """计算数学表达式，支持 + - * / % ** 括号与 min/max/round/abs。用于总价、人均、比例。"""
    try:
        node = ast.parse(expression, mode="eval")
        funcs = {"min": min, "max": max, "round": round, "abs": abs}
        ok = {ast.Expression, ast.BinOp, ast.UnaryOp, ast.Add, ast.Sub, ast.Mult, ast.Div,
              ast.Mod, ast.Pow, ast.FloorDiv, ast.USub, ast.UAdd, ast.Constant,
              ast.Call, ast.Name, ast.Load}
        for n in ast.walk(node):
            if type(n) not in ok:
                return f"不支持的语法：{type(n).__name__}"
            if isinstance(n, ast.Name) and n.id not in funcs:
                return f"不支持的名称：{n.id}"
        return f"{expression} = {eval(compile(node, '<calc>', 'eval'), {'__builtins__': {}}, funcs)}"
    except Exception as e:
        return f"计算失败：{e}"


TOOLS = [search_recipe, search_by_ingredients, scale_recipe, calculate]
