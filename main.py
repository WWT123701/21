# -*- coding: utf-8 -*-
"""
main.py —— 海明码编解码与纠错演示器 · 程序入口

启动方式（在仓库根目录执行）：
    python main.py          # 自动模式：有图形界面用界面，没有则进入控制台演示

运行逻辑：
  1. 若 code/app.py 已实现（A 的界面模块），启动 Tkinter 图形界面；
  2. 否则进入控制台演示模式，直接调用 encoder/decoder 演示完整流程，
     保证仓库在任何阶段克隆下来都能跑。
"""

import os
import sys

# 把 code/ 目录加入导入路径，使 main.py 能导入 encoder / decoder / app
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "code"))


def run_gui() -> None:
    """启动图形界面（A 的模块）。"""
    from app import HammingApp  # noqa: 导入 code/app.py 中的界面类
    HammingApp().run()


def run_console_demo() -> None:
    """控制台演示模式：编码 → 注入错误 → 译码纠错，完整走一遍。"""
    from encoder import encode
    from decoder import decode

    print("=" * 50)
    print("  海明码编解码与纠错演示器（控制台模式）")
    print("=" * 50)

    data = input("\n请输入二进制数据（如 1011）：").strip()
    if not data or any(c not in "01" for c in data):
        print("输入无效：只能是 0 和 1 组成的字符串。")
        return

    # 1. 编码
    result = encode(data)
    codeword = result.full_codeword()
    print(f"\n[编码] 数据 {data} 的完整码字（含总校验位 P0）：")
    print("  " + " ".join(codeword))
    print(f"  海明码长度 n={result.n}，校验位位置 {result.parity_positions}，P0={result.overall}")

    # 2. 注入错误（可跳过）
    pos_input = input("\n要翻转第几位来模拟传输错误？（直接回车表示不注入错误）：").strip()
    received = codeword[:]
    if pos_input:
        try:
            pos = int(pos_input)
            received[pos - 1] = "1" if received[pos - 1] == "0" else "0"
            print(f"[信道] 已翻转第 {pos} 位。")
        except (ValueError, IndexError):
            print("位置无效，跳过错误注入。")

    # 3. 译码纠错
    res = decode(received)
    print("\n[译码] 判定结果：")
    if res["status"] == "ok":
        print("  未检测到错误。")
    elif res["status"] == "single":
        print(f"  检测到 1 位错误，位于第 {res['pos']} 位，已自动纠正。")
    elif res["status"] == "double":
        print("  检测到 2 位错误（SECDED 总校验发现），无法纠正，需要重传。")
    else:
        print("  错误发生在总校验位 P0 上，数据本身无误，已修正 P0。")
    print(f"  还原数据：{res['data']}")


if __name__ == "__main__":
    # 打包成 exe 后（PyInstaller 会设置 sys.frozen），模块已内嵌在可执行文件中，
    # 不存在 code/app.py 这条源码路径，必须直接启动图形界面，否则会误入控制台模式。
    if getattr(sys, "frozen", False):
        run_gui()
    elif os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "code", "app.py")):
        run_gui()
    else:
        run_console_demo()
