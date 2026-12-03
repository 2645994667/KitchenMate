# 拍冰箱照片，认食材。
#
# 用的是智谱 GLM-4V-Flash，免费额度够用。魔搭那边的 InternVL 也能跑，
# 但接入要改的东西多，就先固定一个，出错由界面兜底成手填。
#
# 模型认出来的名字五花八门（西红柿/番茄/蕃茄），库里只有一种写法，
# 所以中间加了一张同义词表，再加上"包含关系"的模糊匹配。

import base64
import json
import os
import re
import time
from pathlib import Path

from openai import OpenAI

from .recipes import RECIPES

ZKEY = os.environ.get("ZHIPU_API_KEY", "")
if not ZKEY:
    raise RuntimeError("没读到 ZHIPU_API_KEY，先填到 .env 里。")

zclient = OpenAI(api_key=ZKEY, base_url="https://open.bigmodel.cn/api/paas/v4",
                 max_retries=0, timeout=120)
VL_MODEL = "glm-4v-flash"

# 口语叫法 → 库里的标准名
SYN = {"西红柿": "番茄", "蕃茄": "番茄", "圣女果": "番茄",
       "葱": "小葱", "青葱": "小葱", "香葱": "小葱",
       "鸡翅": "鸡翅中", "翅中": "鸡翅中", "鸡腿": "鸡腿肉",
       "豆腐": "嫩豆腐", "芝士": "帕玛森芝士", "奶酪": "帕玛森芝士",
       "意粉": "意面", "意大利面": "意面", "马铃薯": "土豆",
       "蘑菇": "口蘑", "虾仁": "虾", "大虾": "虾", "牛肉": "牛腩"}


def _zchat(messages, model=VL_MODEL, max_tokens=300, temperature=0.1, tries=4):
    for i in range(tries):
        try:
            return zclient.chat.completions.create(
                model=model, messages=messages,
                max_tokens=max_tokens, temperature=temperature)
        except Exception as e:
            if ("429" in str(e) or "RateLimit" in type(e).__name__) and i < tries - 1:
                time.sleep(3 * (2 ** i))
                continue
            raise


def canon(names):
    """把模型给的名字对齐到菜谱库里的写法。"""
    vocab = {n for r in RECIPES for n in r["ing"]}
    out = []
    for x in names:
        x = str(x).strip()
        c = SYN.get(x) or (x if x in vocab else next((n for n in vocab if x in n or n in x), x))
        if c not in out:
            out.append(c)
    return out


def key_issue():
    """密钥填错时先给一句人话，不要让用户对着一行 codec 报错猜。

    踩过的坑：线上把密钥粘成了"1a43e325…"（带省略号的打码文本），
    报错是 "'ascii' codec can't encode character '\u2026' in position 15"，
    完全看不出是密钥的问题。
    """
    if not ZKEY:
        return "没读到 ZHIPU_API_KEY"
    bad = [c for c in ZKEY if ord(c) > 127]
    if bad:
        return (f"ZHIPU_API_KEY 里有 {len(bad)} 个非 ASCII 字符（第一个是 {bad[0]!r}），"
                f"像是复制到了带省略号的打码文本；当前长度 {len(ZKEY)}，正常应该是 49")
    if len(ZKEY) != 49:
        return f"ZHIPU_API_KEY 长度不对：现在是 {len(ZKEY)} 位，正常应该是 49 位"
    return ""


def recognize_ingredients(image_path, model=VL_MODEL):
    issue = key_issue()
    if issue:
        raise ValueError(issue)

    p = Path(image_path)
    b64 = base64.b64encode(p.read_bytes()).decode()
    ext = p.suffix.lstrip(".").lower() or "jpeg"

    prompt = ('识别图中所有可食用食材。只输出 JSON，不要解释：'
              '{"ingredients":["食材1","食材2"],"note":"不确定的地方"}')

    # 智谱两种写法都收，先试带 data: 前缀的
    resp, last = None, None
    for url in (f"data:image/{ext};base64,{b64}", b64):
        try:
            resp = _zchat([{"role": "user", "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": url}}]}], model=model)
            break
        except Exception as e:
            last = e
    if resp is None:
        raise last

    text = resp.choices[0].message.content or ""
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError(f"模型没返回 JSON：{text[:100]}")

    data = json.loads(m.group(0))
    return {"ingredients": canon([str(x) for x in data.get("ingredients", [])]),
            "note": data.get("note", ""),
            "source": f"vl:{model}"}
