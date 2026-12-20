import numpy as np

from admuter.picture import FEATURES, PictureModel
from admuter.sports import load_sport
from admuter.training import fit
from synthetic import ad_screen, game_screen


def test_fit_separates_game_from_ad_pictures():
    rng = np.random.default_rng(0)
    features = rng.normal(size=(400, FEATURES)).astype(np.float32)
    game = features[:, 7] > 0
    weights = fit(features, game)
    assert weights.shape == (FEATURES + 1,)
    score = features @ weights[:-1] + weights[-1]
    assert ((score > 0) == game).mean() > 0.95


def test_fit_stays_closer_to_the_start_weights_the_higher_l2_is():
    rng = np.random.default_rng(0)
    features = rng.normal(size=(400, 20)).astype(np.float32)
    start = fit(features, features[:, 7] > 0)
    moved = [np.abs(fit(features, features[:, 3] > 0, l2, start) - start)[:-1].max() for l2 in (0.1, 3.0, 1000.0)]
    assert moved[0] > moved[1] > moved[2] and moved[2] < 0.01


def test_trained_weights_score_a_picture():
    model = PictureModel(load_sport("football").picture)
    features = model.features(game_screen(1.0))
    assert features.shape == (FEATURES,) and abs(np.linalg.norm(features) - 1) < 1e-4
    assert model.score(features) != model.score(model.features(ad_screen(1.0)))
