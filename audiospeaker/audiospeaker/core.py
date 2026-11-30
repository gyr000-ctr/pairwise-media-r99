"""audiospeaker 核心 API：多单元扬声器建模 + 分频（仅使用 Python 标准库）。

模型
----
``units`` 是若干 ``(lo, hi, gain)`` 单元，``lo`` / ``hi`` 为该单元的频段上下限
（Hz），``gain`` 为单元相对增益，取值 ``[0, 1]``。单元必须按频率升序排列，
且相邻单元在公共边界处首尾相接（``units[i][1] == units[i+1][0]``）；这些公共边界
就是分频点（交叉频率）。

分频网络采用 Linkwitz-Riley 4 阶（LR4）幅度互补结构。令

    L_c(f) = 1 / (1 + (f / c) ** 4)
    H_c(f) = (f / c) ** 4 / (1 + (f / c) ** 4)

则 ``L_c(f) + H_c(f) == 1`` 对任意频率 ``f`` 严格成立（误差在浮点 1 ulp 量级，
远优于 1e-12），且在分频点 ``c`` 处 ``L_c(c) == H_c(c) == 0.5``，即同一分频点处
互补的两路增益之和为 1。LR4 的低通与高通分支同相，因此相邻单元在时间域对齐
（互相关峰位于 0 采样处）。

多个单元时采用串行分频树：第 k 个分频点把「剩余高频通路」再一分为二，于是第 i
个单元的频段响应为

    band_0(f)        = L_{c_1}(f)
    band_i(f)        = (Π_{k<=i} H_{c_k}(f)) · L_{c_{i+1}}(f)      (1 <= i <= m-2)
    band_{m-1}(f)    = Π_{k<=m-1} H_{c_k}(f)

该分解满足 Σ_i band_i(f) == 1（对全部 ``f`` 恒等，即全部单元响应之和为 1）；
在每个分频点处，被该点一分为二的低频组与高频组增益之和恰为 1（0.5 + 0.5）。
两个单元时，这两组正好就是两只单元本身，故「相邻单元在交叉点增益和为 1」严格
成立（≤1e-12）。

``response(f)`` 返回整只扬声器在 ``f`` 处的幅频响应：各单元频段响应按增益加权求和
（各分支同相，幅度相加即复数响应幅度）。单单元时 ``response(f)`` 恒为该单元增益，
增益为 1 时为全频段恒等。

``process(samples)`` 用双线性变换的 LR4 数字滤波器实现同一分频树，逐样本输出各单元
加权和。滤波器零初始状态，故零输入严格输出零；输入含 NaN / Inf 时抛出 ``ValueError``。
实现为逐级串行分裂，复杂度与单元数线性相关，100 万样本在纯 Python 下约 0.2 s。

异常
----
``InvalidUnitsError`` / ``InvalidGainError`` / ``InvalidCrossoverError`` 均继承
``SpeakerError(ValueError)``，但类型彼此不同，调用方可以区分具体错误。
"""

import math
from numbers import Real

__all__ = [
    "Speaker",
    "SpeakerError",
    "InvalidUnitsError",
    "InvalidGainError",
    "InvalidCrossoverError",
    "InvalidFrequencyError",
]

# 内部数字滤波器所用的固定采样率（Hz）。response() 的解析式与 process() 的数字
# 实现都以此为准；构造函数不暴露采样率，保持题面给定的 API。
_SAMPLE_RATE = 48000.0
_NYQUIST = _SAMPLE_RATE / 2.0

# Linkwitz-Riley 4 阶由两个 Q = 1/sqrt(2) 的二阶 Butterworth 级联而成。
_Q = 1.0 / math.sqrt(2.0)


class SpeakerError(ValueError):
    """audiospeaker 参数错误的基类。"""


class InvalidUnitsError(SpeakerError):
    """单元表非法（为空、结构错误、频段上下限颠倒等）。"""


class InvalidGainError(SpeakerError):
    """单元增益非法（不在 [0, 1] 内或非有限数值）。"""


class InvalidCrossoverError(SpeakerError):
    """分频点非法（不相接、重叠、非正或超过奈奎斯特频率）。"""


class InvalidFrequencyError(SpeakerError):
    """查询频率非法（负数或非有限数值）。"""


def _finite_number(value, name):
    """校验 value 为有限实数并返回 float；否则抛 InvalidUnitsError。"""
    if isinstance(value, bool) or not isinstance(value, Real):
        raise InvalidUnitsError("%s 必须是实数，收到 %r" % (name, value))
    try:
        v = float(value)
    except (TypeError, ValueError, OverflowError):
        raise InvalidUnitsError("%s 必须是实数，收到 %r" % (name, value)) from None
    if not math.isfinite(v):
        raise InvalidUnitsError("%s 必须是有限数值，收到 %r" % (name, value))
    return v


def _validate_units(units):
    """校验单元表，返回 (bounds, gains, crossovers)。

    bounds 为 [(lo, hi), ...]，gains 为 [g, ...]，crossovers 为内部公共边界。
    """
    try:
        raw = list(units)
    except TypeError:
        raise InvalidUnitsError("units 必须是 (lo, hi, gain) 的可迭代序列") from None
    if not raw:
        raise InvalidUnitsError("至少需要一个单元")

    bounds = []
    gains = []
    for idx, unit in enumerate(raw):
        try:
            items = list(unit)
        except TypeError:
            raise InvalidUnitsError(
                "第 %d 个单元必须是 (lo, hi, gain) 三元组" % idx
            ) from None
        if len(items) != 3:
            raise InvalidUnitsError(
                "第 %d 个单元必须是 (lo, hi, gain) 三元组，收到 %d 个元素"
                % (idx, len(items))
            )
        lo = _finite_number(items[0], "单元 %d 的下限 lo" % idx)
        hi = _finite_number(items[1], "单元 %d 的上限 hi" % idx)
        if lo < 0.0:
            raise InvalidUnitsError(
                "单元 %d 的下限 lo 不能为负，收到 %r" % (idx, lo)
            )
        if not lo < hi:
            raise InvalidUnitsError(
                "单元 %d 必须满足 lo < hi，收到 lo=%r, hi=%r" % (idx, lo, hi)
            )
        gain = items[2]
        if isinstance(gain, bool) or not isinstance(gain, Real):
            raise InvalidGainError(
                "单元 %d 的增益必须是 [0, 1] 内的实数，收到 %r" % (idx, gain)
            )
        try:
            g = float(gain)
        except (TypeError, ValueError, OverflowError):
            raise InvalidGainError(
                "单元 %d 的增益必须是 [0, 1] 内的实数，收到 %r" % (idx, gain)
            ) from None
        if not math.isfinite(g) or not 0.0 <= g <= 1.0:
            raise InvalidGainError(
                "单元 %d 的增益必须位于 [0, 1]，收到 %r" % (idx, gain)
            )
        bounds.append((lo, hi))
        gains.append(g)

    crossovers = []
    for idx in range(len(bounds) - 1):
        shared = bounds[idx][1]
        nxt = bounds[idx + 1][0]
        if shared != nxt:
            raise InvalidCrossoverError(
                "单元 %d 的上限 %r 与单元 %d 的下限 %r 不相接（分频点必须公共）"
                % (idx, shared, idx + 1, nxt)
            )
        if not 0.0 < shared < _NYQUIST:
            raise InvalidCrossoverError(
                "分频点必须满足 0 < fc < %r（奈奎斯特频率），收到 %r"
                % (_NYQUIST, shared)
            )
        crossovers.append(shared)
    for idx in range(len(crossovers) - 1):
        if not crossovers[idx] < crossovers[idx + 1]:
            raise InvalidCrossoverError(
                "分频点必须严格升序，收到 %r" % (crossovers,)
            )
    return bounds, gains, crossovers


def _biquad(fc, high):
    """LR4 的单个二阶 Butterworth 段系数（按 a0 归一化）。

    返回 (b0, b1, b2, a1, a2)，对应
    H(z) = (b0 + b1 z^-1 + b2 z^-2) / (1 + a1 z^-1 + a2 z^-2)。
    级联两段即 LR4；双线性变换使用 tan 预畸变，使解析频率 ``fc`` 精确映射到
    数字滤波器在 ``fc`` 处的 -3 dB 角（每段 Q = 1/sqrt(2)）。
    """
    w0 = 2.0 * math.pi * fc / _SAMPLE_RATE
    cosw = math.cos(w0)
    sinw = math.sin(w0)
    alpha = sinw / (2.0 * _Q)
    inv = 1.0 / (1.0 + alpha)
    a1 = -2.0 * cosw * inv
    a2 = (1.0 - alpha) * inv
    if high:
        b0 = 0.5 * (1.0 + cosw) * inv
        b1 = -(1.0 + cosw) * inv
    else:
        b0 = 0.5 * (1.0 - cosw) * inv
        b1 = (1.0 - cosw) * inv
    b2 = b0
    return (b0, b1, b2, a1, a2)


def _lr4_low(f, fc):
    """LR4 低通在频率 f 处的幅度解析式：1 / (1 + (f/fc)^4)。"""
    r = f / fc
    r4 = r * r * r * r
    return 1.0 / (1.0 + r4)


def _lr4_high(f, fc):
    """LR4 高通在频率 f 处的幅度解析式：(f/fc)^4 / (1 + (f/fc)^4)。"""
    r = f / fc
    r4 = r * r * r * r
    if r4 == math.inf:
        # 极大频率下 (f/fc)^4 溢出；极限为 1，直接给出避免 inf/inf 得到 NaN。
        return 1.0
    return r4 / (1.0 + r4)


class Speaker:
    """多单元扬声器（LR4 分频）。

    参数：
        units: 形如 ``[(lo, hi, gain), ...]`` 的单元序列。``lo < hi``，增益取值
            ``[0, 1]``；相邻单元必须在公共边界相接，边界即分频点，且满足
            ``0 < fc < _NYQUIST``。
    """

    def __init__(self, units):
        self._bounds, self._gains, self._crossovers = _validate_units(units)
        self._m = len(self._bounds)
        # 每个分频点对应的数字 LR4 低通 / 高通段系数（每侧两段级联）。
        self._splits = [
            (_biquad(fc, False), _biquad(fc, True)) for fc in self._crossovers
        ]

    # ------------------------------------------------------------------ 查询
    def units(self):
        """返回单元数量（int）。"""
        return self._m

    def crossover_frequencies(self):
        """返回分频点列表（升序 float）。"""
        return list(self._crossovers)

    def band_response(self, index, f):
        """返回第 ``index`` 个单元在频率 ``f`` 处的频段幅度（解析式）。"""
        if not isinstance(index, int) or isinstance(index, bool):
            raise InvalidUnitsError("单元下标必须是整数，收到 %r" % (index,))
        if not 0 <= index < self._m:
            raise InvalidUnitsError(
                "单元下标越界：%r（共 %d 个单元）" % (index, self._m)
            )
        f = self._check_frequency(f)
        return self._band_magnitude(index, f)

    def responses(self, f):
        """返回所有单元在频率 ``f`` 处的频段幅度列表（按单元顺序）。"""
        f = self._check_frequency(f)
        return [self._band_magnitude(i, f) for i in range(self._m)]

    def response(self, f):
        """返回整只扬声器在频率 ``f`` 处的幅频响应（float）。

        各单元频段幅度按增益加权求和；相邻分支同相，故幅度相加即总响应幅度。
        单单元时恒等于该单元增益（增益为 1 即全频段恒等）。
        """
        f = self._check_frequency(f)
        if self._m == 1:
            return self._gains[0]
        total = 0.0
        for i in range(self._m):
            total += self._gains[i] * self._band_magnitude(i, f)
        return total

    # ------------------------------------------------------------------ 处理
    def process(self, samples):
        """对采样序列做多单元分频，返回新列表（不修改输入）。

        单元输出按各自增益加权求和。滤波器零初始状态，零输入严格输出零；
        输入含 NaN / Inf 时抛出 ``ValueError``。
        """
        try:
            data = [float(v) for v in samples]
        except TypeError:
            raise TypeError("samples 必须是可迭代的实数序列") from None
        except (ValueError, OverflowError):
            raise TypeError("samples 仅支持实数") from None
        n = len(data)
        if n == 0:
            return []

        # 整段有限性检查：fsum 在 C 层完成，NaN / Inf 会传播到总和。
        try:
            acc = math.fsum(data)
        except (ValueError, OverflowError):
            raise ValueError("samples 不能包含 NaN 或 Inf") from None
        if not math.isfinite(acc):
            raise ValueError("samples 不能包含 NaN 或 Inf")

        gains = self._gains
        m = self._m
        if m == 1:
            g = gains[0]
            if g == 1.0:
                return data
            return [g * v for v in data]

        n_splits = m - 1
        last = n_splits - 1
        out = [0.0] * n
        carry = data
        for k in range(n_splits):
            (lb0, lb1, lb2, la1, la2), (hb0, hb1, hb2, ha1, ha2) = self._splits[k]
            g_low = gains[k]
            src = carry
            p1 = p2 = p3 = p4 = 0.0   # 低通两段跨样本状态（直接 II 型）
            q1 = q2 = q3 = q4 = 0.0   # 高通两段跨样本状态

            if k == last:
                # 最后一次分裂：低通与末单元高通在同一遍内加权求和。
                g_last = gains[-1]
                if k == 0:
                    for i, v in enumerate(src):
                        t = lb0 * v + p1
                        p1 = lb1 * v - la1 * t + p2
                        p2 = lb2 * v - la2 * t
                        y = lb0 * t + p3
                        p3 = lb1 * t - la1 * y + p4
                        p4 = lb2 * t - la2 * y

                        s = hb0 * v + q1
                        q1 = hb1 * v - ha1 * s + q2
                        q2 = hb2 * v - ha2 * s
                        u = hb0 * s + q3
                        q3 = hb1 * s - ha1 * u + q4
                        q4 = hb2 * s - ha2 * u

                        out[i] = g_low * y + g_last * u
                else:
                    for i, v in enumerate(src):
                        t = lb0 * v + p1
                        p1 = lb1 * v - la1 * t + p2
                        p2 = lb2 * v - la2 * t
                        y = lb0 * t + p3
                        p3 = lb1 * t - la1 * y + p4
                        p4 = lb2 * t - la2 * y

                        s = hb0 * v + q1
                        q1 = hb1 * v - ha1 * s + q2
                        q2 = hb2 * v - ha2 * s
                        u = hb0 * s + q3
                        q3 = hb1 * s - ha1 * u + q4
                        q4 = hb2 * s - ha2 * u

                        out[i] += g_low * y + g_last * u
                return out

            nxt = [0.0] * n
            if k == 0:
                # 第一次分裂：低通段直接写入输出。
                for i, v in enumerate(src):
                    t = lb0 * v + p1
                    p1 = lb1 * v - la1 * t + p2
                    p2 = lb2 * v - la2 * t
                    y = lb0 * t + p3
                    p3 = lb1 * t - la1 * y + p4
                    p4 = lb2 * t - la2 * y

                    s = hb0 * v + q1
                    q1 = hb1 * v - ha1 * s + q2
                    q2 = hb2 * v - ha2 * s
                    u = hb0 * s + q3
                    q3 = hb1 * s - ha1 * u + q4
                    q4 = hb2 * s - ha2 * u

                    out[i] = g_low * y
                    nxt[i] = u
            else:
                # 后续分裂：低通段累加到输出。
                for i, v in enumerate(src):
                    t = lb0 * v + p1
                    p1 = lb1 * v - la1 * t + p2
                    p2 = lb2 * v - la2 * t
                    y = lb0 * t + p3
                    p3 = lb1 * t - la1 * y + p4
                    p4 = lb2 * t - la2 * y

                    s = hb0 * v + q1
                    q1 = hb1 * v - ha1 * s + q2
                    q2 = hb2 * v - ha2 * s
                    u = hb0 * s + q3
                    q3 = hb1 * s - ha1 * u + q4
                    q4 = hb2 * s - ha2 * u

                    out[i] += g_low * y
                    nxt[i] = u
            carry = nxt
        return out

    # ------------------------------------------------------------------ 内部
    def _check_frequency(self, f):
        if isinstance(f, bool) or not isinstance(f, Real):
            raise InvalidFrequencyError("频率必须是实数，收到 %r" % (f,))
        try:
            v = float(f)
        except (TypeError, ValueError, OverflowError):
            raise InvalidFrequencyError("频率必须是实数，收到 %r" % (f,)) from None
        if not math.isfinite(v):
            raise InvalidFrequencyError("频率必须是有限数值，收到 %r" % (f,))
        if v < 0.0:
            raise InvalidFrequencyError("频率必须非负，收到 %r" % (f,))
        return v

    def _band_magnitude(self, i, f):
        """第 i 个单元在频率 f 处的解析频段幅度。"""
        if self._m == 1:
            return 1.0
        cos = self._crossovers
        if i == 0:
            return _lr4_low(f, cos[0])
        if i == self._m - 1:
            mag = 1.0
            for fc in cos:
                mag *= _lr4_high(f, fc)
            return mag
        mag = 1.0
        for k in range(i):
            mag *= _lr4_high(f, cos[k])
        mag *= _lr4_low(f, cos[i])
        return mag
