from pathlib import Path
from pvpcut.naming import parse


def p(name):
    return parse(Path(name))


def test_full_name():
    c = p("03_group_r5_finale_1v4_bw_@0.5_@1m03.5_huge-fight.mp4")
    assert c.order == 3 and c.type == "group" and c.rating == 5
    assert c.is_finale and "bw" in c.tags
    assert c.kills == [0.5, 63.5]
    assert c.matchup == "1 vs 4" and c.notes == ["huge-fight"]


def test_versus_and_default_rating():
    c = p("duel_vs-death-knight_@22.mp4")
    assert c.type == "duel" and c.rating == 3 and c.versus == "vs Death Knight"


def test_missing_type_warns():
    c = p("my_cool_clip.mp4")
    assert c.type == "kill" and c.warnings


def test_bad_kill_time_warns():
    c = p("kill_@abc.mp4")
    assert c.kills == [] and any("kill time" in w for w in c.warnings)
