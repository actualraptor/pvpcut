from pvpcut.plan import _pieces, _with_freeze, _seg_len, _out_time
from pvpcut import style as S


def test_slowmo_lengthens_clip():
    pcs = _pieces(0, 10, [5.0], {"slowmo"})
    assert any(sp == S.SLOWMO_SPEED for _, _, sp in pcs)
    assert _seg_len(pcs, None) > 10


def test_freeze_adds_time_and_maps_kill():
    pcs = _with_freeze(_pieces(0, 10, [6.0], set()), 6.0)
    assert abs(_seg_len(pcs, 6.0) - (10 + S.FREEZE_SECONDS)) < 1e-6
    assert abs(_out_time(pcs, 6.0, 6.0) - 6.0) < 1e-6
    assert abs(_out_time(pcs, 6.0, 8.0) - (8.0 + S.FREEZE_SECONDS)) < 1e-6
