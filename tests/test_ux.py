import json, threading, urllib.request
from pathlib import Path

from pvpcut.naming import parse_against, save_name, scan_folder
from pvpcut.plan import song_title
from pvpcut.cli import add_files


def _project(tmp_path):
    (tmp_path / "clips").mkdir()
    (tmp_path / "music").mkdir()
    clip = tmp_path / "clips" / "2026-11-20 19-44-03.mp4"
    clip.write_bytes(b"0123456789")
    return clip


def test_saved_name_wins_and_file_is_untouched(tmp_path):
    clip = _project(tmp_path)
    assert not scan_folder(tmp_path / "clips")[0].typed
    save_name(clip, "kill best 14s slowmo vs rogue")
    c = scan_folder(tmp_path / "clips")[0]
    assert c.path == clip and clip.read_bytes() == b"0123456789"
    assert c.type == "kill" and c.rating == 5 and c.kills == [14.0] and c.versus == "vs Rogue"


def test_against():
    assert parse_against("1v3") == (None, "1 vs 3")
    assert parse_against("death knight") == ("Death Knight", None)
    assert parse_against("vs rogue") == ("Rogue", None)
    assert parse_against("") == (None, None)


def test_song_title():
    assert song_title("01 Dark_Tranquillity-Lethe (Official Video)") == "Dark Tranquillity - Lethe"
    assert song_title("02 In Flames - Cloud Connected [HD]") == "In Flames - Cloud Connected"
    assert song_title("AC-DC - Thunderstruck") == "AC-DC - Thunderstruck"
    assert song_title("DARK TRANQUILLITY - Monochromatic Stains (OFFICIAL VIDEO) - Century Media Records") ==         "DARK TRANQUILLITY - Monochromatic Stains"
    assert song_title("Video Killed the Radio Star (Live)") == "Video Killed the Radio Star (Live)"


def test_add_files_copies_and_never_overwrites(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "a.mp4").write_bytes(b"new")
    (src / "song.mp3").write_bytes(b"s")
    (src / "notes.txt").write_text("x")
    proj = tmp_path / "proj"
    (proj / "clips").mkdir(parents=True)
    (proj / "clips" / "a.mp4").write_bytes(b"old")
    assert add_files(proj, [str(src)]) == (0, 1)
    assert (proj / "clips" / "a.mp4").read_bytes() == b"old"
    assert (src / "a.mp4").exists() and (proj / "music" / "song.mp3").exists()


def test_app_server(tmp_path, monkeypatch):
    from pvpcut import app, cli
    monkeypatch.setattr(app, "PROJECTS", tmp_path / "movies")
    monkeypatch.setattr(cli, "LAST", tmp_path / "last")
    st = app.State(None)
    srv = app.ThreadingHTTPServer(("127.0.0.1", 0), app.make_handler(st))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"

    def post(path, body=b"{}", raw=False):
        req = urllib.request.Request(base + path, body if raw else json.dumps(body).encode(), method="POST")
        return json.loads(urllib.request.urlopen(req).read())

    try:
        assert b"pvpcut" in urllib.request.urlopen(base + "/").read()
        assert json.loads(urllib.request.urlopen(base + "/api/state").read())["project"] is None
        post("/api/project/new", {"name": "Lethe: Part II"})          # colon isn't allowed in Windows folder names
        assert st.project == tmp_path / "movies" / "Lethe Part II" and (st.project / "clips").is_dir()
        assert post("/api/upload/fight%201.mp4", b"0123456789", raw=True)["kind"] == "clips"
        assert post("/api/upload/fight%201.mp4", b"other", raw=True)["skipped"]
        assert (st.project / "clips" / "fight 1.mp4").read_bytes() == b"0123456789"   # never overwritten
        assert post("/api/upload/fight%20copy.mp4", b"0123456789", raw=True)["sameAs"] == "fight 1.mp4"
        assert post("/api/upload/fight%201-720p.mp4", b"012345678", raw=True)["kind"] == "clips"
        clips = json.loads(urllib.request.urlopen(base + "/api/state").read())["project"]["clips"]
        by = {c["file"]: c for c in clips}
        assert set(by) == {"fight 1.mp4", "fight 1-720p.mp4"} and by["fight 1.mp4"]["alike"] is None
        assert by["fight 1-720p.mp4"]["alike"] == "fight 1.mp4" and by["fight 1-720p.mp4"]["copyOf"] is None
        gone = post("/api/remove", {"kind": "clips", "file": "fight 1-720p.mp4"})["removedAs"]
        assert not (st.project / "clips" / "fight 1-720p.mp4").exists()
        assert (st.project / "removed" / "clips" / gone).read_bytes() == b"012345678"     # moved, not deleted
        post("/api/restore", {"kind": "clips", "file": "fight 1-720p.mp4", "removedAs": gone})
        assert (st.project / "clips" / "fight 1-720p.mp4").exists()
        post("/api/remove", {"kind": "clips", "file": "fight 1-720p.mp4"})
        assert post("/api/upload/01%20Band-Song.mp3", b"m", raw=True)["kind"] == "music"
        try:
            post("/api/upload/notes.txt", b"x", raw=True)
            assert False
        except urllib.error.HTTPError as e:
            assert e.code == 415
        r = urllib.request.urlopen(urllib.request.Request(base + "/video/fight%201.mp4", headers={"Range": "bytes=2-4"}))
        assert r.status == 206 and r.read() == b"234"
        j = post("/api/save", {"file": "fight 1.mp4", "type": "duel", "kills": [22.5, 3], "rating": 4,
                               "tags": ["freeze"], "against": "1v2"})
        assert j["name"] == "duel good 3s 22.5s freeze 1v2" and j["typed"]
        j = post("/api/save", {"file": "fight 1.mp4", "type": "funny", "rating": 3, "marks": [
            {"t": 8, "kind": "hit", "note": "pyro crit"}, {"t": 3, "kind": "kill", "note": "first blood"},
            {"t": 12.5, "kind": "death", "note": "forgot to heal"}]})
        assert j["name"] == "funny 3s" and [m["kind"] for m in j["marks"]] == ["kill", "hit", "death"]
        assert j["marks"][2]["note"] == "forgot to heal" and j["marks"][0]["note"] == "first blood"
        saved = json.loads((st.project / "clip_names.json").read_text(encoding="utf-8"))["fight 1.mp4"]
        assert saved["name"] == "funny 3s" and len(saved["marks"]) == 3
        post("/api/movie", {"fields": {"name": "Lethe", "spec": "Elemental Shaman", "levels": "40-50", "part": "II",
                                       "faction": "alliance"}})
        movie = json.loads((st.project / "movie.json").read_text())
        assert movie["tagline"] == "Level 40-50  -  Part II" and movie["faction_cry"] == "FOR THE ALLIANCE!"
        state = json.loads(urllib.request.urlopen(base + "/api/state").read())["project"]
        assert state["songs"] == [{"file": "01 Band-Song.mp3", "title": "Band - Song", "copyOf": None}]
        assert state["movie"]["spec"] == "Elemental Shaman" and state["clips"][0]["typed"]
        try:
            urllib.request.urlopen(base + "/video/..%2F..%2Flast")
            assert False, "should be 404"
        except urllib.error.HTTPError as e:
            assert e.code == 404
    finally:
        srv.shutdown()


def test_found_kills_cleared_when_checked(tmp_path):
    from pvpcut import marker, media
    (tmp_path / "clips").mkdir()
    (tmp_path / "clips" / "fight.mp4").write_bytes(b"x")
    media._write_found(tmp_path, {"fight.mp4": [12.5, 19.0], "other.mp4": []})
    assert media.read_found(tmp_path)["fight.mp4"] == [12.5, 19.0]
    got = marker.save(tmp_path / "clips", {"file": "fight.mp4", "type": "kill", "rating": 3,
                                           "marks": [{"t": 12.5, "kind": "kill", "note": "suggested, check it"}]})
    assert got["kills"] == [12.5] and all(m["note"] == "" for m in got["marks"])   # saving = checked
    assert media.read_found(tmp_path) == {"other.mp4": []}
