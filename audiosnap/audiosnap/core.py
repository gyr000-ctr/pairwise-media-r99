"""audiosnap 核心 API：瞬态检测 + 网格吸附（仅使用 Python 标准库）。

约定
----
能量与瞬态位置
    e[i] = x[i] ** 2 为逐样本能量，分析窗口长度为 ``hop``。
    窗口能量导数 D[i] = e[i] - e[i-hop]；前 hop 个样本缺少完整历史，
    以首样本能量 e[0] 为基线，避免把恒定 DC 信号误判为瞬态。
    D 中每个正的局部极大即一个瞬态；平台取首个样本。
    瞬态位置就是样本下标 i（int），因此与解析式完全一致（误差 0 ≤ 1e-9）。
    全零 / 恒定信号没有正导数，返回空列表（不产生任何改动）。

网格吸附
    网格点为 ``grid`` 的整数倍；``snap`` 返回距离 ``pos`` 最近的网格点。
    ``grid`` 为整数时返回 int，否则返回 float。
    位置到原位置的距离不超过半格：整数网格使用精确整数运算，浮点误差 ≤ 1e-12。
    取整规则为“四舍五入向上”，映射单调不减，因此吸附结果不会交叉。

异常
    InvalidHopError / InvalidGridError / InvalidPositionError 均继承 ValueError，
    但类型彼此不同，调用方可以区分。
"""

import math
from numbers import Real

__all__ = [
    "Snap",
    "AudiosnapError",
    "InvalidHopError",
    "InvalidGridError",
    "InvalidPositionError",
]


class AudiosnapError(ValueError):
    """audiosnap 参数错误的基类。"""


class InvalidHopError(AudiosnapError):
    """hop（分析窗口长度）非法。"""


class InvalidGridError(AudiosnapError):
    """grid（网格间距）非法。"""


class InvalidPositionError(AudiosnapError):
    """待吸附位置非法。"""


def _positive_int(value, exc, name):
    """把 value 校验为正整数（允许整数值的浮点），否则抛出 exc。"""
    if isinstance(value, bool) or not isinstance(value, Real):
        raise exc("%s 必须是正整数，收到 %r" % (name, value))
    try:
        f = float(value)
    except (TypeError, ValueError, OverflowError):
        raise exc("%s 必须是正整数，收到 %r" % (name, value)) from None
    if not math.isfinite(f) or f != math.floor(f) or f <= 0.0:
        raise exc("%s 必须是正整数，收到 %r" % (name, value))
    return int(f)


def _normalize_grid(grid):
    """校验并归一化网格间距：正有限数；整数值返回 int，否则返回 float。"""
    if isinstance(grid, bool) or not isinstance(grid, Real):
        raise InvalidGridError("grid 必须是正的有限数，收到 %r" % (grid,))
    if isinstance(grid, int):
        if grid <= 0:
            raise InvalidGridError("grid 必须大于 0，收到 %r" % (grid,))
        return grid
    try:
        f = float(grid)
    except (TypeError, ValueError, OverflowError):
        raise InvalidGridError("grid 必须是正的有限数，收到 %r" % (grid,)) from None
    if not math.isfinite(f) or f <= 0.0:
        raise InvalidGridError("grid 必须是正的有限数，收到 %r" % (grid,))
    if f.is_integer() and abs(f) < 2 ** 63:
        return int(f)
    return f


class Snap:
    """把瞬态位置吸附到最近网格点。"""

    def __init__(self, hop, grid):
        self.hop = _positive_int(hop, InvalidHopError, "hop")
        self.grid = _normalize_grid(grid)

    def onsets(self, samples):
        """返回瞬态位置（样本下标，升序 int 列表）。"""
        try:
            n = len(samples)
        except TypeError:
            raise TypeError("samples 必须是可迭代的实数序列") from None
        if n == 0:
            return []

        try:
            energy = [float(v) * float(v) for v in samples]
        except (TypeError, ValueError, OverflowError) as exc:
            raise TypeError("samples 仅支持实数") from exc

        total = math.fsum(energy)  # NaN / Inf / 溢出会传播到总和
        if not math.isfinite(total):
            raise ValueError("samples 不能包含 NaN、Inf 或溢出值")

        max_e = max(energy)
        if max_e <= 0.0:
            return []  # 静音：没有瞬态
        threshold = 1e-12 * max_e

        hop = self.hop
        base = energy[0]  # 前 hop 个样本的缺失历史用首样本基线补齐
        out = []
        prev_d = None
        for i in range(n):
            d = energy[i] - (energy[i - hop] if i >= hop else base)
            if i + 1 < n:
                j = i + 1 - hop
                d_next = energy[i + 1] - (energy[j] if j >= 0 else base)
            else:
                d_next = None
            left_ok = prev_d is None or d > prev_d
            right_ok = d_next is None or d >= d_next
            if d > threshold and left_ok and right_ok:
                out.append(i)
            prev_d = d
        return out

    def snap(self, pos):
        """把 pos 吸附到最近网格点；偏移不超过半格。"""
        if isinstance(pos, bool) or not isinstance(pos, Real):
            raise InvalidPositionError("pos 必须是有限非负实数，收到 %r" % (pos,))
        try:
            p = float(pos)
        except (TypeError, ValueError, OverflowError):
            raise InvalidPositionError(
                "pos 必须是有限非负实数，收到 %r" % (pos,)
            ) from None
        if not math.isfinite(p):
            raise InvalidPositionError("pos 必须是有限值，收到 %r" % (pos,))
        if p < 0.0:
            raise InvalidPositionError("pos 必须非负，收到 %r" % (pos,))

        g = self.grid
        if isinstance(g, int):
            # 精确整数运算，避免浮点误差；四舍五入向上（半格进位）。
            if isinstance(pos, int):
                return ((2 * pos + g) // (2 * g)) * g
            if p.is_integer():
                pi = int(p)
                return ((2 * pi + g) // (2 * g)) * g
            k = math.floor(p / g + 0.5)
            return int(k) * g

        # 浮点网格
        k = math.floor(p / g + 0.5)
        return k * g
