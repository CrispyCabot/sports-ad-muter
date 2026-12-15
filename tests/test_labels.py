from admuter.labels import EventLog, load_ad_breaks, parse_time


def test_parse_time():
    assert parse_time("75") == 75
    assert parse_time("1:15") == 75
    assert parse_time("1:01:15.5") == 3675.5


def test_event_log_round_trip(tmp_path):
    path = tmp_path / "clip.labels.csv"
    log = EventLog(path)
    log.add(65.25, "ad_start")
    log.add(185.0, "game_back")
    log.add(400.0, "ad_start")
    breaks = load_ad_breaks(path, duration=500)
    assert breaks[0][0] == 65.2 or abs(breaks[0][0] - 65.25) < 0.1
    assert breaks[0][1] == 185.0
    assert breaks[1] == (400.0, 500.0)
