import numpy as np

from admuter.shots import ShotTimer

BOOTH, STADIUM = np.eye(2)


def test_a_cut_starts_the_time_over():
    timer = ShotTimer()
    assert [timer.look(BOOTH, t) for t in (0.0, 0.5, 1.0)] == [0.0, 0.5, 1.0]
    assert timer.look(STADIUM, 1.5) == 0.0
    assert timer.look(STADIUM, 2.0) == 0.5


def test_a_gap_starts_the_time_over():
    timer = ShotTimer()
    timer.look(BOOTH, 0.0)
    assert timer.look(BOOTH, 5.0) == 0.0
