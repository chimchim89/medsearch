"""Place scans, captions and NIH articles in one 3D map, laid out by topic instead of by file type.

1. Centre each type on its own average (removes the "modality gap", Liang et al. 2022).
2. Give every item neighbours of every type, so UMAP cannot split the types into islands.
3. Start from PCA, which keeps the broad arrangement, then refine with UMAP.

No caption-scan pairs and no topic labels are used, so checks/check_map.py can test the result with them.

Run with: python -m medsearch.project_map   (needs umap-learn and scikit-learn)
"""
import json

import numpy as np

from medsearch.clusters import NAMES
from medsearch.common import INDEX, load_index
from medsearch.labels import label_images
from medsearch.layouts import balanced_knn, centred
from medsearch.topics import area


def lay_out(parts):
    import umap
    from sklearn.decomposition import PCA

    X = np.vstack(parts)
    start = PCA(3, random_state=0).fit_transform(X)
    ids, distances = balanced_knn(parts, 10, 10)
    Y = umap.UMAP(
        n_components=3,
        n_neighbors=ids.shape[1],
        min_dist=0.0,
        repulsion_strength=3.0,  # push groups apart harder than usual, so real gaps stay visible
        negative_sample_rate=8,
        metric="cosine",
        random_state=42,
        precomputed_knn=(ids, distances, None),
        init=(start / start.std() * 3).astype(np.float32),
    ).fit_transform(X)
    centre = np.median(Y, axis=0)
    size = np.percentile(np.linalg.norm(Y - centre, axis=1), 98)  # a few far outliers must not shrink the map
    return (Y - centre) / size  # one scale for all axes: no stretching


def describe(data):
    """One record per dot. t: type, id: row, g: label, s: label source, a: body area (used only for testing)."""
    captions = [m["caption"] for m in data["images"]]
    areas = [area(c) for c in captions]
    points = [
        {"t": "img", "id": i, "g": label, "s": source, "a": areas[i]}
        for i, (label, source) in enumerate(label_images(data["images"]))
    ]
    points += [{"t": "cap", "id": i, "g": "Caption", "a": areas[i]} for i in range(len(captions))]
    points += [
        {"t": "psg", "id": i, "g": "NIH: " + (p["qtype"] or "other"), "a": area(p["text"], p["question"])}
        for i, p in enumerate(data["passages"])
    ]
    return points


def main():
    data = load_index()
    points = describe(data)
    positions = lay_out(centred(data))
    file = INDEX / "groups.npy"  # from clusters.py: only colours and names the dots
    groups = np.load(file) if file.exists() else np.full(len(points), -1)
    assert len(points) == len(positions) == len(groups)
    for point, group, position in zip(points, groups, positions):
        name, family = NAMES[group][1:] if group >= 0 else ("", "Between groups")
        point.update(k=int(group), n=name, f=family)
        point.update({axis: round(float(v), 5) for axis, v in zip("xyz", position)})
    with open(INDEX / "map3d.json", "w") as f:
        json.dump(points, f)
    print(f"Map of {len(points)} dots saved")


if __name__ == "__main__":
    main()
