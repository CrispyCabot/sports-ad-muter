from admuter.labels import EventLog, load_ad_breaks, parse_time


def test_parse_time():
    assert parse_time("75") == 75
    assert parse_time("1:15") == 75
    assert parse_time("1:01:15.5") == 3675.5


def test_start_end_with_offset(tmp_path):
    path = tmp_path / "breaks.csv"
    path.write_text("# times on the DVR clock\nstart,end\n12:00,14:30\n30:00,32:00\n50:00,\n")
    breaks = load_ad_breaks(path, offset=parse_time("10:00"), duration=1800)
    assert breaks == [(120.0, 270.0), (1200.0, 1320.0)]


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
