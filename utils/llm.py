# 大模型调用统一走这里。魔搭的 OpenAI 兼容接口，免费额度会限流，
# 所以 chat() 里加了指数退避，遇到 429 就等一会再试。

import os
import re
import time

from openai import OpenAI

BASE = "https://api-inference.modelscope.cn/v1"
MODEL = "Qwen/Qwen3.8-27B"
VL_MODEL = "OpenGVLab/InternVL3_5-241B-A28B"

KEY = os.environ.get("MODELSCOPE_API_KEY", "")
if not KEY:
    raise RuntimeError(
        "没读到 MODELSCOPE_API_KEY。在项目根目录建一个 .env，写上 "
        "MODELSCOPE_API_KEY=ms-xxxx，或者直接在终端 export 一下。"
    )

client = OpenAI(api_key=KEY, base_url=BASE, max_retries=0, timeout=120)


def clean(text):
    """模型偶尔会把答案裹在 ``` 里，或者前面废话一堆，这里砍掉。"""
    t = (text or "").strip()
    t = re.sub(r"^```[a-zA-Z]*\s*", "", t)
    t = re.sub(r"\s*```$", "", t)
    i = t.rfind("结论")
    return t[i:].strip() if i > 0 else t


def chat(messages, model=None, max_tokens=800, temperature=0.2, tries=4):
    model = model or MODEL
    for i in range(tries):
        try:
            return client.chat.completions.create(
                model=model, messages=messages,
                max_tokens=max_tokens, temperature=temperature)
        except Exception as e:
            # 429 是免费额度被打满了，等 3s、6s、12s 再试
            if ("429" in str(e) or "RateLimit" in type(e).__name__) and i < tries - 1:
                time.sleep(3 * (2 ** i))
                continue
            raise
