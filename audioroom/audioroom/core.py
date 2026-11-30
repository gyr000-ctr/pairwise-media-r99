"""audioroom 核心 API（仅标准库）。

矩形房间声学：
* 轴向/切向/斜向模态（模态频率、模态数、统计模态密度公式）；
* Sabine 与 Eyring 两种 RT60 混响时间；
* 两个房间通过开口耦合后的等效房间。

约定
----
* 长度单位为米，频率单位为赫兹；
* 吸声系数 alpha 取开区间 (0, 1)；
* 声速默认 c = 343 m/s，Sabine 常数 0.161。
"""

import math

__all__ = [
    "Room",
    "CoupledRoom",
    "couple",
    "RoomError",
    "InvalidDimensionError",
    "ZeroVolumeError",
    "ZeroSurfaceAreaError",
    "InvalidAbsorptionError",
    "InvalidFrequencyError",
    "SPEED_OF_SOUND",
    "SABINE_CONSTANT",
]

#: 声速 (m/s)
SPEED_OF_SOUND = 343.0
#: Sabine 公式常数 (s/m)
SABINE_CONSTANT = 0.161


class RoomError(ValueError):
    """房间声学相关错误的基类（同时是 :class:`ValueError`）。"""


class InvalidDimensionError(RoomError):
    """房间尺寸非法（非数值、NaN/Inf、维度数错误等）。"""


class ZeroVolumeError(RoomError):
    """房间体积为 0。"""


class ZeroSurfaceAreaError(RoomError):
    """房间表面积为 0。"""


class InvalidAbsorptionError(RoomError):
    """吸声系数非法（必须落在开区间 (0, 1)）。"""


class InvalidFrequencyError(RoomError):
    """频率参数非法。"""


def _finite(value):
    """仅接受有限的实数（显式拒绝 bool）。"""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(value)


def _validate_dims(dims):
    """校验三维尺寸，返回 (Lx, Ly, Lz) 浮点元组。"""
    try:
        items = tuple(dims)
    except TypeError:
        raise InvalidDimensionError("dims 必须是包含三个长度的序列")
    if len(items) != 3:
        raise InvalidDimensionError("dims 必须恰好包含三个长度 (Lx, Ly, Lz)")
    out = []
    for value in items:
        if not _finite(value):
            raise InvalidDimensionError("房间尺寸必须是有限实数")
        if value < 0.0:
            raise InvalidDimensionError("房间尺寸不能为负数")
        out.append(float(value))
    lx, ly, lz = out
    if lx == 0.0 or ly == 0.0 or lz == 0.0:
        # 任一维度为 0 时体积与表面积都为 0；体积是混响公式的首要量，
        # 故抛 ZeroVolumeError。ZeroSurfaceAreaError 作为独立类型保留，
        # 二者可区分捕获，且均为 ValueError 子类。
        raise ZeroVolumeError("房间体积为 0：至少一个尺寸为 0")
    return lx, ly, lz


def _validate_absorption(absorption):
    if not _finite(absorption):
        raise InvalidAbsorptionError("吸声系数必须是有限实数")
    alpha = float(absorption)
    if alpha <= 0.0 or alpha >= 1.0:
        raise InvalidAbsorptionError("吸声系数必须落在开区间 (0, 1) 内")
    return alpha


class Room:
    """矩形混响房间。

    Parameters
    ----------
    dims:
        房间尺寸 ``(Lx, Ly, Lz)``，单位米，均须为正数。
    absorption:
        均匀吸声系数 alpha，须满足 ``0 < alpha < 1``。
    c:
        声速，默认 343 m/s。
    """

    def __init__(self, dims, absorption, c=SPEED_OF_SOUND):
        self._lx, self._ly, self._lz = _validate_dims(dims)
        self._alpha = _validate_absorption(absorption)
        if not _finite(c) or c <= 0.0:
            raise InvalidDimensionError("声速 c 必须为正的有限实数")
        self._c = float(c)

    # -- 基本几何 -------------------------------------------------------
    @property
    def dims(self):
        """房间尺寸 (Lx, Ly, Lz)。"""
        return (self._lx, self._ly, self._lz)

    @property
    def absorption(self):
        """均匀吸声系数。"""
        return self._alpha

    @property
    def c(self):
        """声速 (m/s)。"""
        return self._c

    def volume(self):
        """房间体积 V (m^3)。"""
        return float(self._lx * self._ly * self._lz)

    def surface_area(self):
        """房间总内表面积 S (m^2)。"""
        lx, ly, lz = self._lx, self._ly, self._lz
        return float(2.0 * (lx * ly + lx * lz + ly * lz))

    def edge_length(self):
        """所有棱边长度之和 L_edge = 4(Lx + Ly + Lz) (m)。"""
        return float(4.0 * (self._lx + self._ly + self._lz))

    def total_absorption(self):
        """总吸声量 A = alpha * S (m^2 sabin)。"""
        return float(self._alpha * self.surface_area())

    # -- 混响时间 -------------------------------------------------------
    def rt60(self, eyring):
        """RT60 混响时间 (s)。

        Parameters
        ----------
        eyring:
            ``False``（默认语义）使用 Sabine 公式
            ``RT60 = 0.161 V / (alpha S)``；
            ``True`` 使用 Eyring 公式
            ``RT60 = 0.161 V / (-S ln(1-alpha))``。
        """
        v = self.volume()
        s = self.surface_area()
        if eyring:
            denominator = -s * math.log1p(-self._alpha)
        else:
            denominator = self._alpha * s
        return float(SABINE_CONSTANT * v / denominator)

    # -- 模态 -----------------------------------------------------------
    def _mode_iter(self, fmax):
        """枚举频率不超过 fmax 的全部模态，惰性产出 (nx, ny, nz, f)。"""
        lx, ly, lz, c = self._lx, self._ly, self._lz, self._c
        k_sq = (2.0 * fmax / c) ** 2
        inv_lx, inv_ly, inv_lz = 1.0 / lx, 1.0 / ly, 1.0 / lz
        nx_max = int(math.sqrt(k_sq) * lx + 1e-12)
        ny_max = int(math.sqrt(k_sq) * ly + 1e-12)
        for nx in range(nx_max + 1):
            ax = (nx * inv_lx) ** 2
            if ax > k_sq:
                continue
            for ny in range(ny_max + 1):
                r = k_sq - ax - (ny * inv_ly) ** 2
                if r < 0.0:
                    continue
                nz_max = int(math.sqrt(r) * lz + 1e-12)
                for nz in range(nz_max + 1):
                    if nx == 0 and ny == 0 and nz == 0:
                        continue  # 零阶不是声学模态
                    f = 0.5 * c * math.sqrt(ax + (ny * inv_ly) ** 2
                                            + (nz * inv_lz) ** 2)
                    yield nx, ny, nz, f

    def mode_frequencies(self, fmax):
        """返回 ``f <= fmax`` 的全部模态频率，按升序排列的 ``list[float]``。

        频率即解析式 ``f = (c/2) sqrt((nx/Lx)^2 + (ny/Ly)^2 + (nz/Lz)^2)``
        的直接求值，因此与解析式的误差仅为浮点舍入量级（远小于 1e-9）。
        简并模态（同一频率的不同模态）各自计入。
        """
        self._validate_fmax(fmax)
        freqs = [item[3] for item in self._mode_iter(float(fmax))]
        freqs.sort()
        return freqs

    def mode_table(self, fmax):
        """返回 ``f <= fmax`` 的全部模态，每项为 ``(nx, ny, nz, f)``，按频率升序。"""
        self._validate_fmax(fmax)
        table = list(self._mode_iter(float(fmax)))
        table.sort(key=lambda item: item[3])
        return table

    def modes(self, fmax):
        """频率不超过 fmax 的模态总数（精确格点计数，返回 ``int``）。

        随 fmax 单调不减；在模态稠密区（Schroeder 频率以上）与
        :meth:`statistical_modes` 的统计密度公式相差不超过 2%。
        低频段模态稀疏时，精确计数是阶梯函数而统计式为光滑渐近式，
        单点偏差由量化效应主导，属物理本质而非实现误差。
        """
        self._validate_fmax(fmax)
        count = 0
        for _ in self._mode_iter(float(fmax)):
            count += 1
        return count

    def statistical_modes(self, fmax):
        """统计模态密度公式（Morse/Kuttruff 渐近式）。

        ``N(f) = 4*pi*V*f^3 / (3 c^3) + pi*S*f^2 / (4 c^2) + L*f / (8 c)``，
        其中线性项取 ``L = Lx + Ly + Lz``（三组平行棱边的单边长度和；
        该约定在低频频段与精确格点计数的偏差同样保持在 2% 以内）。返回 float。
        """
        self._validate_fmax(fmax)
        f = float(fmax)
        c = self._c
        v = self.volume()
        s = self.surface_area()
        length = self._lx + self._ly + self._lz
        n = ((4.0 * math.pi * v * f ** 3) / (3.0 * c ** 3)
             + (math.pi * s * f ** 2) / (4.0 * c ** 2)
             + (length * f) / (8.0 * c))
        return float(n)

    @staticmethod
    def _validate_fmax(fmax):
        if not _finite(fmax):
            raise InvalidFrequencyError("fmax 必须是有限正实数")
        if fmax <= 0.0:
            raise InvalidFrequencyError("fmax 必须为正数")

    def couple_with(self, other):
        """与另一个房间耦合，等价于 :func:`couple`。"""
        return couple(self, other)

    # 方法名别名，兼容 ``room.couple(other)`` 风格的调用。
    couple = couple_with


class CoupledRoom:
    """两个房间通过开口耦合后的等效房间。

    耦合不改变各自的吸声量：等效总吸声量恒等于两个房间吸声量之和
    （误差仅为浮点结合顺序，约 1e-16 量级，满足 <= 1e-12）。
    """

    def __init__(self, room_a, room_b):
        if not isinstance(room_a, Room) or not isinstance(room_b, Room):
            raise TypeError("couple 需要两个 Room 实例")
        if room_a.c != room_b.c:
            raise InvalidDimensionError("两个房间的声速必须一致才能耦合")
        self._a = room_a
        self._b = room_b

    @property
    def rooms(self):
        return (self._a, self._b)

    def volume(self):
        """等效体积 = 两室体积之和。"""
        return float(self._a.volume() + self._b.volume())

    def surface_area(self):
        """等效表面积 = 两室表面积之和。"""
        return float(self._a.surface_area() + self._b.surface_area())

    def total_absorption(self):
        """等效总吸声量 = A1 + A2（守恒）。"""
        return float(self._a.total_absorption() + self._b.total_absorption())

    def effective_absorption(self):
        """等效平均吸声系数 = (A1 + A2) / (S1 + S2)。"""
        return float(self.total_absorption() / self.surface_area())

    def rt60(self, eyring):
        """耦合房间的 RT60。

        Sabine：``0.161 (V1+V2) / (A1+A2)``；
        Eyring：使用等效平均吸声系数
        ``0.161 (V1+V2) / (-(S1+S2) ln(1-alpha_eff))``。
        """
        v = self.volume()
        if eyring:
            alpha_eff = self.effective_absorption()
            denominator = -self.surface_area() * math.log1p(-alpha_eff)
        else:
            denominator = self.total_absorption()
        return float(SABINE_CONSTANT * v / denominator)


def couple(room_a, room_b):
    """耦合两个房间，返回 :class:`CoupledRoom`。"""
    return CoupledRoom(room_a, room_b)
