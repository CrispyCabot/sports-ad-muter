import pytest

from admuter.cli import main
from admuter.config import StateStore, load_config

EXAMPLE = """# top comment
[detector]
# which sport
sport = "football"
preset = "balanced"

[music]
volume = 70
"""


def test_set_keeps_comments_and_validates(tmp_path):
    (tmp_path / "config.toml").write_text(EXAMPLE)
    main(["--data", str(tmp_path), "config", "set", "music.volume", "55"])
    main(["--data", str(tmp_path), "config", "set", "mute.backend", "broadlink"])
    main(["--data", str(tmp_path), "config", "set", "music.audio_device", "pipewire/bluez_output.speaker"])
    text = (tmp_path / "config.toml").read_text()
    assert "# which sport" in text and "volume = 55" in text
    cfg = load_config(tmp_path)
    assert cfg.music.volume == 55 and cfg.mute.backend == "broadlink" and cfg.music.audio_device == "pipewire/bluez_output.speaker"

    with pytest.raises(SystemExit):
        main(["--data", str(tmp_path), "config", "set", "music.volume", "150"])
    with pytest.raises(SystemExit):
        main(["--data", str(tmp_path), "config", "set", "mute.mode", "loud"])
    with pytest.raises(SystemExit):
        main(["--data", str(tmp_path), "config", "set", "music.nope", "1"])

    main(["--data", str(tmp_path), "config", "reset", "music.volume"])
    assert load_config(tmp_path).music.volume == 70


def test_sport_from_config_clears_phone_choice(tmp_path):
    store = StateStore(tmp_path)
    store.state.preset = "aggressive"
    store.save()
    main(["--data", str(tmp_path), "config", "set", "detector.preset", "conservative"])
    assert StateStore(tmp_path).state.preset == ""
    assert load_config(tmp_path).detector.preset == "conservative"


def test_show_and_get(tmp_path, capsys):
    main(["--data", str(tmp_path), "config", "get", "web.port"])
    assert capsys.readouterr().out.strip() == "8080"
    main(["--data", str(tmp_path), "config"])
    assert "music.volume = 70" in capsys.readouterr().out
