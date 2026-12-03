# 界面。两个 Tab：一个拍照识别，一个纯对话。
# 识别失败不报错弹窗，直接把提示写回输出框，顺手告诉用户去下面手填。

import gradio as gr

from .agent import chef
from .vision import recognize_ingredients


def photo_flow(img_path, cuisine):
    if not img_path:
        return "请先上传或拍一张照片", ""
    try:
        have = recognize_ingredients(img_path)["ingredients"]
    except Exception as e:
        return (f"⚠️ 识别失败（{type(e).__name__}）：{str(e)[:120]}\n"
                f"→ 请在下方手填食材，再去「对话」页提问"), ""
    if not have:
        return "⚠️ 没认出明确食材，请手动填写", ""

    cu = f"，只看{cuisine}" if cuisine and cuisine != "不限" else ""
    ask = (f"我冰箱里有：{'、'.join(have)}。2 个人吃{cu}，"
           f"给我 2 道推荐、缺的食材和大概花费。")
    ans = chef.invoke({"messages": [{"role": "user", "content": ask}]})["messages"][-1].content
    return ans, "、".join(have)


def chat_fn(message, history):
    return chef.invoke({"messages": [{"role": "user", "content": message}]})["messages"][-1].content


def build_demo():
    with gr.Blocks(title="厨房管家 KitchenMate") as demo:
        gr.Markdown("# 🍳 厨房管家 KitchenMate\n"
                    "拍照 → 识别食材 → 中西日三菜系推荐 + 采购清单 + 花费")

        with gr.Tab("📷 拍照识别"):
            with gr.Row():
                img = gr.Image(type="filepath", label="冰箱 / 食材照片", height=340)
                with gr.Column():
                    cu_radio = gr.Radio(["不限", "中式", "西式", "日料"],
                                        value="不限", label="菜系偏好")
                    out_md = gr.Markdown()
                    ing_box = gr.Textbox(label="识别出的食材（可手动修改）")
            gr.Button("生成方案", variant="primary").click(
                photo_flow, inputs=[img, cu_radio], outputs=[out_md, ing_box])

        with gr.Tab("💬 对话"):
            gr.ChatInterface(
                chat_fn,
                examples=["冰箱里有鸡蛋和番茄，3 个人吃，做什么？",
                          "想吃日料，有鸡肉和洋葱，预算 30 元",
                          "4 人聚餐，做宫保鸡丁和奶油蘑菇汤，列采购清单"])

    return demo
