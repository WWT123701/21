# -*- coding: utf-8 -*-
"""
decoder.py —— 海明码译码纠错模块

任务分工：C 译码纠错
对接说明：docs/encoder_decoder_interface.md

已实现内容：布局推导、校正子计算、总校验、四分支判定、单错纠正、
P0 错误修正、原始数据还原，并对非法码字长度做校验。

译码判定约定（偶校验 + SECDED 总校验位）：
  pos == 0 且 S0 == 0  → 无错误
  pos != 0 且 S0 != 0  → 1 位错误，位置 = pos，可纠正
  pos != 0 且 S0 == 0  → 2 位错误，只能检测、不可纠正
  pos == 0 且 S0 == 1  → 错误发生在 P0 上，数据本身无误

已知局限：只能纠正 1 位错误、检出 2 位错误；3 位及以上会误判。
"""

from encoder import calc_r, covered_positions, is_power_of_two


def decode(codeword: list[str]) -> dict:
    """
    输入完整码字（含 P0），返回译码结果。

    返回字段：
      status: "ok" | "single" | "double" | "p0_error"
      pos:    出错位置（无错为 0）
      data:   纠错后还原出的数据串（2 位错误时为空，数据不可信）
      code:   纠错后的海明码（下标 1..n，code[0] 留空）
      note:   中文说明，便于界面与报告直接使用

    异常：
      ValueError：码字为空、含非 0/1 字符、长度不是合法的海明码长度。
    """
    # ---------- 0. 输入校验 ----------
    if not codeword:
        raise ValueError("码字为空。")
    if any(ch not in "01" for ch in codeword):
        raise ValueError("码字只能包含 0 和 1。")

    # ---------- 1. 由码字长度推导布局 ----------
    m = len(codeword)                       # 完整码字长度（含 P0）
    n = m - 1                              # 去掉 P0 后的海明码长度
    r = sum(1 for p in range(1, n + 1) if is_power_of_two(p))
    k = n - r                              # 数据位数

    if k < 1 or calc_r(k) != r:
        raise ValueError(
            f"码字长度 {m} 不合法，不是标准海明码（含 1 位总校验位）的长度。"
        )

    # 按 1 编号放回本地数组，code[0] 留空
    code: list[str] = [""] * (n + 1)
    for j in range(1, n + 1):
        code[j] = codeword[j - 1]
    overall = codeword[m - 1]              # 总校验位 P0

    parity_positions = [p for p in range(1, n + 1) if is_power_of_two(p)]
    data_positions = [p for p in range(1, n + 1) if not is_power_of_two(p)]
    groups = {p: covered_positions(p, n) for p in parity_positions}

    # ---------- 2. 计算校正子 S_p ----------
    pos = 0                                # 出错位置号（由各组 S 拼装）
    syndrome: dict[int, int] = {}

    for p in parity_positions:
        ones = sum(code[j] == "1" for j in groups[p])
        s = ones % 2                       # 偶校验：1 的个数为奇数则 S=1
        syndrome[p] = s
        if s:
            pos += p

    # ---------- 3. 计算总校验 S0 ----------
    ones_all = sum(code[j] == "1" for j in range(1, n + 1))
    ones_all += (overall == "1")
    s0 = ones_all % 2

    # ---------- 4. 四分支判定与纠错 ----------
    if pos == 0 and s0 == 0:
        status = "ok"                      # 无错误
        note = "无错误，数据正确。"
    elif pos != 0 and s0 != 0:
        status = "single"                  # 1 位错误，可纠正
        code[pos] = "1" if code[pos] == "0" else "0"     # 翻转该位完成纠错
        note = f"第 {pos} 位发生 1 位错误，已翻转纠正。"
    elif pos != 0 and s0 == 0:
        status = "double"                  # 2 位错误，只能检测
        note = (f"检测到 2 位错误（校正子指向第 {pos} 位，但并非真实出错位置），"
                f"无法纠正，需要重传。")
    else:
        status = "p0_error"                # 错误在 P0 上
        overall = "1" if overall == "0" else "0"        # 翻转总校验位 P0
        note = "错误发生在总校验位 P0 上，已修正 P0，数据本身无误。"

    # ---------- 5. 还原原始数据 ----------
    if status == "double":
        data = ""                          # 双错时数据不可信，不输出
    else:
        data = "".join(code[p] for p in data_positions)

    return {
        "status": status,
        "pos": pos,
        "data": data,
        "code": code,
        "syndrome": syndrome,
        "s0": s0,
        "overall": overall,
        "note": note,
    }


# ---------------- 自测演示 ----------------

def _flip(bit_list: list[str], index: int) -> list[str]:
    """复制并翻转指定下标（0 起）的一位，模拟传输错误。"""
    new_list = bit_list.copy()
    new_list[index] = "1" if new_list[index] == "0" else "0"
    return new_list


def _show(title: str, result: dict) -> None:
    print(f"【{title}】")
    print(f"  判定：{result['status']}    出错位置：{result['pos']}    "
          f"校正子：{result['syndrome']}    S0：{result['s0']}")
    print(f"  说明：{result['note']}")
    print(f"  还原数据：{result['data'] if result['data'] else '（不可用）'}")
    print()


if __name__ == "__main__":
    from encoder import encode

    original = encode("1011").full_codeword()
    print("=" * 60)
    print(f"原始数据 1011，编码后完整码字：{''.join(original)}")
    print("=" * 60)
    print()

    _show("用例 1：无错传输", decode(original))

    # 翻转第 5 位（下标 4），预期单错、pos=5、能还原出 1011
    _show("用例 2：1 位错误（第 5 位）", decode(_flip(original, 4)))

    # 翻转第 3、5 位（下标 2、4），预期双错、不可纠正
    _show("用例 3：2 位错误（第 3、5 位）",
          decode(_flip(_flip(original, 2), 4)))

    # 翻转总校验位 P0（下标 7），预期 p0_error、数据仍为 1011
    _show("用例 4：错误在总校验位 P0", decode(_flip(original, 7)))
