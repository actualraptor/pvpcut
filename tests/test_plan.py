from pathlib import Path
from pvpcut.naming import Clip
from pvpcut.plan import _pieces, _with_freeze, _seg_len, _out_time, _plan_clip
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


def test_a_fail_is_cut_around_my_death():
    # a 60 s 'funny' clip where I die at 40 s: no kills, so it used to be cut to the first few seconds
    c = Clip(path=Path("fail.mp4"), type="funny", duration=60.0,
             marks=[{"t": 40.0, "kind": "death", "note": "forgot to heal"}])
    seg = _plan_clip(c, 0.0, [])
    assert seg.src_in <= 40 - S.PREROLL_MIN and seg.src_in >= 40 - S.PREROLL_MAX
    assert 40 + S.POSTROLL_MIN <= seg.src_out <= 40 + S.POSTROLL_MAX
    assert seg.marks[0]["note"] == "forgot to heal" and not seg.flash_kills


def test_cut_keeps_a_big_hit_before_the_kill():
    c = Clip(path=Path("k.mp4"), type="kill", duration=60.0, kills=[30.0],
             marks=[{"t": 22.0, "kind": "hit", "note": ""}])
    seg = _plan_clip(c, 0.0, [])
    assert seg.src_in <= 22 - S.PREROLL_MIN and seg.src_out >= 30 + S.POSTROLL_MIN


def test_a_fight_is_shown_not_just_the_kill():
    best = _plan_clip(Clip(path=Path("a.mp4"), type="duel", rating=5, duration=60.0, kills=[31.5]), 0.0, [])
    assert 31.5 - best.src_in >= S.FIGHT_LEAD[5]
    start = _plan_clip(Clip(path=Path("b.mp4"), type="duel", duration=60.0, kills=[22.0],
                            marks=[{"t": 12.0, "kind": "start", "note": ""}]), 0.0, [])
    assert 12 - S.PREROLL_MAX <= start.src_in <= 12 - S.PREROLL_MIN
    # a start long before the kill is capped at FIGHT_LEAD, so a lull doesn't eat the movie
    early = _plan_clip(Clip(path=Path("c.mp4"), type="duel", duration=60.0, kills=[50.0],
                            marks=[{"t": 2.0, "kind": "start", "note": ""}]), 0.0, [])
    assert early.src_in >= 50 - S.FIGHT_LEAD[3] - S.PREROLL_MAX


def test_tile_build_up_picks_best_single_kills_and_lands_them_together():
    from pvpcut.plan import _tile_members, _plan_tiles
    clips = [Clip(path=Path(f"c{i}.mp4"), type="kill", rating=r, duration=40.0, kills=[20.0]) for i, r in
             enumerate([3, 4, 4, 5, 4, 5])]
    clips.append(Clip(path=Path("m.mp4"), type="multi", rating=5, duration=40.0, kills=[10.0, 20.0]))
    picked = _tile_members(clips)
    assert [c.path.name for c in picked] == ["c2.mp4", "c3.mp4", "c4.mp4", "c5.mp4"]   # last 4 good/best singles
    seg = _plan_tiles(picked, 100.0, [])
    each = S.TILE_LEAD - S.TILE_CUT_BEFORE + S.TILE_FREEZE
    fire = 4 * each + S.TILE_GRID_HOLD + S.TILE_EXEC_PRE
    assert abs(seg.duration - (fire + S.TILE_EXEC_POST)) < 1e-6
    assert seg.kills == [round(100 + fire, 3)] == seg.shake and len(seg.flash_kills) == 5
    assert _tile_members(clips[:1]) == [] and _tile_members([clips[0], clips[0]]) == []   # 1 clip, or no good one


def test_an_unmarked_fight_keeps_its_end():
    seg = _plan_clip(Clip(path=Path("r.mp4"), type="kill", duration=28.0), 0.0, [])
    assert seg.src_out == 28.0 and seg.src_in == 28.0 - S.DEFAULT_MAX_CLIP
    intro = _plan_clip(Clip(path=Path("i.mp4"), type="intro", duration=30.0), 0.0, [])
    assert intro.src_in == 0.0


def test_moving_transition_borrows_lead_in_and_keeps_kills_on_the_timeline():
    from pvpcut.plan import _cut_styles
    a = _plan_clip(Clip(path=Path("a.mp4"), type="kill", rating=3, duration=40.0, kills=[30.0]), 0.0, [])
    b = _plan_clip(Clip(path=Path("b.mp4"), type="kill", rating=3, duration=40.0, kills=[30.0]), a.duration, [])
    c = _plan_clip(Clip(path=Path("c.mp4"), type="kill", rating=3, duration=40.0, kills=[30.0]),
                   b.start + b.duration, [])
    kill_c, end_c = c.kills[0], c.start + c.duration
    styles = _cut_styles([a, b, c])
    assert styles == ["flash", S.TRANSITIONS[0]]
    assert c.kills[0] == kill_c and abs(c.start + c.duration - end_c) < 1e-6    # same kill time, same end
    assert abs(c.start - (b.start + b.duration - S.TRANS_SECONDS)) < 1e-6        # overlaps b by the blend
