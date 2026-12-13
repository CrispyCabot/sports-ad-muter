import asyncio
import ipaddress
import logging
import threading
import time
from pathlib import Path

from .config import MuteConfig

log = logging.getLogger(__name__)

SERVICE = "_androidtvremote2._tcp.local."
CLIENT_NAME = "Ad muter"
CONFIRM_SECONDS = 3.0


def cert_paths(data_dir: Path) -> tuple[str, str]:
    return str(data_dir / "googletv-cert.pem"), str(data_dir / "googletv-key.pem")


def find_tvs(seconds: float = 3.0) -> dict[str, str]:
    from zeroconf import ServiceBrowser, Zeroconf

    zc = Zeroconf()
    names: set[str] = set()
    browser = ServiceBrowser(zc, SERVICE, handlers=[lambda zeroconf, service_type, name, state_change: names.add(name)])
    time.sleep(seconds)
    browser.cancel()
    tvs = {}
    for name in names:
        info = zc.get_service_info(SERVICE, name)
        tvs[name.removesuffix("." + SERVICE)] = info.parsed_addresses()[0]
    zc.close()
    return tvs


def resolve_host(host: str) -> str:
    try:
        ipaddress.ip_address(host)
        return host
    except ValueError:
        pass
    tvs = find_tvs()
    if host:
        if host not in tvs:
            raise RuntimeError(f"No Google TV named {host} found. Is it on and on the same Wi-Fi as the Pi?")
        return tvs[host]
    if not tvs:
        raise RuntimeError("No Google TV found on the network. Is the TV on and on the same Wi-Fi as the Pi?")
    if len(tvs) > 1:
        raise RuntimeError(f"Found more than one Google TV ({', '.join(tvs)}). Pick one with: admuter config set mute.host \"<name>\"")
    return next(iter(tvs.values()))


async def resolve_host_off_loop(host: str) -> str:
    return await asyncio.get_running_loop().run_in_executor(None, resolve_host, host)


async def pair(host: str, data_dir: Path) -> None:
    from androidtvremote2 import AndroidTVRemote, InvalidAuth

    data_dir.mkdir(parents=True, exist_ok=True)
    remote = AndroidTVRemote(CLIENT_NAME, *cert_paths(data_dir), await resolve_host_off_loop(host))
    await remote.async_generate_cert_if_missing()
    await remote.async_start_pairing()
    code = await asyncio.get_running_loop().run_in_executor(None, input, "Type the code shown on the TV: ")
    try:
        await remote.async_finish_pairing(code.strip())
    except InvalidAuth:
        raise RuntimeError("That code didn't match. Run admuter tv pair again for a new one.") from None


class GoogleTvMuter:
    def __init__(self, cfg: MuteConfig, data_dir: Path):
        self.cfg = cfg
        self.certfile, self.keyfile = cert_paths(data_dir)
        if not Path(self.certfile).exists():
            raise RuntimeError("The Pi isn't paired with the TV yet. Run: admuter tv pair")
        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self.loop.run_forever, daemon=True).start()
        self.remote = None

    def mute(self) -> None:
        self._run(self._set_muted(True))

    def unmute(self) -> None:
        self._run(self._set_muted(False))

    def _run(self, coroutine) -> None:
        asyncio.run_coroutine_threadsafe(coroutine, self.loop).result()

    async def _connect(self) -> None:
        from androidtvremote2 import AndroidTVRemote

        remote = AndroidTVRemote(CLIENT_NAME, self.certfile, self.keyfile, await resolve_host_off_loop(self.cfg.host))
        await remote.async_connect()
        remote.keep_reconnecting(lambda: log.error("The TV no longer accepts the Pi. Pair again with: admuter tv pair"))
        self.remote = remote

    async def _muted(self) -> bool:
        deadline = time.monotonic() + CONFIRM_SECONDS
        while self.remote.volume_info is None:
            if time.monotonic() > deadline:
                raise TimeoutError("The TV didn't report its volume. Is it on?")
            await asyncio.sleep(0.05)
        return self.remote.volume_info["muted"]

    async def _set_muted(self, muted: bool) -> None:
        if self.remote is None:
            await self._connect()
        if await self._muted() == muted:
            return
        self.remote.send_key_command("VOLUME_MUTE")
        deadline = time.monotonic() + CONFIRM_SECONDS
        while await self._muted() != muted:
            if time.monotonic() > deadline:
                raise TimeoutError("The TV didn't change its mute after the Pi pressed mute")
            await asyncio.sleep(0.05)
