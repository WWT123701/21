# -*- coding: utf-8 -*-
"""
encoder_selftest.py —— 编码模块自动校验脚本
任务分工：B 编码算法（自测部分）

用法：
    cd code
    python encoder_selftest.py

作用：
  1. 穷举 1~11 位全部二进制数据，逐条校验编码结果是否合法；
  2. 校验非法输入能被正确拒绝；
  3. 校验带空格的输入能被宽容处理；
  4. 校验经典样例 1011 → 01100110。

退出码：0 全部通过 / 1 存在失败用例。
"""

import sys
from itertools import product

from encoder import encode, is_power_of_two, MAX_DATA_BITS


passed = 0
failed = 0
fail_detail: list[str] = []


def check(cond: bool, name: str, detail: str = "") -> None:
    """记录一条校验结果。cond 为真记通过，否则记失败。"""
    global passed, failed
    if cond:
        passed += 1
    else:
        failed += 1
        fail_detail.append(f"  [失败] {name}{('  ' + detail) if detail else ''}")


# ---------- 用例一：穷举 1~MAX_DATA_BITS 位全部数据 ----------

def test_all_bit_strings() -> None:
    for k in range(1, MAX_DATA_BITS + 1):
        for tup in product("01", repeat=k):
            bits = "".join(tup)
            result = encode(bits)
            tag = f"数据={bits}"

            # 1) 长度关系：n = k + r，完整码字长度 = n + 1
            check(result.n == result.k + result.r, f"{tag} 码长关系 n=k+r",
                  f"k={result.k} r={result.r} n={result.n}")
            check(len(result.full_codeword()) == result.n + 1,
                  f"{tag} 完整码字长度", f"实际 {len(result.full_codeword())}")

            # 2) 每个校验组（含校验位自身）1 的个数必须为偶数
            for p in result.parity_positions:
                ones = sum(result.code[j] == "1" for j in result.groups[p])
                check(ones % 2 == 0, f"{tag} P{p} 组偶校验", f"1 的个数={ones}")

            # 3) 全体码字（含 P0）1 的个数必须为偶数
            total = sum(bit == "1" for bit in result.full_codeword())
            check(total % 2 == 0, f"{tag} 总校验 P0", f"1 的个数={total}")

            # 4) 数据位位置正确：非 2 的幂次
            check(all(not is_power_of_two(p) for p in result.data_positions),
                  f"{tag} 数据位位置合规")

            # 5) 编码后可原样还原原始数据
            recovered = "".join(result.code[p] for p in result.data_positions)
            check(recovered == bits, f"{tag} 数据可还原", f"还原得到 {recovered}")


# ---------- 用例二：非法输入必须被拒绝 ----------

def test_invalid_input() -> None:
    cases = {
        "空字符串": "",
        "纯空格": "   ",
        "含字符 2": "1012",
        "含字母": "10a1",
        "超长": "1" * (MAX_DATA_BITS + 1),
    }
    for name, value in cases.items():
        try:
            encode(value)
        except ValueError:
            check(True, f"非法输入被拒绝：{name}")
        else:
            check(False, f"非法输入被拒绝：{name}", "未抛出 ValueError")


# ---------- 用例三：带空格输入应能正常处理 ----------

def test_space_tolerance() -> None:
    plain = encode("1011").full_codeword()
    try:
        spaced = encode("1 0 1 1").full_codeword()
        check(spaced == plain, "带空格输入 1 0 1 1",
              f"{''.join(spaced)} vs {''.join(plain)}")
    except ValueError as e:
        check(False, "带空格输入 1 0 1 1", f"抛出 ValueError：{e}")

    try:
        tabbed = encode("10\t11").full_codeword()
        check(tabbed == plain, "带制表符输入")
    except ValueError as e:
        check(False, "带制表符输入", f"抛出 ValueError：{e}")


# ---------- 用例四：经典样例 ----------

def test_known_sample() -> None:
    result = encode("1011")
    codeword = "".join(result.full_codeword())
    check(codeword == "01100110", "样例 1011 → 01100110", f"实际 {codeword}")
    check(result.r == 3 and result.n == 7, "样例 1011 的 r/n",
          f"r={result.r} n={result.n}")
    check(result.parity_values == {1: "0", 2: "1", 4: "0"},
          "样例 1011 的三个校验位取值",
          f"实际 {result.parity_values}")


# ---------- 汇总输出 ----------

def main() -> int:
    print("=" * 56)
    print("海明码编码模块 自测开始")
    print("=" * 56)

    test_known_sample()
    test_invalid_input()
    test_space_tolerance()
    test_all_bit_strings()

    total = passed + failed
    print()
    print("=" * 56)
    print(f"校验项总数：{total}")
    print(f"通过：{passed}")
    print(f"失败：{failed}")
    if failed:
        print("--- 失败明细 ---")
        for line in fail_detail[:20]:
            print(line)
        if len(fail_detail) > 20:
            print(f"  …… 其余 {len(fail_detail) - 20} 条略")
        print("=" * 56)
        print("结果：存在失败用例")
        return 1

    print("结果：全部通过")
    print("=" * 56)
    return 0


if __name__ == "__main__":
    sys.exit(main())
