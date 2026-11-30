import math

import pytest

import audioroom

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

def _r():
    return audioroom.Room((4.0, 5.0, 3.0), 0.2)

CASES = [
    ("rt60", lambda: _r().rt60(False) > 0.0),
    ("eyring", lambda: _r().rt60(True) <= _r().rt60(False) + 1e-9),
    ("modes", lambda: _r().modes(1000.0) > 0),
    ("monotone", lambda: _r().modes(1000.0) <= _r().modes(2000.0)),
    ("volume", lambda: abs(_r().volume() - 60.0) < 1e-9),
    ("bad_dims", lambda: _raises(lambda: audioroom.Room((0.0, 5.0, 3.0), 0.2))),
    ("bad_absorption", lambda: _raises(lambda: audioroom.Room((4.0, 5.0, 3.0), 1.0))),
    ("bad_fmax", lambda: _raises(lambda: _r().modes(0.0))),
    ("type", lambda: isinstance(_r().rt60(False), float)),
    ("det", lambda: _r().rt60(False) == _r().rt60(False)),
    ("nan", lambda: _raises(lambda: _r().modes(float('nan')))),
    ("no_mut", lambda: _r().modes(500.0) is not None),
    ("modes_type", lambda: isinstance(_r().modes(500.0), int)),
    ("surfaces", lambda: isinstance(_r().surface_area(), float)),
    ("float", lambda: isinstance(_r().surface_area(), float)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
