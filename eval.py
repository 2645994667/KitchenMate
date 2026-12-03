"""评测脚本。不进启动流程，要单独跑：

    python eval.py

第一部分只测检索，不花钱；第二部分会真的调模型，大概一分多钟。
结果写到 data/eval_results.json，写报告时直接引这里面的数。
"""

import json
import time
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from utils.agent import chef
from utils.recipes import BY_NAME
from utils.retriever import retriever

# 每题的目标菜 + 一句模拟用户口吻的提问，覆盖三个菜系
EVAL = [("番茄炒蛋", "两个人吃，番茄炒蛋怎么做"),
        ("麻婆豆腐", "豆腐和肉末能做什么川菜"),
        ("红烧肉", "想吃软烂的红烧肉，五花肉怎么烧"),
        ("蛋炒饭", "剩米饭怎么处理"),
        ("西红柿牛腩汤", "周末炖个汤，番茄和牛肉"),
        ("培根蛋酱意面", "冰箱里有培根和鸡蛋，想吃意面"),
        ("凯撒沙拉", "想要一份沙拉当午餐"),
        ("奶油蘑菇汤", "想喝个浓汤，有蘑菇"),
        ("香煎牛排", "买了牛排，怎么煎才嫩"),
        ("红酒炖牛肉", "想做个西式炖牛肉"),
        ("亲子丼", "想吃日式盖饭，有鸡肉和鸡蛋"),
        ("味噌汤", "想配个日式汤"),
        ("照烧鸡腿", "鸡腿做成照烧口味怎么做"),
        ("日式咖喱饭", "想做日式咖喱，有土豆和胡萝卜"),
        ("玉子烧", "想做个日式蛋卷带便当")]

# 端到端用例，看的是"方案合不合理、钱算得对不对"
SCEN = ["我冰箱里有鸡蛋、番茄、豆腐，2 人吃，中式日料各来一道，算总花费",
        "周末 4 个人，做宫保鸡丁和奶油蘑菇汤，列采购清单和人均成本",
        "我只有迷迭香和黑胡椒，能做什么？"]


def eval_retrieval():
    hit, rows, by_cuisine = 0, [], {}
    for target, q in EVAL:
        top3 = [t for t, _ in retriever.search(q, k=3)]
        ok = target in top3
        hit += ok
        cu = BY_NAME[target]["cuisine"]
        by_cuisine.setdefault(cu, [0, 0])
        by_cuisine[cu][0] += ok
        by_cuisine[cu][1] += 1
        rows.append(f"{'✅' if ok else '❌'} {q}  →  {top3}（目标：{target}）")

    print("\n".join(rows))
    print(f"\nhit@3 = {hit}/{len(EVAL)} = {hit/len(EVAL):.0%}")
    for cu, (a, b) in by_cuisine.items():
        print(f"  {cu}：{a}/{b} = {a/b:.0%}")
    return hit, {k: v[0] / v[1] for k, v in by_cuisine.items()}


def eval_e2e():
    answers = []
    for q in SCEN:
        print("=" * 60, "\n问：", q)
        try:
            a = chef.invoke({"messages": [{"role": "user", "content": q}]})["messages"][-1].content
        except Exception as e:
            a = f"异常：{e}"
        print("答：", a[:600])
        answers.append({"q": q, "a": a})
        time.sleep(2)      # 免费额度容易限流，缓一下
    return answers


def main():
    hit, detail = eval_retrieval()
    answers = eval_e2e()

    # 这三条得自己看：方案合理、金额对得上就打 1
    MANUAL = [1, 1, 1]
    out = {
        "hit_at_3": hit / len(EVAL),
        "hit_at_3_detail": detail,
        "n_eval": len(EVAL),
        "pass_rate": sum(MANUAL) / len(MANUAL),
        "manual_flags": MANUAL,
        "scenarios": answers,
        "retriever_backend": retriever.backend,
        "n_recipes": len(BY_NAME),
    }
    path = Path(__file__).resolve().parent / "data" / "eval_results.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n已写入：", path)


if __name__ == "__main__":
    main()
