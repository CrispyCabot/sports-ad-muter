import shutil
import time
import wave

import pytest

from admuter.config import MusicConfig
from admuter import music
from admuter.music import MusicPlayer


def add_song(player: MusicPlayer, name: str) -> None:
    def save(path):
        with wave.open(str(path), "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(8000)
            out.writeframes(bytes(8000 * 2 * 60))

    player.upload(name, save)


def test_song_order_survives_new_and_removed_files(tmp_path):
    player = MusicPlayer(MusicConfig(), tmp_path)
    for name in ("b.wav", "a.wav", "c.wav"):
        add_song(player, name)
    assert player.songs() == ["a.wav", "b.wav", "c.wav"]
    player.move("c.wav", 0)
    add_song(player, "d.wav")
    player.remove("a.wav")
    assert player.songs() == ["c.wav", "b.wav", "d.wav"]
    with pytest.raises(ValueError):
        player.upload("notes.txt", lambda path: None)
    with pytest.raises(ValueError):
        player.remove("missing.wav")


@pytest.mark.skipif(shutil.which("mpv") is None, reason="mpv is not installed")
def test_plays_in_order_and_always_pauses_when_the_game_returns(tmp_path, monkeypatch):
    mpv_home = tmp_path / "mpv"
    mpv_home.mkdir()
    (mpv_home / "mpv.conf").write_text("ao=null\n")
    monkeypatch.setenv("MPV_HOME", str(mpv_home))
    (tmp_path / "config.toml").write_text("")
    player = MusicPlayer(MusicConfig(fade_seconds=0), tmp_path)
    for name in ("a.wav", "b.wav", "c.wav"):
        add_song(player, name)
    try:
        assert player.status() == {"player": "songs", "songs": ["a.wav", "b.wav", "c.wav"], "current": None, "playing": False,
                                   "position": None, "duration": None, "volume": 70, "adding": 0, "add_error": ""}

        player.ad_started()
        assert player.status()["current"] == "a.wav" and player.status()["playing"]
        player.play_next("c.wav")
        player.next()
        time.sleep(0.3)
        assert player.songs() == ["a.wav", "c.wav", "b.wav"] and player.status()["current"] == "c.wav"
        player.ad_ended()
        assert not player.status()["playing"]

        player.play("b.wav")
        player.set_volume(40)
        player.ad_started()
        player.ad_ended()
        wait_until(lambda: player.status()["duration"] is not None)
        player.seek(30)
        status = player.status()
        assert (status["songs"], status["current"], status["playing"], status["volume"]) == (["a.wav", "c.wav", "b.wav"], "b.wav", False, 40)
        assert status["position"] == pytest.approx(30, abs=0.5) and status["duration"] == pytest.approx(60)
        player.play()

        player.remove("b.wav")
        time.sleep(0.3)
        assert player.status()["current"] in ("a.wav", "c.wav")
    finally:
        player.close()


def test_songs_are_added_from_a_link(tmp_path, monkeypatch):
    fake = tmp_path / "fake-yt-dlp"
    fake.write_text(
        "#!/bin/sh\n"
        'case "$*" in *bad*) echo "ERROR: Video unavailable" >&2; exit 1;; esac\n'
        'out="$(dirname "$(echo "$@" | sed "s/.* -o \\([^ ]*\\) .*/\\1/")")/Bengals Growl.mp3"\n'
        'echo song > "$out"\n'
        'echo "$out"\n')
    fake.chmod(0o755)
    monkeypatch.setattr(music, "YT_DLP", [str(fake)])
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    player = MusicPlayer(MusicConfig(), data_dir)
    with pytest.raises(ValueError):
        player.add_link("youtube.com/watch")
    player.add_link("https://youtu.be/good")
    wait_until(lambda: player.status()["adding"] == 0)
    assert player.songs() == ["Bengals Growl.mp3"]
    player.add_link("https://youtu.be/bad")
    wait_until(lambda: player.status()["adding"] == 0)
    assert player.status()["add_error"] == "ERROR: Video unavailable"
    assert sorted(p.name for p in data_dir.iterdir()) == ["music"]


def wait_until(done) -> None:
    deadline = time.monotonic() + 10
    while not done():
        assert time.monotonic() < deadline
        time.sleep(0.05)
