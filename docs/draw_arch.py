import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from pathlib import Path

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "Noto Sans CJK SC"]
plt.rcParams["axes.unicode_minus"] = False

fig, ax = plt.subplots(figsize=(11.5, 7.2), dpi=200)
ax.set_xlim(0, 12)
ax.set_ylim(0, 7.5)
ax.axis("off")

BLUE_F, BLUE_E, BLUE_T = "#E9F1FA", "#5A87B9", "#1B3A5B"
ORG_F, ORG_E = "#FBF0E4", "#C98A3E"
GRAY_F, GRAY_E = "#F2F3F5", "#B9BEC5"


def box(x, y, w, h, title, sub="", fc=BLUE_F, ec=BLUE_E, fs=11):
    ax.add_patch(FancyBboxPatch((x, y), w, h,
                                boxstyle="round,pad=0.02,rounding_size=0.10",
                                facecolor=fc, edgecolor=ec, linewidth=1.2))
    if sub:
        ax.text(x + w / 2, y + h * 0.66, title, ha="center", va="center",
                fontsize=fs, color=BLUE_T, weight="bold")
        ax.text(x + w / 2, y + h * 0.28, sub, ha="center", va="center",
                fontsize=8.8, color="#4A5560")
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center",
                fontsize=fs, color=BLUE_T, weight="bold")


def arrow(p1, p2, style="-|>", ls="-", label="", lx=0, ly=0):
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle=style, mutation_scale=13,
                                 linewidth=1.3, color="#7A8591",
                                 linestyle=ls, shrinkA=2, shrinkB=2))
    if label:
        ax.text((p1[0] + p2[0]) / 2 + lx, (p1[1] + p2[1]) / 2 + ly, label,
                fontsize=8.5, color="#6B7480", ha="center", va="center")


ax.text(0.35, 7.2, "厨房管家 KitchenMate 系统架构", fontsize=15,
        color="#12293F", weight="bold")
ax.plot([0.35, 11.65], [7.02, 7.02], color="#D5DAE0", linewidth=1)

box(4.65, 6.35, 2.7, 0.55, "用户", "拍一张冰箱照片 / 一句话描述", fc=GRAY_F, ec=GRAY_E)
box(4.35, 5.45, 3.3, 0.62, "Gradio 界面", "Tab1 拍照识别 ｜ Tab2 对话")
box(0.6, 4.55, 3.7, 0.62, "视觉识别", "GLM-4V-Flash，输出食材 JSON")
box(0.6, 3.55, 3.7, 0.62, "食材归一", "同义词表 + 包含匹配 → 标准名")
box(4.75, 2.35, 4.3, 0.78, "编排层 plan_and_write",
    "定菜 → 按人数缩放 → 合并采购 → 算钱", fc=ORG_F, ec=ORG_E)
box(9.35, 2.35, 2.3, 0.78, "四个工具", "检索 / 反查\n缩放 / 计算", fs=10)
box(9.35, 1.35, 2.3, 0.6, "菜谱库", "recipes_v2.json，30 道")
box(4.75, 1.15, 4.3, 0.6, "Qwen3.8-27B 写文案", "只组织语言，数字照抄事实")
box(4.75, 0.28, 4.3, 0.55, "输出", "推荐 + 采购清单 + 花费", fc="#E7F2E9", ec="#6A9E72")

arrow((6.0, 6.35), (6.0, 6.07))
arrow((4.6, 5.75), (2.7, 5.2), label="拍照", lx=-0.15, ly=0.12)
arrow((6.9, 5.6), (7.0, 3.15), label="文字提问", lx=0.55, ly=0.9)
arrow((2.45, 4.55), (2.45, 4.2))
arrow((3.6, 3.85), (5.2, 3.15))
arrow((9.05, 2.74), (9.33, 2.74))
arrow((10.5, 1.95), (10.5, 2.33))
arrow((6.9, 2.35), (6.9, 1.75), label="事实", lx=0.35)
arrow((6.9, 1.15), (6.9, 0.83))

ax.text(0.6, 0.06,
        "说明：所有数量、单价、总价由 Python 计算，模型只负责把算好的事实写成自然语言，避免它自己心算出错。",
        fontsize=8.6, color="#6B7480")

out = Path(__file__).resolve().parent.parent / "docs" / "架构图.png"
out.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(out, bbox_inches="tight", facecolor="white")
print("saved:", out)
