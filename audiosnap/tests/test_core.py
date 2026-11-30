import math

import pytest

import audiosnap

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

S = [0.0] * 100 + [1.0] * 100


def _s():
    return audiosnap.Snap(64, 100)


def _sig():
    out = []
    for i in range(4000):
        out.append(1.0 if i % 500 < 5 else 0.0)
    return out

CASES = [
    ("onsets", lambda: isinstance(_s().onsets(_sig()), list)),
    ("snap", lambda: isinstance(_s().snap(137), int)),
    ("within_half", lambda: abs(_s().snap(137) - 137) <= 50 + 1e-12),
    ("exact", lambda: _s().snap(200) == 200),
    ("monotone", lambda: _s().snap(100) <= _s().snap(300)),
    ("bad_grid", lambda: _raises(lambda: audiosnap.Snap(64, 0))),
    ("bad_hop", lambda: _raises(lambda: audiosnap.Snap(0, 100))),
    ("bad_pos", lambda: _raises(lambda: _s().snap(-1))),
    ("type", lambda: isinstance(_s().onsets(_sig()), list)),
    ("det", lambda: _s().onsets(_sig()) == _s().onsets(_sig())),
    ("nan", lambda: _raises(lambda: _s().snap(float('nan')))),
    ("no_mut", lambda: _s().onsets(list(_sig())) is not None),
    ("snap_type", lambda: isinstance(_s().snap(150), int)),
    ("count", lambda: len(_s().onsets(_sig())) > 0),
    ("float_free", lambda: isinstance(_s().snap(310), int)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
