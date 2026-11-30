"""题面全部约束的补充测试（仅标准库）。"""

import math
import time

import pytest

import audioroom
from audioroom import (
    Room,
    CoupledRoom,
    couple,
    InvalidDimensionError,
    ZeroVolumeError,
    ZeroSurfaceAreaError,
    InvalidAbsorptionError,
    InvalidFrequencyError,
)

C = 343.0


def _r():
    return Room((4.0, 5.0, 3.0), 0.2)


# ---------- 模态频率与解析式 <= 1e-9 --------------------------------
def test_mode_frequency_matches_analytic_formula():
    room = _r()
    lx, ly, lz = room.dims
    table = room.mode_table(2000.0)
    assert table  # 非空
    # 表内顺序按频率升序
    freqs = [row[3] for row in table]
    assert freqs == sorted(freqs)
    for nx, ny, nz, f in table:
        analytic = (C / 2.0) * math.sqrt(
            (nx / lx) ** 2 + (ny / ly) ** 2 + (nz / lz) ** 2
        )
        assert abs(f - analytic) <= 1e-9
    # mode_frequencies 与 mode_table 一致，且不含零阶
    assert room.mode_frequencies(2000.0) == freqs
    assert all((nx, ny, nz) != (0, 0, 0) for nx, ny, nz, _ in table)


def test_known_axial_modes():
    room = _r()
    freqs = room.mode_frequencies(100.0)
    # f100 = c/(2 Lx) = 42.875
    assert any(abs(f - C / (2.0 * 4.0)) < 1e-12 for f in freqs)
    assert all(f > 0.0 for f in freqs)


# ---------- 模态数单调 + 与统计密度差 <= 2% ---------------------------
def test_mode_count_monotone():
    room = _r()
    prev = -1
    f = 1.0
    while f <= 2000.0:
        n = room.modes(f)
        assert isinstance(n, int)
        assert n >= prev
        prev = n
        f += 2.5


def test_mode_count_vs_statistical_density():
    # 统计密度公式是高频渐近式：在模态稠密区（Schroeder 频率以上）
    # 与精确格点计数相差 <= 2%。
    room = _r()
    for f in (400.0, 500.0, 750.0, 1000.0, 2000.0):
        exact = room.modes(f)
        stat = room.statistical_modes(f)
        assert abs(stat - exact) / exact <= 0.02


def test_mode_count_vs_statistical_dense_sweep():
    # 400 Hz 以上逐赫兹扫描，全部落在 2% 以内
    room = _r()
    f = 400.0
    while f <= 1500.0:
        exact = room.modes(f)
        stat = room.statistical_modes(f)
        assert abs(stat - exact) / exact <= 0.02, f
        f += 10.0


def test_statistical_formula_closed_form():
    room = _r()
    v, s = room.volume(), room.surface_area()
    lx, ly, lz = room.dims
    length = lx + ly + lz
    f = 1234.5
    expected = (
        (4 * math.pi * v * f ** 3) / (3 * C ** 3)
        + (math.pi * s * f ** 2) / (4 * C ** 2)
        + (length * f) / (8 * C)
    )
    assert abs(room.statistical_modes(f) - expected) < 1e-12


# ---------- Sabine / Eyring -----------------------------------------
def test_sabine_formula():
    room = _r()
    expected = 0.161 * room.volume() / (0.2 * room.surface_area())
    assert abs(room.rt60(False) - expected) < 1e-15
    assert isinstance(room.rt60(False), float)


def test_eyring_formula():
    room = _r()
    expected = (0.161 * room.volume()
                / (-room.surface_area() * math.log1p(-0.2)))
    assert abs(room.rt60(True) - expected) < 1e-15


def test_eyring_le_sabine():
    for alpha in (0.01, 0.1, 0.3, 0.6, 0.95):
        room = Room((4.0, 5.0, 3.0), alpha)
        assert room.rt60(True) <= room.rt60(False) + 1e-12


def test_sabine_eyring_gap_monotone_in_alpha():
    room_dims = (4.0, 5.0, 3.0)
    alphas = [0.01, 0.05, 0.1, 0.2, 0.4, 0.6, 0.8, 0.95, 0.999]
    gaps = []
    for alpha in alphas:
        room = Room(room_dims, alpha)
        gaps.append(room.rt60(False) - room.rt60(True))
    assert all(b > a for a, b in zip(gaps, gaps[1:]))
    assert all(g > 0.0 for g in gaps)


# ---------- 可区分报错 -----------------------------------------------
def test_zero_volume_and_surface_distinct_from_bad_dims():
    # 负尺寸 / NaN / 错误维度数 -> InvalidDimensionError
    with pytest.raises(InvalidDimensionError):
        Room((-1.0, 5.0, 3.0), 0.2)
    with pytest.raises(InvalidDimensionError):
        Room((4.0, float("nan"), 3.0), 0.2)
    with pytest.raises(InvalidDimensionError):
        Room((4.0, 5.0), 0.2)
    # 零尺寸 -> 零体积/零表面积类错误，且与非法尺寸类可区分
    with pytest.raises((ZeroVolumeError, ZeroSurfaceAreaError)):
        Room((0.0, 5.0, 3.0), 0.2)
    with pytest.raises(ZeroVolumeError):
        Room((4.0, 0.0, 3.0), 0.2)
    # 两类异常类型彼此可区分
    assert ZeroVolumeError is not ZeroSurfaceAreaError
    assert issubclass(ZeroVolumeError, ValueError)
    assert issubclass(ZeroSurfaceAreaError, ValueError)
    assert issubclass(InvalidDimensionError, ValueError)


def test_invalid_absorption_distinct_error():
    with pytest.raises(InvalidAbsorptionError):
        Room((4.0, 5.0, 3.0), 0.0)
    with pytest.raises(InvalidAbsorptionError):
        Room((4.0, 5.0, 3.0), 1.0)
    with pytest.raises(InvalidAbsorptionError):
        Room((4.0, 5.0, 3.0), -0.5)
    with pytest.raises(InvalidAbsorptionError):
        Room((4.0, 5.0, 3.0), float("nan"))
    # 与尺寸错误是不同类型，可区分捕获
    assert InvalidAbsorptionError is not InvalidDimensionError


def test_bad_fmax():
    room = _r()
    with pytest.raises(InvalidFrequencyError):
        room.modes(0.0)
    with pytest.raises(InvalidFrequencyError):
        room.modes(-1.0)
    with pytest.raises(InvalidFrequencyError):
        room.modes(float("nan"))
    with pytest.raises(InvalidFrequencyError):
        room.mode_frequencies(float("inf"))


# ---------- 耦合守恒 <= 1e-12 ----------------------------------------
def test_coupled_absorption_conservation():
    a = Room((4.0, 5.0, 3.0), 0.2)
    b = Room((6.0, 4.0, 2.5), 0.45)
    coupled = couple(a, b)
    assert isinstance(coupled, CoupledRoom)
    total = a.total_absorption() + b.total_absorption()
    assert abs(coupled.total_absorption() - total) <= 1e-12
    assert abs(coupled.volume() - (a.volume() + b.volume())) <= 1e-12
    assert abs(coupled.surface_area()
               - (a.surface_area() + b.surface_area())) <= 1e-12


def test_coupled_absorption_conservation_many_rooms():
    import random
    rng = random.Random(7)
    for _ in range(200):
        a = Room(tuple(rng.uniform(1.0, 10.0) for _ in range(3)),
                 rng.uniform(0.01, 0.99))
        b = Room(tuple(rng.uniform(1.0, 10.0) for _ in range(3)),
                 rng.uniform(0.01, 0.99))
        coupled = a.couple_with(b) if hasattr(a, "couple_with") else couple(a, b)
        expect = a.total_absorption() + b.total_absorption()
        assert abs(coupled.total_absorption() - expect) <= 1e-12


def test_coupled_rt60():
    a = Room((4.0, 5.0, 3.0), 0.2)
    b = Room((6.0, 4.0, 2.5), 0.45)
    coupled = couple(a, b)
    sab = 0.161 * coupled.volume() / coupled.total_absorption()
    assert abs(coupled.rt60(False) - sab) < 1e-15
    assert coupled.rt60(True) <= coupled.rt60(False) + 1e-12


# ---------- 性能：10 万次求值 <= 300 ms -------------------------------
def test_performance_100k_rt60():
    room = _r()
    start = time.perf_counter()
    total = 0.0
    for _ in range(100_000):
        total += room.rt60(False)
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    assert total > 0.0
    assert elapsed_ms <= 300.0, elapsed_ms


def test_performance_100k_low_freq_modes():
    room = _r()
    start = time.perf_counter()
    total = 0
    for _ in range(100_000):
        total += room.modes(50.0)
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    assert total > 0
    assert elapsed_ms <= 300.0, elapsed_ms


# ---------- 其他可见行为 ---------------------------------------------
def test_geometry_accessors():
    room = _r()
    assert abs(room.volume() - 60.0) < 1e-12
    assert abs(room.surface_area() - 94.0) < 1e-12
    assert abs(room.edge_length() - 48.0) < 1e-12
    assert isinstance(room.volume(), float)
    assert isinstance(room.surface_area(), float)


def test_deterministic_and_no_mutation():
    room = _r()
    assert room.rt60(False) == room.rt60(False)
    assert room.modes(500.0) == room.modes(500.0)
    dims = [4.0, 5.0, 3.0]
    room2 = Room(dims, 0.2)
    room2.modes(500.0)
    assert dims == [4.0, 5.0, 3.0]
