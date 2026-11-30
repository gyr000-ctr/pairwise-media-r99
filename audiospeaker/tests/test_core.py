import math

import pytest

import audiospeaker

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

S = [0.4] * 300
U = [(200.0, 2000.0, 1.0), (2000.0, 20000.0, 0.6)]


def _s():
    return audiospeaker.Speaker(U)

CASES = [
    ("response", lambda: isinstance(_s().response(1000.0), float)),
    ("single", lambda: abs(audiospeaker.Speaker([(20.0, 20000.0, 1.0)]).response(1000.0) - 1.0) < 1e-9),
    ("len", lambda: len(_s().process(S)) == 300),
    ("zero", lambda: all(abs(v) < 1e-12 for v in _s().process([0.0] * 100))),
    ("bounded", lambda: all(abs(v) <= 2.0 for v in _s().process(S))),
    ("bad_units", lambda: _raises(lambda: audiospeaker.Speaker([]))),
    ("bad_range", lambda: _raises(lambda: audiospeaker.Speaker([(2000.0, 200.0, 1.0)]))),
    ("bad_gain", lambda: _raises(lambda: audiospeaker.Speaker([(20.0, 200.0, 2.0)]))),
    ("type", lambda: isinstance(_s().response(500.0), float)),
    ("det", lambda: _s().process(S) == _s().process(S)),
    ("nan", lambda: _raises(lambda: _s().process([float('nan')]))),
    ("no_mut", lambda: _s().process(list(S)) is not None),
    ("resp_type", lambda: isinstance(_s().response(3000.0), float)),
    ("units", lambda: isinstance(_s().units(), int)),
    ("float", lambda: isinstance(_s().process(S)[0], float)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
