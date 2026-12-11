# -*- coding: utf-8 -*-
"""
decoder.py —— 海明码译码、错误定位与纠错判定（C 组：译码纠错）

职责（收方视角，与 encoder.py 严格对称）：
  1. 由收到的码字反推布局：海明码长 n、校验位个数 r、数据位 k 与各校验分组；
  2. 逐组计算校正子 S_p，把所有奇偶性异常的分组编号相加，拼出错误位置 pos；
  3. 计算 SECDED 总校验 S0，区分"1 位错""2 位错""只有 P0 错"三种情况；
  4. 单错就地翻转纠正并还原原始数据；双错拒绝纠错，要求重传。

编号与校验约定（与 docs/encoder_decoder_interface.md 保持一致）：
  * 位置编号从 1 开始，第 1、2、4、8 … 位是校验位，其余是数据位；
  * 采用偶校验，每个校验组（含总校验）中 1 的个数应为偶数；
  * 完整码字 = 海明码（第 1..n 位）+ 总校验位 P0（第 n+1 位），
    P0 只参与总校验 S0，不参与任何 S_p 分组。

判定表（pos = 校正子拼出的位置号，S0 = 总校验位的奇偶性）：
    pos == 0 且 S0 == 0  →  ok        无错误
    pos != 0 且 S0 != 0  →  single    1 位错误，翻转第 pos 位即纠正
    pos != 0 且 S0 == 0  →  double    2 位（偶数位）错误，只能检测、不能纠正
    pos == 0 且 S0 == 1  →  p0_error  只错在 P0 上，数据本身无误

已知局限：能纠正 1 位、检测 2 位错误；3 位及以上会误判（课件里说明这个边界即可）。

对接注意：decode() 默认收到的是"含 P0 的完整码字"（8 位 / 16 位）；
若手里只有一段 7 位裸海明码（没算 P0），要显式传 has_overall=False，
否则末尾那一位会被当成 P0 来解读，结论自然不对。
"""

from __future__ import annotations

try:  # 正式运行：与 encoder.py 同目录，直接复用 B 组的分组规则，避免两套实现跑偏
    from encoder import calc_r, covered_positions, is_power_of_two
except ImportError:  # 兜底：encoder.py 还没合到本分支时，译码模块也能独立运行自测
    def is_power_of_two(position: int) -> bool:
        """判断位置号是否为 2 的幂次，即该位是否为校验位。"""
        return position > 0 and (position & (position - 1)) == 0

    def calc_r(k: int) -> int:
        """由数据位数 k 求校验位个数 r，满足 2^r >= r + k + 1。"""
        r = 1
        while (1 << r) < r + k + 1:
            r += 1
        return r

    def covered_positions(p: int, n: int) -> list[int]:
        """校验位 p 负责的位置：位置号与 p 按位与不为 0 的所有位。"""
        return [j for j in range(1, n + 1) if j & p]


STATUSES = ("ok", "single", "double", "p0_error")


# ---------------- 输入整理与布局推导 ----------------

def _normalize(codeword) -> list[str]:
    """把 list / 字符串形式的码字统一成 ['0', '1', ...]，并检查字符合法性。"""
    if isinstance(codeword, str):
        items = list("".join(codeword.split()))          # 允许 "0 1 1 0" 这种带空格的写法
    elif isinstance(codeword, (list, tuple)):
        items = [str(bit).strip() for bit in codeword]   # 兼容界面里传 int 的情况
    else:
        raise TypeError("码字必须是 list 或 str。")

    if not items:
        raise ValueError("码字为空。")
    for bit in items:
        if bit not in ("0", "1"):
            raise ValueError(f"码字只能包含 0 和 1，发现非法字符 {bit!r}。")
    return items


def _layout(total: int, has_overall: bool) -> tuple[int, int, int]:
    """由码字总长推导 (n, r, k)，长度不合法时抛 ValueError。"""
    n = total - 1 if has_overall else total        # 去掉 P0 后的海明码长度
    r = sum(1 for p in range(1, n + 1) if is_power_of_two(p))
    k = n - r                                      # 数据位数

    if n < 3 or k < 1 or calc_r(k) != r:
        hint = "（完整码字应包含末尾的总校验位 P0）" if has_overall else "（has_overall=False 时不应再带 P0）"
        raise ValueError(f"码字长度 {total} 不是合法的海明码长度{hint}。")
    return n, r, k


def _role(position: int, data_positions: list[int]) -> str:
    """
    把位置号翻译成界面上的标注。

    命名与 app.py、encoder.py 统一采用“位置号命名”：
    校验位按所在位置号标为 p1、p2、p4、p8…；数据位按顺序标为 d1、d2、d3…。
    """
    if is_power_of_two(position):
        return f"p{position}"                    # 位置 1→p1，2→p2，4→p4，8→p8
    return f"d{data_positions.index(position) + 1}"


# ---------------- 核心译码函数 ----------------

def decode(codeword, has_overall: bool = True) -> dict:
    """
    译码并判定收方结论。

    参数:
        codeword:    收到的完整码字，list[str]、list[int] 或字符串均可，
                     例如 ['0','1','1','0','0','1','1','0'] 或 "01100110"。
        has_overall: 码字末尾是否带 SECDED 总校验位 P0。项目约定为 True；
                     若要单独译一段不带 P0 的裸海明码，传 False。

    返回字典（main.py / app.py / player.py 共用）：
        status      'ok' | 'single' | 'double' | 'p0_error'
        pos         出错位置（1 起始）；无错为 0；P0 出错为 n+1
        data        纠正后还原出的数据串；双错时为空串（数据不可信）
        code        纠正后的海明码，下标 1..n，code[0] 留空
        syndrome    各校验组的校正子 {校验位位置: 0/1}
        s0          总校验结果 0/1；不带 P0 时为 None
        overall     纠正后的 P0；不带 P0 时为 None
        note        中文说明，界面日志与实验报告可直接引用
        n / r / k   海明码长、校验位数、数据位数
        parity_positions / data_positions / groups   布局信息，供界面高亮复用
        codeword    纠正后的完整码字字符串
        error_role  出错位的标注（如 "p4"、"d2"），无错为 None

    异常:
        ValueError  码字为空、含非 0/1 字符、长度不是合法海明码长度。
        TypeError   传入类型不是 list / tuple / str。
    """
    bits = _normalize(codeword)
    n, r, k = _layout(len(bits), has_overall)

    # 按 1 编号放回本地数组，code[0] 留空，与 encoder.py 的写法对齐
    code: list[str] = [""] + bits[:n]
    overall = bits[n] if has_overall else None

    parity_positions = [1 << i for i in range(r)]
    data_positions = [p for p in range(1, n + 1) if not is_power_of_two(p)]
    groups = {p: covered_positions(p, n) for p in parity_positions}

    # ---------- 1. 逐组计算校正子，拼出错误位置 ----------
    syndrome: dict[int, int] = {}
    pos = 0
    for p in parity_positions:
        ones = sum(code[j] == "1" for j in groups[p])
        syndrome[p] = ones % 2
        if ones % 2:
            pos += p                        # 哪几组校验失败，就把它们的编号加起来

    # ---------- 2. 总校验 S0：全体 n 位 + P0 中 1 的个数的奇偶 ----------
    if has_overall:
        s0 = sum(bit == "1" for bit in bits) % 2
    else:
        s0 = None

    # ---------- 3. 四分支判定 ----------
    if has_overall:
        if pos == 0 and s0 == 0:
            status = "ok"
            note = "无错误：各校验组与总校验均为偶，数据正确。"
        elif 0 < pos <= n and s0 == 1:
            status = "single"
            note = (f"第 {pos} 位（{_role(pos, data_positions)}）发生 1 位错误："
                    f"校正子指向 {pos}，总校验发现奇数个 1，已翻转纠正。")
        elif pos == 0 and s0 == 1:
            status = "p0_error"
            note = f"错误只发生在总校验位 P0（第 {n + 1} 位）上，数据位无误，已修正 P0。"
        else:
            status = "double"
            note = (f"检测到 2 位（偶数位）错误：校正子指向第 {pos} 位，但总校验通过，"
                    f"该位置不可信，无法纠正，需要重传。")
    else:
        # 不带 P0 时只能靠校正子判断，双错的检出能力自然消失
        if pos == 0:
            status = "ok"
            note = "无错误：各校验组均为偶。"
        elif pos <= n:
            status = "single"
            note = (f"第 {pos} 位（{_role(pos, data_positions)}）发生 1 位错误，已翻转纠正。"
                    f"（本码字未带 P0，无法排除 2 位错误）")
        else:
            status = "double"
            note = f"校正子指向码字范围外的第 {pos} 位，说明发生了多位错误，需要重传。"

    # ---------- 4. 纠错 ----------
    if status == "single":
        code[pos] = "1" if code[pos] == "0" else "0"
        error_pos = pos
        error_role = _role(pos, data_positions)
    elif status == "p0_error":
        overall = "0" if overall == "1" else "1"      # P0 自己翻回来即可
        error_pos = n + 1
        error_role = "P0"
    else:
        error_pos = 0                                  # 无错或双错：不指向任何一位
        error_role = None

    # ---------- 5. 还原原始数据 ----------
    if status == "double":
        data = ""                            # 双错时位置不可信，数据不输出
    else:
        data = "".join(code[p] for p in data_positions)

    return {
        "status": status,
        "pos": error_pos,
        "data": data,
        "code": code,
        "syndrome": syndrome,
        "s0": s0,
        "overall": overall,
        "note": note,
        "n": n,
        "r": r,
        "k": k,
        "has_overall": has_overall,
        "parity_positions": parity_positions,
        "data_positions": data_positions,
        "groups": groups,
        "codeword": "" if status == "double" else "".join(code[1:]) + (overall or ""),
        "error_role": error_role,
    }


# ---------------- 演示 / 自测 ----------------

def _flip(codeword: list[str], position: int, *more: int) -> list[str]:
    """复制码字并翻转若干位置（1 起始），模拟信道传输出错。"""
    new_list = list(codeword)
    for p in (position, *more):
        new_list[p - 1] = "1" if new_list[p - 1] == "0" else "0"
    return new_list


def _show(title: str, result: dict) -> None:
    """按统一格式打印一次译码结论。"""
    syndrome_text = "，".join(
        f"S{p}={result['syndrome'][p]}" for p in result["parity_positions"]
    )
    print(f"【{title}】")
    print(f"  校正子：{syndrome_text}   S0：{result['s0']}")
    print(f"  判定：{result['status']}   出错位置：{result['pos'] or '无'}"
          + (f"（{result['error_role']}）" if result["error_role"] else ""))
    print(f"  说明：{result['note']}")
    print(f"  还原数据：{result['data'] if result['data'] else '（不可用，需重传）'}")
    print(f"  纠正后码字：{result['codeword'] if result['codeword'] else '（双错不可信，未输出）'}")
    print()


if __name__ == "__main__":
    # 优先用 encoder.py 现场生成码字；没有 encoder.py 时退回文档里核对过的样例
    try:
        from encoder import encode

        codeword = encode("1011").full_codeword()          # ['0','1','1','0','0','1','1','0']
    except ImportError:
        codeword = list("01100110")
        print("（未找到 encoder.py，改用文档样例 1011 → 01100110）\n")

    print("=" * 62)
    print(f"原始码字：{''.join(codeword)}    数据位：D1..D4 = 1 0 1 1")
    print("=" * 62 + "\n")

    _show("D-01 无错传输", decode(codeword))
    _show("D-02 翻转第 5 位（1 位错误）", decode(_flip(codeword, 5)))
    _show("D-03 翻转第 1、5 位（2 位错误）", decode(_flip(codeword, 1, 5)))
    _show("D-04 只翻转 P0（第 8 位）", decode(_flip(codeword, 8)))
    _show("R-03 校验位自身出错（第 2 位）", decode(_flip(codeword, 2)))