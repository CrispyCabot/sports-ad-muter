import argparse
import asyncio
import logging
import sys
import time
from pathlib import Path

from .config import DEFAULT_DATA_DIR, StateStore, load_config
from .decider import PRESETS
from .labels import format_time, load_ad_breaks, load_minor_game, parse_time


def _corners(text: str | None):
    if not text:
        return None
    import numpy as np

    values = [float(v) for v in text.split(",")]
    if len(values) != 8:
        raise SystemExit("--corners needs eight numbers: x1,y1,x2,y2,x3,y3,x4,y4")
    return np.array(values, dtype=np.float32).reshape(4, 2)


def cmd_run(args, cfg, data_dir: Path) -> None:
    from .app import Controller, serve
    from .camera import PiCamera

    controller = Controller(cfg, data_dir, PiCamera(cfg.camera))
    logging.info("Phone page: http://%s.local:%d", _hostname(), cfg.web.port)
    serve(controller, cfg.web.port)


def cmd_record(args, cfg, data_dir: Path) -> None:
    from .app import Controller, serve
    from .camera import PiCamera

    controller = Controller(cfg, data_dir, PiCamera(cfg.camera), muting=False, suggested_name=args.name or "")
    logging.info("Recording mode. Open http://%s.local:%d to start a recording.", _hostname(), cfg.web.port)
    serve(controller, cfg.web.port)


def cmd_snapshot(args, cfg, data_dir: Path) -> None:
    import cv2
    import numpy as np

    from .camera import PiCamera
    from .screen import draw_corners, find_screen, warp

    camera = PiCamera(cfg.camera)
    camera.start(StateStore(data_dir).state.upside_down)
    time.sleep(2)
    frames = []
    for _ in range(15):
        frames.append(camera.capture())
        time.sleep(0.3)
    camera.stop()
    manual = StateStore(data_dir).state.manual_corners
    corners = np.array(manual, dtype=np.float32) if manual else find_screen(frames)
    data_dir.mkdir(parents=True, exist_ok=True)
    camera_path = data_dir / "snapshot-camera.jpg"
    cv2.imwrite(str(camera_path), draw_corners(frames[-1], corners))
    print(f"Saved {camera_path}")
    if corners is None:
        print("Could not find the TV. Make sure it is on and showing something bright, then try again.")
        return
    flat_path = data_dir / "snapshot-tv.jpg"
    cv2.imwrite(str(flat_path), warp(frames[-1], corners))
    print(f"Saved {flat_path}. The TV was found {'from your saved corners' if manual else 'automatically'}.")


def cmd_learn_bug(args, cfg, data_dir: Path) -> None:
    from .evaluate import learn_bug_from_video
    from .scorebug import BugLibrary
    from .sports import load_sport

    sport = load_sport(args.sport or cfg.detector.sport, data_dir)
    overlays = learn_bug_from_video(Path(args.video), parse_time(args.at), args.seconds, args.name,
                                    corners=_corners(args.corners), logos=sport.corner_logos)
    if not overlays:
        raise SystemExit("No score bug found there. Pick a time when the game is on with the score showing.")
    library = BugLibrary(data_dir / "scorebugs" / sport.key, logos=sport.corner_logos)
    for overlay in overlays:
        print(f"Saved {'corner logo' if overlay.extra else 'score bug'} '{library.add(overlay)}' for {sport.name} in {library.folder}")


def cmd_export(args, cfg, data_dir: Path) -> None:
    from .export import export_tv

    video = Path(args.video).expanduser()
    if not video.exists():
        video = data_dir / "recordings" / f"{args.video}.mkv"
    if not video.exists():
        raise SystemExit(f"No such recording: {args.video}")
    out = Path(args.out).expanduser() if args.out else video.parent
    print(f"Cropping {video.name} to the TV at {args.fps} frames a second...")
    parts = export_tv(video, out, args.fps, cfg.screen.refind_minutes, _corners(args.corners), args.part_mb,
                      progress=lambda t: print(f"  {format_time(t)}", flush=True))
    if not parts:
        raise SystemExit("The TV was never found in this recording. Try --corners.")
    folder = parts[0].parent
    total = sum(p.stat().st_size for p in folder.iterdir()) / 1e6
    print(f"Done: {len(parts)} part{'s' if len(parts) != 1 else ''}, {total:.1f} MB in {folder}")


def cmd_evaluate(args, cfg, data_dir: Path) -> None:
    from .camera import video_duration
    from .export import full_frame_corners, part_info
    from .evaluate import (HEADERS, compute_signals, decide, draw_timeline, learn_bug_from_video, load_signals,
                           save_signals, score, write_timeline_csv)
    from .scorebug import BugLibrary
    from .sports import load_sport

    video = Path(args.video)
    if not video.exists():
        raise SystemExit(f"No such video: {video}")
    sport = load_sport(args.sport or cfg.detector.sport, data_dir)
    library = BugLibrary(data_dir / "scorebugs" / sport.key, logos=sport.corner_logos)
    duration = video_duration(video)
    corners = _corners(args.corners)
    offset = parse_time(args.offset) if args.offset else 0.0
    labels_path = Path(args.labels) if args.labels else video.with_suffix(".labels.csv")
    part = part_info(video)
    if part:
        print(f"This is a TV-only export starting at {format_time(part[1])}.")
        corners = corners if corners is not None else full_frame_corners(video)
        offset = offset if args.offset else part[1]
        labels_path = labels_path if args.labels else video.with_name(f"{part[0]}.labels.csv")

    breaks, minor = [], []
    if labels_path.exists():
        breaks = load_ad_breaks(labels_path, offset, duration or None)
        minor = load_minor_game(labels_path, offset, duration or None)
        print(f"Ad breaks marked: {len(breaks)} ({labels_path.name})")
    elif args.labels:
        raise SystemExit(f"No such labels file: {labels_path}")
    else:
        print("No labels file, so only the signals and the timeline are written.")

    learn_at = parse_time(args.learn_bug_at) if args.learn_bug_at else None
    if learn_at is None and not library.templates and breaks:
        learn_at = _first_game_stretch(breaks, duration)
        if learn_at is not None:
            print(f"No score bugs saved for {sport.key} yet, learning one from the game at {format_time(learn_at)}")
    if learn_at is not None:
        overlays = learn_bug_from_video(video, learn_at, 30, video.stem, corners=corners, logos=sport.corner_logos)
        if not overlays:
            print("Could not learn a score bug there; continuing with the field check only.")
        for overlay in overlays:
            print(f"Saved {'corner logo' if overlay.extra else 'score bug'} '{library.add(overlay)}'")
    if not library.templates:
        print("Warning: no score bugs known, so only the field check runs.")

    cache = video.with_suffix(".signals.csv")
    if args.reuse_signals and cache.exists():
        signals = load_signals(cache)
    else:
        print(f"Analyzing {video.name} ({format_time(duration)}) at {args.fps} frames a second...")
        signals = compute_signals(video, sport, library, args.fps, cfg.screen.refind_minutes, corners,
                                  progress=lambda t: print(f"  {format_time(t)}", flush=True))
        save_signals(cache, signals)
    if not signals:
        raise SystemExit("The TV was never found in this video. Try --corners.")

    presets = list(PRESETS) if args.preset == "all" else [args.preset]
    results = {p: decide(signals, sport, p) for p in presets}
    if breaks:
        reports = [score(signals, results[p], breaks, p, minor) for p in presets]
        table = [HEADERS] + [r.row() for r in reports]
        widths = [max(len(row[i]) for row in table) for i in range(len(HEADERS))]
        for row in table:
            print("  ".join(cell.ljust(w) for cell, w in zip(row, widths)))
    timeline_csv = video.with_suffix(".timeline.csv")
    timeline_png = video.with_suffix(".timeline.png")
    write_timeline_csv(timeline_csv, signals, results, breaks)
    draw_timeline(timeline_png, signals, results, breaks, sport)
    print(f"Wrote {timeline_csv.name} and {timeline_png.name}")


def _first_game_stretch(breaks, duration: float) -> float | None:
    edges = [0.0] + [t for b in breaks for t in b] + [duration or breaks[-1][1] + 600]
    for start, end in zip(edges[::2], edges[1::2]):
        if end - start >= 90:
            return start + 30
    return None


def cmd_labels(args, cfg, data_dir: Path) -> None:
    import webbrowser

    from .labeler import Labeler, create_labeler_app

    folder = Path(args.folder) if args.folder else data_dir / "recordings"
    if not folder.is_dir():
        raise SystemExit(f"No such folder: {folder}")
    url = f"http://127.0.0.1:{args.port}"
    print(f"Label editor for {folder} at {url} (Ctrl+C to stop)")
    webbrowser.open(url)
    create_labeler_app(Labeler(folder)).run(host="127.0.0.1", port=args.port)


def cmd_sports(args, cfg, data_dir: Path) -> None:
    from .sports import available_sports

    for key, sport in sorted(available_sports(data_dir).items()):
        marker = " (selected in config)" if key == cfg.detector.sport else ""
        print(f"{key}: {sport.name}{marker}")


def cmd_bugs(args, cfg, data_dir: Path) -> None:
    from .config import StateStore
    from .scorebug import BugLibrary
    from .sports import load_sport

    sport = load_sport(args.sport or StateStore(data_dir).state.sport or cfg.detector.sport, data_dir)
    library = BugLibrary(data_dir / "scorebugs" / sport.key, logos=sport.corner_logos)
    if args.action == "delete":
        if not args.name:
            raise SystemExit("admuter bugs delete needs a name, see: admuter bugs")
        library.remove(args.name)
        print(f"Deleted score bug '{args.name}' for {sport.name}.")
        _restart_service_if_running()
        return
    if not library.templates:
        print(f"No score bugs learned for {sport.name}.")
    for template in library.templates:
        note = f"  (matched during {template.ad_matches} ads)" if template.ad_matches else ""
        ignored = "" if template.trusted else "  (ignored: stays on screen during ads)"
        print(f"{template.name}{note}{ignored}")


def _restart_service_if_running() -> None:
    import subprocess

    try:
        active = subprocess.run(["systemctl", "--user", "is-active", "--quiet", "admuter"], stderr=subprocess.DEVNULL).returncode == 0
    except FileNotFoundError:
        return
    if active:
        subprocess.run(["systemctl", "--user", "restart", "admuter"], check=False)
        print("Restarted the running ad muter so the change takes effect.")
    else:
        print("The change takes effect the next time the ad muter starts.")


def cmd_config(args, cfg, data_dir: Path) -> None:
    from . import settings

    if args.action == "show":
        print("\n".join(settings.describe(cfg, data_dir)))
        return
    if not args.key:
        raise SystemExit(f"admuter config {args.action} needs a setting name, like music.volume")
    section, name = settings.split_key(args.key)
    if args.action == "get":
        print(settings.toml_value(settings.current(cfg, section, name)))
        return
    if args.action == "set" and args.value is None:
        raise SystemExit(f"admuter config set needs a value, like: admuter config set {args.key} <value>")
    value = settings.set_setting(data_dir, args.key, args.value if args.action == "set" else None)
    print(f"{args.key} = {settings.toml_value(value)}")
    _restart_service_if_running()


def cmd_ir(args, cfg, data_dir: Path) -> None:
    from .mute import CODE_NAMES, connect, learn_code, make_muter

    if args.ir_command == "find":
        import broadlink

        found = broadlink.discover(timeout=5)
        if not found:
            raise SystemExit("No BroadLink found. Check it is set up in the BroadLink app and on the same Wi-Fi as the Pi.")
        for device in found:
            print(f"Found {device.model or device.type} at {device.host[0]}")
        print("Put that address in config.toml under [mute] host.")
        return
    host = args.host or cfg.mute.host
    if args.ir_command == "learn":
        if args.code not in CODE_NAMES:
            raise SystemExit(f"Code name must be one of: {', '.join(CODE_NAMES)}")
        device = connect(host)
        print(f"Point the TV remote at the BroadLink and press its {args.code.replace('_', ' ')} button now.")
        learn_code(device, args.code, data_dir / "ir_codes.json")
        print(f"Saved '{args.code}'.")
    elif args.ir_command == "send":
        import base64

        from .mute import load_codes

        codes = load_codes(data_dir / "ir_codes.json")
        if args.code not in codes:
            raise SystemExit(f"'{args.code}' hasn't been learned yet")
        connect(host).send_data(base64.b64decode(codes[args.code]))
    elif args.ir_command == "test":
        cfg.mute.backend = "broadlink"
        if host:
            cfg.mute.host = host
        muter = make_muter(cfg.mute, data_dir)
        print("Muting...")
        muter.mute()
        time.sleep(4)
        print("Unmuting...")
        muter.unmute()


def cmd_tv(args, cfg, data_dir: Path) -> None:
    from .googletv import find_tvs, pair
    from .mute import make_muter

    host = args.host or cfg.mute.host
    if args.tv_command == "find":
        tvs = find_tvs()
        if not tvs:
            raise SystemExit("No Google TV found. Check the TV is on and on the same Wi-Fi as the Pi.")
        for name, address in tvs.items():
            print(f"Found {name} at {address}")
    elif args.tv_command == "pair":
        print("A code will show on the TV.")
        asyncio.run(pair(host, data_dir))
        print("Paired. Turn it on with: admuter config set mute.backend googletv")
    elif args.tv_command == "test":
        cfg.mute.backend = "googletv"
        cfg.mute.host = host
        muter = make_muter(cfg.mute, data_dir)
        print("Muting...")
        muter.mute()
        time.sleep(4)
        print("Unmuting...")
        muter.unmute()


def _hostname() -> str:
    import socket

    return socket.gethostname()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="admuter", description="Mutes TV ads during games and plays music instead.")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA_DIR, help=f"data folder (default {DEFAULT_DATA_DIR})")
    parser.add_argument("-v", "--verbose", action="store_true")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("run", help="watch the TV and mute ads (the normal mode)").set_defaults(func=cmd_run)

    record = sub.add_parser("record", help="open the phone page without ad muting, to record test footage from it")
    record.add_argument("name", nargs="?", help="name to suggest for the first recording, for example bengals-spot1")
    record.set_defaults(func=cmd_record)

    sub.add_parser("snapshot", help="save a camera photo and the flattened TV view to check placement").set_defaults(func=cmd_snapshot)
    sub.add_parser("sports", help="list the sports that can be chosen").set_defaults(func=cmd_sports)

    learn = sub.add_parser("learn-bug", help="learn a score bug from a recording")
    learn.add_argument("video")
    learn.add_argument("--at", required=True, help="time in the video when the game is on, like 12:30")
    learn.add_argument("--seconds", type=float, default=30)
    learn.add_argument("--name", default="scorebug", help="network name, for example cbs")
    learn.add_argument("--sport")
    learn.add_argument("--corners", help="TV corners in the video as x1,y1,...,x4,y4 if it isn't found automatically")
    learn.set_defaults(func=cmd_learn_bug)

    ev = sub.add_parser("evaluate", help="run the detector on a recording and score it against the ad break labels")
    ev.add_argument("video")
    ev.add_argument("--labels", help="labels CSV (default: the video's .labels.csv)")
    ev.add_argument("--offset", help="subtract this from every label time, when labels use the game recording's clock")
    ev.add_argument("--preset", default="all", choices=["all", *PRESETS])
    ev.add_argument("--fps", type=float, default=3.0, help="frames analyzed per second of video")
    ev.add_argument("--sport")
    ev.add_argument("--learn-bug-at", help="learn the score bug from this time in the video first")
    ev.add_argument("--corners", help="TV corners in the video as x1,y1,...,x4,y4 if it isn't found automatically")
    ev.add_argument("--reuse-signals", action="store_true", help="reuse the last analysis and only redo the decisions")
    ev.set_defaults(func=cmd_evaluate)

    ex = sub.add_parser("export", help="make a small TV-only copy of a recording, in parts under 9 MB, for sharing")
    ex.add_argument("video", help="recording name or path, like clip-20261212-1952")
    ex.add_argument("--fps", type=float, default=3.0, help="frames kept per second")
    ex.add_argument("--part-mb", type=float, default=9.0, help="largest size of each part")
    ex.add_argument("--corners", help="TV corners as x1,y1,...,x4,y4 if it isn't found automatically")
    ex.add_argument("--out", help="folder to put the export in (default: next to the recording)")
    ex.set_defaults(func=cmd_export)

    lab = sub.add_parser("labels", help="open a page that plays your recordings and edits their ad break marks")
    lab.add_argument("--folder", help="recordings folder (default: recordings in the data folder)")
    lab.add_argument("--port", type=int, default=8765)
    lab.set_defaults(func=cmd_labels)

    bugs = sub.add_parser("bugs", help="list or delete learned score bugs, like: admuter bugs delete cbs")
    bugs.add_argument("action", nargs="?", default="list", choices=["list", "delete"])
    bugs.add_argument("name", nargs="?")
    bugs.add_argument("--sport", help="sport whose score bugs to use (default: the selected sport)")
    bugs.set_defaults(func=cmd_bugs)

    conf = sub.add_parser("config", help="show or change settings, like: admuter config set music.volume 60")
    conf.add_argument("action", nargs="?", default="show", choices=["show", "get", "set", "reset"])
    conf.add_argument("key", nargs="?", help="setting name, like music.volume (see: admuter config show)")
    conf.add_argument("value", nargs="?", help="new value, for set")
    conf.set_defaults(func=cmd_config)

    ir = sub.add_parser("ir", help="set up and test the BroadLink IR blaster")
    ir.add_argument("ir_command", choices=["find", "learn", "send", "test"])
    ir.add_argument("code", nargs="?", default="mute", help="mute, volume_down or volume_up")
    ir.add_argument("--host", help="BroadLink IP address (default: [mute] host in config.toml)")
    ir.set_defaults(func=cmd_ir)

    tv = sub.add_parser("tv", help="pair with and test a Google TV, which mutes over Wi-Fi")
    tv.add_argument("tv_command", choices=["find", "pair", "test"])
    tv.add_argument("--host", help="TV name or IP address (default: [mute] host in config.toml, or the only Google TV found)")
    tv.set_defaults(func=cmd_tv)
    return parser


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    data_dir = args.data.expanduser()
    try:
        cfg = load_config(data_dir)
        args.func(args, cfg, data_dir)
    except (ValueError, RuntimeError, FileNotFoundError, TimeoutError) as error:
        print(f"Error: {error}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
