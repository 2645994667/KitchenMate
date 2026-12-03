"""厨房管家 KitchenMate 的启动入口。

    python app.py

浏览器打开 http://127.0.0.1:7860 。

部署到魔搭创空间时不用执行 main()，平台会自己接管下面这个模块级的 demo 对象。
"""

import os

from dotenv import load_dotenv

# 一定要在 import utils 之前读，模块加载时就要拿到 key
load_dotenv()


def env_report():
    """启动时把两个密钥的状态打到日志里。

    只报长度、非法字符个数和末三位，不打印内容——密钥不该出现在日志里。
    线上排查过一次密钥被粘贴成"1a43e325…"（带省略号）的事故，
    有这行输出就能一眼看出来，不用对着报错猜。
    """
    for name in ("MODELSCOPE_API_KEY", "ZHIPU_API_KEY"):
        v = os.environ.get(name, "")
        if not v:
            print(f"[配置检查] {name}: 没读到", flush=True)
            continue
        bad = sum(1 for c in v if ord(c) > 127)
        tail = v[-3:] if bad == 0 else "含非法字符"
        print(f"[配置检查] {name}: 长度 {len(v)}，非 ASCII {bad} 个，末三位 {tail}", flush=True)


env_report()

from utils.ui import build_demo

# 放在模块级，不要塞进 main()。创空间启动时会去找名为 demo 的对象，
# 找不到就直接显示空白页，这一点踩过坑。
demo = build_demo()


def main():
    # 0.0.0.0 是为了让创空间外面能访问；本地浏览器照样用 127.0.0.1 打开
    # share=False，创空间自带公网入口，不用再开一次临时隧道
    demo.launch(
        server_name="0.0.0.0",
        server_port=int(os.getenv("PORT", "7860")),
        share=False,
    )


if __name__ == "__main__":
    main()
