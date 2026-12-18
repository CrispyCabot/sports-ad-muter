import json
import re
import tomllib
from dataclasses import MISSING, fields
from pathlib import Path

from .config import Config, StateStore, load_config

PHONE_OVERRIDES = {("detector", "sport"): "sport", ("detector", "preset"): "preset"}
FIXED_CHOICES = {
    ("mute", "backend"): ("none", "broadlink", "googletv"),
    ("mute", "mode"): ("toggle", "volume"),
    ("music", "player"): ("songs", "spotify"),
}
RANGES = {
    ("music", "volume"): (0, 100),
    ("music", "fade_seconds"): (0, 60),
    ("mute", "volume_steps"): (1, 100),
    ("web", "port"): (1024, 65535),
    ("camera", "width"): (64, 4608),
    ("camera", "height"): (64, 2592),
    ("camera", "process_fps"): (0.1, 30),
    ("camera", "record_fps"): (1, 60),
    ("camera", "record_bitrate"): (100_000, 50_000_000),
    ("screen", "refind_minutes"): (0.1, 1440),
}


def all_keys() -> list[tuple[str, str]]:
    return [(section.name, f.name) for section in fields(Config) for f in fields(section.type)]


def split_key(key: str) -> tuple[str, str]:
    section, _, name = key.partition(".")
    if (section, name) not in all_keys():
        known = ", ".join(f"{s}.{n}" for s, n in all_keys())
        raise ValueError(f"Unknown setting '{key}'. Settings are: {known}")
    return section, name


def default(section: str, name: str):
    section_type = next(f.type for f in fields(Config) if f.name == section)
    spec = next(f for f in fields(section_type) if f.name == name)
    return spec.default if spec.default is not MISSING else spec.default_factory()


def current(cfg: Config, section: str, name: str):
    return getattr(getattr(cfg, section), name)


def choices(section: str, name: str, data_dir: Path) -> tuple[str, ...] | None:
    if (section, name) == ("detector", "sport"):
        from .sports import available_sports

        return tuple(sorted(available_sports(data_dir)))
    if (section, name) == ("detector", "preset"):
        from .decider import PRESETS

        return tuple(PRESETS)
    return FIXED_CHOICES.get((section, name))


def parse_value(section: str, name: str, text: str, data_dir: Path):
    kind = type(default(section, name))
    if kind is str:
        value = text
    elif kind is bool:
        if text not in ("true", "false"):
            raise ValueError(f"{section}.{name} needs true or false, not '{text}'")
        value = text == "true"
    else:
        try:
            value = kind(text)
        except ValueError:
            raise ValueError(f"{section}.{name} needs a {'whole number' if kind is int else 'number'}, not '{text}'")
    allowed = choices(section, name, data_dir)
    if allowed and value not in allowed:
        raise ValueError(f"{section}.{name} must be one of: {', '.join(allowed)}")
    if (section, name) in RANGES:
        low, high = RANGES[(section, name)]
        if not low <= value <= high:
            raise ValueError(f"{section}.{name} must be between {low} and {high}")
    return value


def toml_value(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return json.dumps(value)
    return str(value)


def write_setting(path: Path, section: str, name: str, value) -> None:
    lines = path.read_text().splitlines() if path.exists() else []
    line = f"{name} = {toml_value(value)}"
    header = re.compile(r"^\s*\[([^\]]+)\]\s*(#.*)?$")
    key_line = re.compile(rf"^\s*{re.escape(name)}\s*=")

    start = next((i for i, text in enumerate(lines) if (m := header.match(text)) and m.group(1).strip() == section), None)
    if start is None:
        if lines and lines[-1].strip():
            lines.append("")
        lines += [f"[{section}]", line]
    else:
        end = next((i for i in range(start + 1, len(lines)) if header.match(lines[i])), len(lines))
        existing = next((i for i in range(start + 1, end) if key_line.match(lines[i])), None)
        if existing is not None:
            lines[existing] = line
        else:
            last = max((i for i in range(start, end) if lines[i].strip()), default=start)
            lines.insert(last + 1, line)

    text = "\n".join(lines) + "\n"
    tomllib.loads(text)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(text)
    tmp.replace(path)


def set_setting(data_dir: Path, key: str, text: str | None) -> object:
    section, name = split_key(key)
    value = default(section, name) if text is None else parse_value(section, name, text, data_dir)
    write_setting(data_dir / "config.toml", section, name, value)
    load_config(data_dir)
    if (section, name) in PHONE_OVERRIDES:
        store = StateStore(data_dir)
        setattr(store.state, PHONE_OVERRIDES[(section, name)], "")
        store.save()
    return value


def describe(cfg: Config, data_dir: Path) -> list[str]:
    state = StateStore(data_dir).state
    out = []
    for section in fields(Config):
        if out:
            out.append("")
        out.append(f"[{section.name}]")
        for f in fields(section.type):
            value = current(cfg, section.name, f.name)
            notes = []
            if value != default(section.name, f.name):
                notes.append(f"default {toml_value(default(section.name, f.name))}")
            override = PHONE_OVERRIDES.get((section.name, f.name))
            if override and getattr(state, override):
                notes.append(f"phone page picked {toml_value(getattr(state, override))}")
            allowed = choices(section.name, f.name, data_dir)
            if allowed:
                notes.append("choices: " + ", ".join(allowed))
            suffix = f"   ({'; '.join(notes)})" if notes else ""
            out.append(f"  {section.name}.{f.name} = {toml_value(value)}{suffix}")
    return out
