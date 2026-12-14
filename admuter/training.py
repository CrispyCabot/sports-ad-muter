import numpy as np

L2 = 0.1
MAX_STEPS = 12


def fit(features: np.ndarray, game: np.ndarray) -> np.ndarray:
    """Logistic regression by Newton's method, with game and ad frames weighing the same in total."""
    mean, std = features.mean(axis=0), features.std(axis=0) + 1e-6
    x = np.column_stack([(features - mean) / std, np.ones(len(features))]).astype(np.float64)
    weight = np.where(game, 0.5 / game.mean(), 0.5 / (1 - game.mean()))
    penalty = np.full(x.shape[1], L2 * len(x))
    penalty[-1] = 1e-6
    beta = np.zeros(x.shape[1])
    for _ in range(MAX_STEPS):
        p = 1 / (1 + np.exp(-np.clip(x @ beta, -30, 30)))
        curvature = (x * (weight * p * (1 - p))[:, None]).T @ x + np.diag(penalty)
        step = np.linalg.solve(curvature, x.T @ (weight * (game - p)) - penalty * beta)
        beta += step
        if np.abs(step).max() < 1e-4:
            break
    scale = beta[:-1] / std
    return np.append(scale, beta[-1] - scale @ mean).astype(np.float32)
