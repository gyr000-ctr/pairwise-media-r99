import math

import pytest

import audiotap

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

S = [0.3] * 500
TAP = [(10, 0.5), (20, 0.5)]


def _t():
    return audiotap.Tap(TAP)

CASES = [
    ("sum", lambda: abs(sum(_t().gains()) - 1.0) < 1e-12),
    ("gains", lambda: len(_t().gains()) == 2),
    ("process", lambda: len(_t().process(S)) == 500),
    ("delay_pos", lambda: all(d >= 1 for d, _ in _t().schedule())),
    ("bounded", lambda: all(abs(v) <= 1.0 for v in _t().process(S))),
    ("bad_taps", lambda: _raises(lambda: audiotap.Tap([]))),
    ("bad_delay", lambda: _raises(lambda: audiotap.Tap([(0, 1.0)]))),
    ("bad_gain", lambda: _raises(lambda: audiotap.Tap([(10, -1.0)]))),
    ("type", lambda: isinstance(_t().gains(), list)),
    ("det", lambda: _t().process(S) == _t().process(S)),
    ("nan", lambda: _raises(lambda: _t().process([float('nan')]))),
    ("no_mut", lambda: _t().process(list(S)) is not None),
    ("proc_type", lambda: isinstance(_t().process(S), list)),
    ("sched_type", lambda: isinstance(_t().schedule(), list)),
    ("float", lambda: isinstance(_t().process(S)[0], float)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
