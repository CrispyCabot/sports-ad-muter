import json
import os
import re
import logging
import queue
import shutil
import signal
import subprocess
import threading
import time
from collections import deque
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

from .config import Config, StateStore
from .decider import AD, BUG_RAMP, GAME, LOGO_RAMP, PRESETS, Decider
from .detector import Detector, Signals
from .labels import NETWORK_EVENT, EventLog, network_of
from .learner import OverlayLearner
from .music import MusicPlayer
from .mute import make_muter
from .scorebug import BugLibrary, directed_edges
from .screen import ScreenTracker, draw_corners, order_corners, warp
from .spotify import SpotifyPlayer
from .sports import available_sports, load_sport
from .upload import Uploader
from .version import version

log = logging.getLogger(__name__)

MEMORY_LOG_SECONDS = 600
VIDEO_CHECK_SECONDS = 15
MIN_VIDEO_BYTES = 10_000
AD_BUTTON_HOLD = 10.0
GAME_BUTTON_HOLD = 60.0
LOGO_SUFFIX = "-logo"
RECORDING_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
GAME_SEEN_WINDOW = 60.0
GAME_SEEN_SHARE = 0.5
MIN_FREE_GB_TO_RECORD = 4.0
MIN_FREE_GB_WHILE_RECORDING = 1.0


def resident_mb() -> int:
    pages = int(Path("/proc/self/statm").read_text().split()[1])
    return pages * os.sysconf("SC_PAGE_SIZE") // 2**20


class Actuator:
    """Applies mute and music changes on its own thread so fades never stall the camera loop."""

    def __init__(self, cfg: Config, data_dir: Path, store: StateStore, music: MusicPlayer | SpotifyPlayer):
        self.store = store
        self.muter = make_muter(cfg.mute, data_dir)
        self.music = music
        self.applied = GAME
        self.wanted: queue.Queue[str] = queue.Queue()
        self.mute_failing = False
        self.thread = threading.Thread(target=self._run, daemon=True)

    def start(self) -> None:
        if self.store.state.muted:
            self._set_muted(False)
        self.thread.start()

    def request(self, state: str) -> None:
        self.wanted.put(state)

    def _set_muted(self, muted: bool) -> None:
        try:
            if muted:
                self.muter.mute()
            else:
                self.muter.unmute()
        except Exception:
            log.exception("Mute failed" if muted else "Unmute failed")
            self.mute_failing = True
            return
        self.mute_failing = False
        self.store.state.muted = muted
        self.store.save()

    def _apply(self, state: str) -> None:
        ad = state == AD
        if not ad and self.applied == AD:
            self.music.ad_ended()
        if ad != self.store.state.muted:
            self._set_muted(ad)
        if ad and self.applied != AD:
            self.music.ad_started()
        self.applied = state

    def _run(self) -> None:
        while True:
            state = self.wanted.get()
            while not self.wanted.empty():
                state = self.wanted.get()
            self._apply(state)

    def close(self) -> None:
        if self.applied == AD:
            self.music.ad_ended()
        if self.store.state.muted:
            self._set_muted(False)


class Controller:
    def __init__(self, cfg: Config, data_dir: Path, camera):
        self.cfg = cfg
        self.data_dir = data_dir
        self.camera = camera
        self.store = StateStore(data_dir)
        self.enabled = True
        self.lock = threading.RLock()
        self.stop_event = threading.Event()
        self.power_off_requested = False
        self.recordings_dir = data_dir / "recordings"
        self.recording: dict | None = None
        self.auto_record_armed = cfg.recording.auto_start
        self.looks: deque[tuple[float, bool]] = deque()
        self.uploader = Uploader(data_dir, lambda: self.recording["name"] if self.recording else None)
        self.message = ""
        self.version = version()

        state = self.store.state
        self._load_sport(state.sport or cfg.detector.sport, state.preset or cfg.detector.preset)
        self.tracker = ScreenTracker(cfg.screen.refind_minutes * 60)
        if state.manual_corners:
            self.tracker.pin(np.array(state.manual_corners, dtype=np.float32))
        self.corners = self.tracker.corners
        self.tv_confirmed = False
        self.latest_frame: np.ndarray | None = None
        self.latest_flat: np.ndarray | None = None
        self.latest_signals: Signals | None = None
        self.learning: OverlayLearner | None = None
        self.turn_around_to: bool | None = None
        self.music = SpotifyPlayer(cfg.music, data_dir) if cfg.music.player == "spotify" else MusicPlayer(cfg.music, data_dir)
        self.actuator = Actuator(cfg, data_dir, self.store, self.music)

    def _load_sport(self, sport_key: str, preset: str) -> None:
        self.sport = load_sport(sport_key, self.data_dir)
        self.library = BugLibrary(self.data_dir / "scorebugs" / sport_key)
        self.detector = Detector(self.sport, self.library)
        self.decider = Decider(self.sport, preset)

    def run(self) -> None:
        self.camera.start(self.store.state.upside_down)
        self.actuator.start()
        self.uploader.start()
        period = 1.0 / self.cfg.camera.process_fps
        memory_logged = float("-inf")
        try:
            while not self.stop_event.is_set():
                started = time.monotonic()
                if started - memory_logged >= MEMORY_LOG_SECONDS:
                    log.info("Memory in use: %d MB", resident_mb())
                    memory_logged = started
                if self.turn_around_to is not None:
                    self._turn_around()
                try:
                    self.step(self.camera.capture(), started)
                except Exception:
                    log.exception("Frame step failed")
                time.sleep(max(0.0, period - (time.monotonic() - started)))
        finally:
            if self.recording:
                self.stop_recording()
            self.actuator.close()
            self.music.close()
            self.camera.stop()

    def step(self, frame: np.ndarray, now: float) -> None:
        with self.lock:
            self.latest_frame = frame
            self.corners = self.tracker.update(frame, now)
            if self.corners is None and self.tracker.looked:
                self.message = "Looking for the TV. Make sure the game is on, or set the corners by hand."
            if self.corners is None:
                self._auto_record(False, now)
                return
            flat = warp(frame, self.corners)
            self.latest_flat = flat
            self._learn_step(flat, now)
            signals = self.detector.analyze(flat, now)
            self.latest_signals = signals
            self.detector.logos.save()
            previous = self.decider.state
            state = self.decider.update(signals)
            self.actuator.request(state if self.enabled else GAME)
            if state != previous:
                log.info("%s -> %s (%s) %s", previous, state, self.decider.reason, asdict(signals))
                self._mark(state)
            self._auto_record(signals.bug_score > BUG_RAMP[0] or signals.logo_score > LOGO_RAMP[0], now)

    def _mark(self, state: str) -> None:
        if self.recording:
            self.recording["events"].add(time.monotonic() - self.recording["started"], "ad_start" if state == AD else "game_back")

    def _auto_record(self, overlay_seen: bool, now: float) -> None:
        self.looks.append((now, overlay_seen))
        while self.looks[0][0] < now - GAME_SEEN_WINDOW:
            self.looks.popleft()
        if self.recording:
            if self._free_gb() < MIN_FREE_GB_WHILE_RECORDING:
                name = self.recording["name"]
                self.stop_recording()
                self.message = f"Stopped recording '{name}' because less than {MIN_FREE_GB_WHILE_RECORDING:g} GB is free."
            return
        watched_long_enough = now - self.looks[0][0] >= GAME_SEEN_WINDOW * 0.9
        game_on = watched_long_enough and self._bug_share() >= GAME_SEEN_SHARE
        if self.auto_record_armed and self.enabled and game_on and self._free_gb() >= MIN_FREE_GB_TO_RECORD:
            self.start_recording()

    def _bug_share(self) -> float:
        return sum(seen for _, seen in self.looks) / len(self.looks) if self.looks else 0.0

    def _learn_step(self, flat: np.ndarray, now: float) -> None:
        if not self.learning:
            return
        if not self.learning.add(flat, now):
            return
        overlays = self.learning.overlays
        if not overlays:
            self.message = "Could not find a score bug. Try again while the game is on with the score showing."
        else:
            names = " and ".join(f"'{self.library.add(overlay)}'" for overlay in overlays)
            self.message = f"Learned {names}."
        self.learning = None

    def status(self) -> dict:
        with self.lock:
            s = self.latest_signals
            finding = self.tracker.find_progress()
            recording = None
            if self.recording:
                recording = {
                    "name": self.recording["name"],
                    "seconds": round(time.monotonic() - self.recording["started"], 1),
                    "problem": self._recording_problem(),
                }
            return {
                "enabled": self.enabled,
                "upside_down": self.store.state.upside_down if self.turn_around_to is None else self.turn_around_to,
                "state": self.decider.state,
                "reason": self.decider.reason,
                "sport": self.sport.key,
                "sports": [{"key": k, "name": v.name} for k, v in sorted(available_sports(self.data_dir).items())],
                "preset": self.decider.preset_name,
                "presets": list(PRESETS),
                "tv_check": {
                    "confirmed": self.tv_confirmed,
                    "finding": None if finding is None else round(finding, 2),
                    "camera_ready": self.latest_frame is not None,
                    "looked": self.tracker.looked,
                },
                "mute_problem": self.actuator.mute_failing,
                "screen": "manual" if self.store.state.manual_corners else ("found" if self.corners is not None else "not found"),
                "signals": asdict(s) if s else None,
                "evidence": [asdict(f) for f in self.decider.factors(s)] if s else [],
                "game_level": round(self.decider.level, 2),
                "group_overlays": [{"name": t.name, "match": round(score, 2)} for t, score in self.detector.group_scores()]
                                  + [logo | {"match": round(s.logo_score, 2)} for logo in self._logo_details()
                                     if logo["name"] == f"{self.detector.groups.group}{LOGO_SUFFIX}"],
                "decision": self.decider.explain(s, time.monotonic()) if s else "",
                "score_bugs": [t.name for t in self.library.templates],
                "score_bug_details": [{"name": t.name, "ad_matches": t.ad_matches} for t in self.library.templates]
                                     + self._logo_details(),
                "score_bug_group": self.detector.groups.group,
                "field_learned": self.detector.field.learned,
                "learning": None if not self.learning else self.learning.seconds_left(time.monotonic()),
                "recording": recording,
                "auto_record": self.cfg.recording.auto_start,
                "auto_record_armed": self.auto_record_armed,
                "score_bug_share": round(self._bug_share(), 2),
                "upload": self.uploader.status(),
                "recordings": self.list_recordings(),
                "free_gb": round(self._free_gb(), 1),
                "music": self.music.status(),
                "message": self.message,
                "version": self.version,
            }

    def _logo_details(self) -> list[dict]:
        return [{"name": f"{group}{LOGO_SUFFIX}", "ad_matches": known.ad_matches, "logo": True, "ignored": not known.counts}
                for group, known in self.detector.logos.groups.items()]

    def _free_gb(self) -> float:
        return shutil.disk_usage(self.data_dir if self.data_dir.exists() else Path.home()).free / 1e9

    def set_enabled(self, enabled: bool) -> None:
        with self.lock:
            self.enabled = enabled
            if not enabled:
                self.actuator.request(GAME)
            elif not self.recording:
                self.auto_record_armed = self.cfg.recording.auto_start

    def set_preset(self, preset: str) -> None:
        with self.lock:
            self.decider.set_preset(preset)
            self.store.state.preset = preset
            self.store.save()

    def set_sport(self, sport_key: str) -> None:
        with self.lock:
            self._load_sport(sport_key, self.decider.preset_name)
            self.store.state.sport = sport_key
            self.store.save()
            self.actuator.request(GAME)

    def override(self, label: str) -> None:
        with self.lock:
            now = time.monotonic()
            previous = self.decider.state
            if label == "ad":
                self.decider.force(AD, now, AD_BUTTON_HOLD)
                self._note_bugs_during_ad()
            elif label == "game":
                self.decider.force(GAME, now, GAME_BUTTON_HOLD)
            else:
                raise ValueError("label must be 'ad' or 'game'")
            self.actuator.request(self.decider.state if self.enabled else GAME)
            if self.decider.state != previous:
                self._mark(self.decider.state)
            self._save_example(label)

    def _note_bugs_during_ad(self) -> None:
        if self.latest_flat is None:
            return
        edges = directed_edges(self.latest_flat)
        hits = self.library.note_ad(edges)
        logo = self.detector.logos.note_ad(edges)
        if logo:
            self.message = f"The corner logo of '{logo}' still shows during this ad. If that happens again, it no longer counts."
        if hits:
            self.message = (
                f"Score bug '{hits[0]}' still matches during this ad, so it may be something else on screen. "
                "If this keeps happening, delete it in Settings."
            )

    def delete_bug(self, name: str) -> None:
        with self.lock:
            group = name.removesuffix(LOGO_SUFFIX)
            if name != group:
                self.detector.logos.remove(group)
                self.message = f"Deleted the corner logo of '{group}'. It's learned again during the next game."
                return
            self.library.remove(name)
            self.message = f"Deleted score bug '{name}'."

    def bug_preview(self, name: str) -> bytes | None:
        group = name.removesuffix(LOGO_SUFFIX)
        if name != group and group in self.detector.logos.groups:
            return cv2.imencode(".png", self.detector.logos.groups[group].preview())[1].tobytes()
        path = self.library.folder / f"{name}.png"
        if name not in {t.name for t in self.library.templates} or not path.exists():
            return None
        return path.read_bytes()

    def _save_example(self, label: str) -> None:
        if self.latest_flat is None:
            return
        folder = self.data_dir / "examples" / label
        folder.mkdir(parents=True, exist_ok=True)
        stem = datetime.now().strftime("%Y%m%d-%H%M%S")
        cv2.imwrite(str(folder / f"{stem}.jpg"), self.latest_flat)
        if self.latest_signals:
            (folder / f"{stem}.json").write_text(json.dumps(asdict(self.latest_signals)))

    def set_corners(self, points: list | None) -> None:
        with self.lock:
            if points is None:
                self.store.state.manual_corners = None
                self.corners = None
                self.tracker.reset()
                self.tv_confirmed = False
                self.message = "Finding the TV automatically."
            else:
                corners = order_corners(np.array(points, dtype=np.float32))
                self.store.state.manual_corners = corners.tolist()
                self.tracker.pin(corners)
                self.corners = corners
                self.tv_confirmed = True
                self.message = "TV corners saved."
            self.store.save()

    def confirm_corners(self) -> None:
        with self.lock:
            if self.corners is None or self.tracker.find_progress() is not None:
                raise ValueError("Wait until it has finished looking for the TV.")
            self.set_corners(self.corners.tolist())

    def check_tv(self) -> None:
        with self.lock:
            self.tv_confirmed = False

    def set_upside_down(self, upside_down: bool) -> None:
        with self.lock:
            if self.recording:
                raise ValueError("Stop the recording before turning the camera picture around.")
            if upside_down != self.store.state.upside_down:
                self.turn_around_to = upside_down

    def _turn_around(self) -> None:
        with self.lock:
            upside_down, self.turn_around_to = self.turn_around_to, None
            self.camera.turn_around(upside_down)
            self.store.state.upside_down = upside_down
            self.learning = None
            if self.store.state.manual_corners:
                size = np.array([self.cfg.camera.width, self.cfg.camera.height], dtype=np.float32)
                corners = order_corners(size - np.array(self.store.state.manual_corners, dtype=np.float32))
                self.store.state.manual_corners = corners.tolist()
                self.tracker.pin(corners)
            else:
                self.tracker.reset()
            self.corners = self.tracker.corners
            self.tv_confirmed = False
            self.store.save()
            self.message = "Camera picture turned upside down." if upside_down else "Camera picture turned right side up."

    def start_learning(self, name: str) -> None:
        with self.lock:
            if self.corners is None:
                raise RuntimeError("The TV hasn't been found yet")
            self.learning = OverlayLearner(name or "scorebug")
            self.message = "Learning the score bug. Keep the game on for 2 minutes."

    def reset_detection(self) -> None:
        with self.lock:
            self.detector.reset()
            self.message = "Reset. Working out the field color and score bug again."

    def cancel_learning(self) -> None:
        with self.lock:
            if not self.learning:
                raise RuntimeError("Not learning a score bug")
            self.learning = None
            self.message = "Stopped learning. Nothing was saved."

    def start_recording(self) -> None:
        with self.lock:
            if self.recording:
                raise RuntimeError(f"Already recording '{self.recording['name']}'")
            name = datetime.now().strftime("clip-%Y%m%d-%H%M")
            if list(self.recordings_dir.glob(f"{name}.*")):
                name = datetime.now().strftime("clip-%Y%m%d-%H%M%S")
            path = self.recordings_dir / f"{name}.mkv"
            self.camera.start_recording(path)
            self.recording = {
                "name": name,
                "path": path,
                "started": time.monotonic(),
                "events": EventLog(path.with_suffix(".labels.csv")),
            }
            self.auto_record_armed = False
            if self.decider.state == AD:
                self._mark(AD)
            self.message = f"Recording '{name}'."
            log.info("Recording to %s", path)

    def stop_recording(self) -> None:
        with self.lock:
            if not self.recording:
                raise RuntimeError("Not recording")
            problem = self._recording_problem(saving=True)
            network = network_of(self.detector.groups.group or "")
            if network:
                self.recording["events"].add(0, f"{NETWORK_EVENT}{network}")
            self.camera.stop_recording()
            path, name = self.recording["path"], self.recording["name"]
            self.recording = None
            if path.exists() and path.stat().st_size > MIN_VIDEO_BYTES:
                self.message = f"Saved recording '{name}'."
                log.info("Stopped recording %s", name)
                self.uploader.upload_soon()
                return
            path.with_suffix(".labels.csv").unlink(missing_ok=True)
            path.unlink(missing_ok=True)
            self.message = f"The video for '{name}' didn't save, so its ad break marks were removed too. {problem or ''}".strip()
            log.error("Recording %s saved no video: %s", name, problem)

    def _recording_problem(self, saving: bool = False) -> str | None:
        if not self.recording:
            return None
        problem = getattr(self.camera, "recording_problem", lambda: None)()
        if problem:
            return problem
        path = self.recording["path"]
        if (saving or time.monotonic() - self.recording["started"] > VIDEO_CHECK_SECONDS) and not (path.exists() and path.stat().st_size > MIN_VIDEO_BYTES):
            return "No video has been written yet."
        return None

    def delete_recording(self, name: str) -> None:
        with self.lock:
            if self.recording and self.recording["name"] == name:
                raise RuntimeError("Stop this recording before deleting it")
            if self.uploader.uploading == name:
                raise RuntimeError("This recording is uploading now")
            if not RECORDING_NAME.match(name) or not list(self.recordings_dir.glob(f"{name}.*")):
                raise ValueError(f"No recording named '{name}'")
            for path in self.recordings_dir.glob(f"{name}.*"):
                path.unlink()
            self.message = f"Deleted recording '{name}'."

    def list_recordings(self) -> list[dict]:
        if not self.recordings_dir.is_dir():
            return []
        items = []
        for video in sorted(self.recordings_dir.glob("*.mkv"), key=lambda p: p.stat().st_mtime, reverse=True):
            labels = video.with_suffix(".labels.csv")
            breaks = sum(1 for line in labels.read_text().splitlines() if line.endswith(",ad_start")) if labels.exists() else 0
            items.append({
                "name": video.stem,
                "size_mb": round(video.stat().st_size / 1e6),
                "saved": datetime.fromtimestamp(video.stat().st_mtime).strftime("%b %d %I:%M %p"),
                "ad_breaks": breaks,
                "recording": bool(self.recording and self.recording["name"] == video.stem),
            })
        return items

    def jpeg(self, which: str) -> bytes | None:
        with self.lock:
            if which == "camera" and self.latest_frame is not None:
                image = draw_corners(self.latest_frame, self.corners)
            elif which == "flat" and self.latest_flat is not None:
                image = self.latest_flat
            elif which == "field" and self.latest_flat is not None:
                image = self.detector.field_view(self.latest_flat)
            else:
                return None
        ok, buffer = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 80])
        return buffer.tobytes() if ok else None

    def stop(self) -> None:
        self.stop_event.set()

    def power_off(self) -> None:
        log.info("Turning the Pi off from the phone page")
        self.power_off_requested = True
        self.stop()


def serve(controller: Controller, port: int) -> None:
    from .web import create_app

    app = create_app(controller)
    threading.Thread(target=lambda: app.run(host="0.0.0.0", port=port, threaded=True), daemon=True).start()
    signal.signal(signal.SIGTERM, lambda *_: controller.stop())
    try:
        controller.run()
    except KeyboardInterrupt:
        controller.stop()
    if controller.power_off_requested:
        controller.uploader.upload_now()
        subprocess.run(["sudo", "-n", "/usr/bin/systemctl", "poweroff"], check=False)
