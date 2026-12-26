"""Does the running app rank correctly and report exact distances? Compared with a separate brute-force calculation.

Run with: python -m checks.check_server   (the app must be running)
"""
import numpy as np

from checks.client import get
from medsearch.common import load_index, load_json, with_titles

TOLERANCE = 2e-6


def unit(x):
    return x / np.linalg.norm(x, axis=-1, keepdims=True)


def position(point):
    return [point[axis] for axis in "xyz"]


def main():
    data, points = load_index(), load_json("map3d.json")
    assert get("/api/map") == points, "the app serves a different map file"
    n = len(data["images"])
    vectors = np.vstack([data["img_emb"], data["cap_emb"], with_titles(data["psg_emb"], data["title_emb"])])
    vectors = unit(vectors.astype(np.float64))
    rng = np.random.default_rng(1)

    worst = 0
    for i in rng.choice(n, 12, replace=False):
        r = get(f"/api/image/{i}")
        worst = max(worst, np.abs(1 - vectors @ vectors[i] - r["dist"]).max())
        assert np.allclose(r["query_xyz"], position(points[i]), atol=2e-5), "star is not on the scan's own dot"
    assert worst < TOLERANCE
    print(f"12 scans: star on own dot, worst distance error {worst:.7f}")

    worst, star_on_top3 = 0, 0
    for count, i in enumerate(rng.choice(len(data["eval"]), 12, replace=False)):
        question = data["eval"][i]["query"]
        query = unit(data["q_emb"][i].astype(np.float64))
        r = get("/api/search", q=question)
        distance = 1 - vectors @ query
        worst = max(worst, np.abs(distance - r["dist"]).max())
        assert [h["id"] for h in r["images"]] == list(np.argsort(distance[n : 2 * n])[:8])
        assert [h["id"] for h in r["passages"]] == list(np.argsort(distance[2 * n :])[:8])

        top3 = [h["id"] for h in r["passages"][:3]]
        under_star = [p for p in points if position(p) == r["query_xyz"]]
        assert under_star, "star is not on a dot"
        star_on_top3 += any(p["t"] == "psg" and p["id"] in top3 for p in under_star)

        for dim in (512, 256) if count < 4 else ():
            r = get("/api/search", q=question, dim=dim)
            distance = 1 - unit(vectors[:, :dim]) @ unit(query[:dim])
            worst = max(worst, np.abs(distance - r["dist"]).max())
            shown = np.array(r["dist"])[[2 * n + h["id"] for h in r["passages"]]]
            assert np.allclose(shown, np.sort(r["dist"][2 * n :])[:8], atol=TOLERANCE)
    assert worst < TOLERANCE
    print(f"12 questions: top 8 match brute force, worst distance error {worst:.7f}")
    print(f"star sits on one of the top 3 articles: {star_on_top3} of 12")


if __name__ == "__main__":
    main()
