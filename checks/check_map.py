"""Is the map faithful? Scores what should be close, next to random placement and the full 768 numbers.

Run with: python -m checks.check_map
"""
import numpy as np

from medsearch.common import load_index, load_json
from medsearch.layouts import centred
from medsearch.topics import OTHER


def distances(A, B):
    return np.sqrt(np.maximum(0, (A * A).sum(1)[:, None] + (B * B).sum(1)[None] - 2 * A @ B.T))


def scorecard(positions, parts, areas):
    rng = np.random.default_rng(0)
    X, areas = np.vstack(parts), np.array(areas)
    kinds = np.repeat([0, 1, 2], [len(p) for p in parts])
    n = len(parts[0])

    to_captions = distances(positions[:n], positions[n : 2 * n])
    closer = (to_captions < np.diag(to_captions)[:, None]).sum(1)

    sample = rng.choice(len(X), 2000, replace=False)
    on_map = distances(positions[sample], positions)
    on_map[np.arange(len(sample)), sample] = np.inf
    similarity = X[sample] @ X.T
    similarity[np.arange(len(sample)), sample] = -9

    kept, same_area = [], []
    for row, i in enumerate(sample):
        same = np.where(kinds == kinds[i])[0]
        true10 = same[np.argpartition(-similarity[row, same], 10)[:10]]
        map10 = same[np.argpartition(on_map[row, same], 10)[:10]]
        kept.append(len(set(true10) & set(map10)) / 10)
        if areas[i] != OTHER:
            others = np.where((kinds != kinds[i]) & (areas != OTHER))[0]
            nearest = others[np.argpartition(on_map[row, others], 10)[:10]]
            same_area.append((areas[nearest] == areas[i]).mean())
    return {
        f"own caption in nearest 50 of {n}": (closer < 50).mean(),
        "10 nearest of the same type kept": np.mean(kept),
        "nearest of other types on same body area": np.mean(same_area),
    }


def main():
    points, parts = load_json("map3d.json"), centred(load_index())
    order = [(t, i) for t, part in zip(("img", "cap", "psg"), parts) for i in range(len(part))]
    assert [(p["t"], p["id"]) for p in points] == order, "map and vectors are in a different order"
    positions = np.array([[p["x"], p["y"], p["z"]] for p in points])
    areas = [p["a"] for p in points]
    random = np.random.default_rng(0).normal(size=positions.shape)
    columns = {"map": positions, "random": random, "all 768": np.vstack(parts)}
    scores = {name: scorecard(p, parts, areas) for name, p in columns.items()}
    print(" " * 42 + "".join(f"{name:>10s}" for name in scores))
    for row in scores["map"]:
        print(f"{row:42s}" + "".join(f"{s[row]:10.1%}" for s in scores.values()))


if __name__ == "__main__":
    main()
