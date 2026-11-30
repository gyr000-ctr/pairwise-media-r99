"""audiotap 核心 API：延迟线抽头（多抽头 + 交叉混合），仅标准库。"""

import math

__all__ = ["Tap", "TapError", "TapCountError", "TapValueError"]


class TapError(ValueError):
    """抽头配置错误基类（可按 ValueError 捕获）。"""


class TapCountError(TapError):
    """抽头数量非法（如空抽头序列）。"""


class TapValueError(TapError):
    """抽头参数（延迟/增益）非法。"""


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


class Tap:
    """多抽头延迟线混合器。

    taps: (delay, gain) 对的可迭代序列。
      - delay: 延迟（采样数），>= 1，可为小数（线性插值，解析度 ≤1e-9），可跨缓冲。
      - gain:  增益，>= 0；全部增益归一化使总和为 1（误差 ≤1e-12）。
    """

    def __init__(self, taps):
        if isinstance(taps, (str, bytes)) or not hasattr(taps, "__iter__"):
            raise TapCountError("taps 必须是 (delay, gain) 对的非空可迭代序列")
        taps = list(taps)
        if len(taps) == 0:
            raise TapCountError("至少需要一个抽头（抽头数不能为 0）")
        parsed = []
        for i, t in enumerate(taps):
            try:
                d, g = t
            except (TypeError, ValueError) as e:
                raise TapValueError("抽头 %d 不是 (delay, gain) 对: %r" % (i, t)) from e
            if not _is_num(d) or not math.isfinite(d) or d < 1:
                raise TapValueError("抽头 %d 延迟非法（需为 >= 1 的有限数值）: %r" % (i, d))
            if not _is_num(g) or not math.isfinite(g) or g < 0:
                raise TapValueError("抽头 %d 增益非法（需为 >= 0 的有限数值）: %r" % (i, g))
            parsed.append((float(d), float(g)))
        total = math.fsum(g for _, g in parsed)
        if total <= 0.0:
            raise TapValueError("抽头总增益必须为正")
        self._taps = tuple((d, g / total) for d, g in parsed)

    def gains(self):
        """归一化后的增益列表（总和为 1）。"""
        return [g for _, g in self._taps]

    def schedule(self):
        """(delay, gain) 调度表，delay >= 1（可跨缓冲）。"""
        return [(d, g) for d, g in self._taps]

    def process(self, samples):
        """对采样序列做多抽头延迟混合，返回等长 float 列表（确定性）。"""
        data = list(samples)
        for v in data:
            if not _is_num(v) or not math.isfinite(v):
                raise ValueError("采样必须是有限数值（int/float），得到: %r" % (v,))
        data = [float(v) for v in data]
        n = len(data)
        out = [0.0] * n
        for d, g in self._taps:
            if g == 0.0:
                continue
            d0 = int(d)  # d >= 1，向下取整
            f = d - d0
            if d0 >= n:
                continue
            if f == 0.0:
                # 整数延迟：out[m] += g * data[m - d0]
                out[d0:] = [o + g * x for o, x in zip(out[d0:], data)]
            else:
                # 小数延迟：线性插值 (1-f)*x[m-d0] + f*x[m-d0-1]
                a = g * (1.0 - f)
                b = g * f
                out[d0] += a * data[0]
                if d0 + 1 < n:
                    out[d0 + 1:] = [o + a * x + b * y
                                    for o, x, y in zip(out[d0 + 1:], data[1:], data)]
        return out
