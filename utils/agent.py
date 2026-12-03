# 编排层。
#
# 一开始想用现成的 ReAct 框架，但试下来它会自己加减乘法，总价经常算错。
# 所以改成"程序先算、模型后写"：定菜、缩放、算钱全在 Python 里做完，
# 把结果当成事实丢给模型，只让它组织语言。这样数字一定对得上。
#
# 对外仍然保持 chef.invoke({"messages": [...]}) 这个接口，
# 以后真想换回 LangGraph 也不用改界面代码。

import re
from types import SimpleNamespace

from .llm import chat, clean
from .recipes import ALL_ING, BY_NAME, RECIPES

CUISINE_KEYS = {
    "日料": ["日料", "日式", "丼", "味噌", "咖喱", "天妇罗", "玉子", "照烧", "三文鱼"],
    "西式": ["西式", "西餐", "意面", "牛排", "沙拉", "蘑菇汤", "炖牛肉", "面包", "蛋卷"],
    "中式": ["中式", "中餐", "川菜", "家常", "下饭"],
}

SYS_PROMPT = (
    "你是厨房管家。下面给出的数字都是准确的，你只负责把它们写成客人能直接看懂的话。\n"
    "结构：结论 → 推荐菜品 → 采购清单 → 花费 → 一句建议，每部分单独一行，不要并成一大段。\n"
    "硬性要求：① 所有数量、单价、总价、人均必须照抄，不得改写或估算；"
    "② 不得增删菜品；③ 已有食材只说明'冰箱已有、无需再买'，不要建议减少用量；"
    "④ 建议部分聚焦还缺什么、怎么搭配更省；"
    "⑤ 直接说结论，不要提'事实''数据''程序''已算好'这类词，"
    "也不要解释自己推荐了几道、为什么没推荐更多。"
)


def parse(query):
    """从一句话里抠出人数和菜系，抠不到就给默认值。"""
    m = re.search(r"(\d+)\s*(?:个)?\s*(?:人|位)", query)
    servings = int(m.group(1)) if m else 2
    cuisines = [c for c, keys in CUISINE_KEYS.items() if any(k in query for k in keys)]
    return servings, cuisines


# 同一样东西的不同叫法，只认这张表。
# 之前用"名字互相包含"来判断，结果家里有番茄就被当成有番茄酱、有蒜就被当成有蒜末，
# 采购清单会少算钱。现在必须一模一样，别名只从下面几组里找。
EQUIV = [
    {"蒜", "大蒜", "蒜末"},
    {"姜", "姜片"},
    {"米饭", "隔夜米饭"},
    {"鸡腿", "鸡腿肉"},
]


def rank(have, cuisine=""):
    """按缺的食材数量排序，缺得越少越靠前；缺一样多就比匹配比例，再比耗时。"""
    pool = [r for r in RECIPES if (not cuisine) or r["cuisine"] == cuisine] or RECIPES
    rows = []
    for r in pool:
        need = list(r["ing"])
        miss = [n for n in need if not is_have(n, have)]
        rows.append((len(miss), -(len(need) - len(miss)) / len(need), r))
    rows.sort(key=lambda x: (x[0], x[1], x[2]["minutes"]))
    return [r for _, _, r in rows]


def cost_of(r, servings):
    f = servings / r["servings"]
    return f, [(n, round(q * f, 1), u, round(round(q * f, 1) * p, 2))
               for n, (q, u, p) in r["ing"].items()]


def is_have(name, have):
    """家里有没有这一样。要求名字完全相同；只有 EQUIV 里的别名才算同一样东西。"""
    for h in have:
        if h == name:
            return True
        if h != name and any(h in g and name in g for g in EQUIV):
            return True
    return False


def plan_and_write(query):
    servings, cuisines = parse(query)
    have = [i for i in ALL_ING if i in query]

    # 1) 先看用户有没有点名要哪道菜，没有就按食材反查
    dishes = [n for n in BY_NAME if n in query][:3]
    if not dishes:
        for cu in (cuisines or [""]):
            for r in rank(have, cu):
                if r["name"] not in dishes:
                    dishes.append(r["name"])
                    break
    if not dishes:
        dishes = [rank([], "")[0]["name"]]

    # 2) 算账。同一个食材可能两道菜都要买，合并数量
    per_dish, shop, total = [], {}, 0.0
    for name in dishes:
        r = BY_NAME[name]
        f, items = cost_of(r, servings)
        cost = sum(i[3] for i in items)
        total += cost
        per_dish.append(f"- {name}（{r['cuisine']}，{servings} 人份）：{cost:.2f} 元"
                        f"，约 {round(r['kcal'] * f)} 千卡，{r['minutes']} 分钟")
        for n, q, u, c in items:
            own = is_have(n, have)
            if n in shop:
                shop[n][0] = round(shop[n][0] + q, 1)
                shop[n][2] = round(shop[n][2] + c, 2)
                shop[n][3] = shop[n][3] or own
            else:
                shop[n] = [q, u, c, own]

    # 3) 拆成"要买"和"家里有"两栏，不然用户会照着清单把已经有的也买一遍
    buy = {n: v for n, v in shop.items() if not v[3]}
    own = {n: v for n, v in shop.items() if v[3]}
    buy_total = round(sum(v[2] for v in buy.values()), 2)

    shop_txt = "\n".join(f"- {n} {q}{u}  约 {c:.2f} 元"
                         for n, (q, u, c, _) in sorted(buy.items(), key=lambda kv: -kv[1][2])
                         ) or "- 无需额外采购"
    own_txt = "、".join(f"{n} {v[0]}{v[1]}" for n, v in own.items()) or "无"

    facts = (f"用户需求：{query}\n人数：{servings}\n\n推荐菜品：\n" + "\n".join(per_dish)
             + f"\n\n需采购清单（数量与金额已算好）：\n{shop_txt}"
             + f"\n\n冰箱已有、无需购买：{own_txt}"
             + f"\n\n食材总成本 {total:.2f} 元；本次需采购 {buy_total:.2f} 元；"
             + f"按采购额算人均 {buy_total / servings:.2f} 元")

    # 4) 让模型写。模型挂了或者没写出金额，就退回模板，保证界面不会空白
    text = ""
    try:
        resp = chat([{"role": "system", "content": SYS_PROMPT},
                     {"role": "user", "content": facts}],
                    max_tokens=800, temperature=0.2)
        text = clean(resp.choices[0].message.content or "")
    except Exception as e:
        print("文案生成失败，用模板兜底：", repr(e)[:100])

    if not text or "元" not in text:
        text = (f"结论：按 {servings} 人份，推荐 " + "、".join(dishes) + "。\n\n"
                f"推荐菜品：\n" + "\n".join(per_dish)
                + f"\n\n采购清单：\n{shop_txt}\n\n冰箱已有（无需购买）：{own_txt}\n\n"
                + f"食材总成本 {total:.2f} 元，需采购 {buy_total:.2f} 元，"
                + f"人均（按采购额）{buy_total / servings:.2f} 元。")
    return text


class Chef:
    """包一层，接口和 LangChain 的 agent 保持一致。"""

    def invoke(self, payload):
        q = payload["messages"][-1]["content"]
        return {"messages": [SimpleNamespace(content=plan_and_write(q))]}


chef = Chef()
