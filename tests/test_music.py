import shutil
import time
import wave

import pytest

from admuter.config import MusicConfig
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
        assert player.status() == {"player": "songs", "songs": ["a.wav", "b.wav", "c.wav"], "current": None, "playing": False, "volume": 70}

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
        assert player.status() == {"player": "songs", "songs": ["a.wav", "c.wav", "b.wav"], "current": "b.wav", "playing": False, "volume": 40}
        player.play()

        player.remove("b.wav")
        time.sleep(0.3)
        assert player.status()["current"] in ("a.wav", "c.wav")
    finally:
        player.close()
