import asyncio

import androidtvremote2
import pytest

from admuter import googletv
from admuter.config import MuteConfig
from admuter.mute import make_muter


class FakeTv:
    instances: list["FakeTv"] = []
    obeys = True
    pairing_code = "ABC123"

    def __init__(self, client_name, certfile, keyfile, host):
        self.host = host
        self.certfile = certfile
        self.volume_info = None
        self.presses = 0
        FakeTv.instances.append(self)

    async def async_connect(self):
        asyncio.get_running_loop().call_later(0.05, self._report, False)

    def keep_reconnecting(self, invalid_auth_callback):
        pass

    def send_key_command(self, key):
        assert key == "VOLUME_MUTE"
        self.presses += 1
        if FakeTv.obeys:
            asyncio.get_running_loop().call_later(0.05, self._report, not self.volume_info["muted"])

    def _report(self, muted):
        self.volume_info = {"level": 20, "max": 100, "muted": muted}

    async def async_generate_cert_if_missing(self):
        with open(self.certfile, "w") as f:
            f.write("cert")

    async def async_start_pairing(self):
        pass

    async def async_finish_pairing(self, code):
        if code != FakeTv.pairing_code:
            raise androidtvremote2.InvalidAuth("wrong code")


@pytest.fixture
def fake_tv(monkeypatch, tmp_path):
    FakeTv.instances = []
    FakeTv.obeys = True
    monkeypatch.setattr(androidtvremote2, "AndroidTVRemote", FakeTv)
    monkeypatch.setattr(googletv, "CONFIRM_SECONDS", 0.5)
    (tmp_path / "googletv-cert.pem").write_text("cert")
    return tmp_path


def test_presses_mute_only_when_the_tv_is_not_already_there(fake_tv):
    muter = make_muter(MuteConfig(backend="googletv", host="10.0.0.5"), fake_tv)
    muter.mute()
    muter.mute()
    tv = FakeTv.instances[0]
    assert tv.host == "10.0.0.5"
    assert tv.presses == 1
    assert tv.volume_info["muted"]
    muter.unmute()
    muter.unmute()
    assert tv.presses == 2
    assert not tv.volume_info["muted"]
    assert len(FakeTv.instances) == 1


def test_a_tv_that_ignores_the_press_is_an_error(fake_tv):
    FakeTv.obeys = False
    muter = make_muter(MuteConfig(backend="googletv", host="10.0.0.5"), fake_tv)
    with pytest.raises(TimeoutError):
        muter.mute()


def test_needs_pairing_first(tmp_path):
    with pytest.raises(RuntimeError, match="tv pair"):
        make_muter(MuteConfig(backend="googletv"), tmp_path)


def test_host_is_an_address_a_tv_name_or_the_only_tv_found(monkeypatch):
    monkeypatch.setattr(googletv, "find_tvs", lambda: {"Living Room TV": "10.0.0.9"})
    assert googletv.resolve_host("") == "10.0.0.9"
    assert googletv.resolve_host("Living Room TV") == "10.0.0.9"
    assert googletv.resolve_host("10.0.0.5") == "10.0.0.5"
    with pytest.raises(RuntimeError, match="named Den TV"):
        googletv.resolve_host("Den TV")
    monkeypatch.setattr(googletv, "find_tvs", lambda: {})
    with pytest.raises(RuntimeError, match="No Google TV"):
        googletv.resolve_host("")
    monkeypatch.setattr(googletv, "find_tvs", lambda: {"Den": "10.0.0.9", "Bedroom": "10.0.0.10"})
    with pytest.raises(RuntimeError, match="more than one"):
        googletv.resolve_host("")
    assert googletv.resolve_host("Bedroom") == "10.0.0.10"


def test_discovery_runs_off_the_event_loop(monkeypatch, tmp_path):
    def find_tvs():
        with pytest.raises(RuntimeError):
            asyncio.get_running_loop()
        return {"Living Room TV": "10.0.0.9"}

    monkeypatch.setattr(googletv, "find_tvs", find_tvs)
    monkeypatch.setattr(androidtvremote2, "AndroidTVRemote", FakeTv)
    monkeypatch.setattr("builtins.input", lambda prompt: "ABC123")
    FakeTv.instances = []
    asyncio.run(googletv.pair("", tmp_path))
    assert FakeTv.instances[0].host == "10.0.0.9"


def test_pair_saves_a_certificate_and_rejects_a_wrong_code(monkeypatch, tmp_path):
    monkeypatch.setattr(androidtvremote2, "AndroidTVRemote", FakeTv)
    monkeypatch.setattr("builtins.input", lambda prompt: " ABC123 ")
    asyncio.run(googletv.pair("10.0.0.5", tmp_path / "data"))
    assert (tmp_path / "data" / "googletv-cert.pem").exists()
    monkeypatch.setattr("builtins.input", lambda prompt: "ZZZ999")
    with pytest.raises(RuntimeError, match="didn't match"):
        asyncio.run(googletv.pair("10.0.0.5", tmp_path / "data"))
