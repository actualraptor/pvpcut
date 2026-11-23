from pathlib import Path
import pytest
from pvpcut.naming import parse, build_name, parse_time_input


def p(name):
    return parse(Path(name))


def test_simple_words():
    c = p("kill best 14s slowmo vs rogue.mp4")
    assert c.type == "kill" and c.rating == 5 and c.kills == [14.0]
    assert "slowmo" in c.tags and c.versus == "vs Rogue" and not c.warnings


def test_minutes_and_two_word_class_and_order():
    c = p("02 group finale good 8s 10.5s 1m05s vs death knight 1v3.mp4")
    assert c.order == 2 and c.type == "group" and c.is_finale and c.rating == 4
    assert c.kills == [8.0, 10.5, 65.0]
    assert c.versus == "vs Death Knight" and c.matchup == "1 vs 3"


def test_old_style_still_works():
    c = p("03_group_r5_finale_1v4_bw_@0.5_@1m03.5_huge-fight.mp4")
    assert c.order == 3 and c.type == "group" and c.rating == 5 and c.is_finale
    assert c.kills == [0.5, 63.5] and "bw" in c.tags and c.matchup == "1 vs 4"


def test_aliases():
    c = p("broll mute.mp4")
    assert c.type == "travel" and "mute" in c.tags


def test_notes_and_warnings():
    c = p("my cool clip.mp4")
    assert c.type == "kill" and c.warnings and c.notes == ["my", "cool", "clip"]
    c = p("kill 14sec.mp4")
    assert any("kill time" in w for w in c.warnings)


@pytest.mark.parametrize("kw", [
    dict(type_="kill", kills=[14.0], rating=5, effects=["slowmo"], versus="Rogue"),
    dict(type_="group", kills=[8.0, 65.5], rating=4, effects=["freeze", "bw"], matchup="1 vs 3", order=2,
         note="tarren mill"),
    dict(type_="duel", kills=[22.0], rating=1, versus="Death Knight"),
    dict(type_="intro"),
])
def test_build_name_round_trip(kw):
    name = build_name(**kw)
    c = p(name + ".mp4")
    assert c.type == kw["type_"] and c.kills == sorted(kw.get("kills", []))
    assert c.rating == {1: 1, 3: 3, 4: 4, 5: 5}[kw.get("rating", 3)]
    assert set(kw.get("effects", [])) <= c.tags
    if kw.get("versus"):
        assert c.versus == "vs " + kw["versus"]
    if kw.get("matchup"):
        assert c.matchup == kw["matchup"]
    assert not c.warnings


def test_time_input():
    assert parse_time_input("14 22.5 1:05 1m10s 75s") == [14, 22.5, 65, 70, 75]
    with pytest.raises(ValueError):
        parse_time_input("soon")
