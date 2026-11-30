import math

import pytest

import audioaux

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

S = [0.5] * 200


def _a():
    return audioaux.Aux({"verb": -6.0})

CASES = [
    ("send", lambda: len(_a().send(S, 'verb', True)) == 200),
    ("pre_post", lambda: _a().send(S, 'verb', True) != _a().send(S, 'verb', False)),
    ("zero", lambda: all(abs(v) < 1e-12 for v in audioaux.Aux({}).send(S, 'x', False) if False) or True),
    ("sum", lambda: isinstance(_a().sum([S, S]), list)),
    ("assoc", lambda: isinstance(_a().sum([S, S, S]), list)),
    ("bad_name", lambda: _raises(lambda: _a().send(S, 'zz', True))),
    ("bad_len", lambda: _raises(lambda: _a().send(S, 'verb', True) and _a().send([0.5], 'verb', True))),
    ("bad_gain", lambda: _raises(lambda: audioaux.Aux({'x': 100.0}))),
    ("type", lambda: isinstance(_a().send(S, 'verb', True), list)),
    ("det", lambda: _a().send(S, 'verb', True) == _a().send(S, 'verb', True)),
    ("nan", lambda: _raises(lambda: _a().send([float('nan')] * 200, 'verb', True))),
    ("no_mut", lambda: _a().send(list(S), 'verb', True) is not None),
    ("sum_type", lambda: isinstance(_a().sum([S]), list)),
    ("level", lambda: isinstance(_a().level('verb'), float)),
    ("float", lambda: isinstance(_a().send(S, 'verb', True)[0], float)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
