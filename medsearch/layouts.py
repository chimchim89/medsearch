"""How the shared space is prepared for the map.

Matching items should be close whatever their type, and clusters should be topics, not file types."""
import numpy as np


def normalise(x):
    return x / np.linalg.norm(x, axis=1, keepdims=True)


def centred(data):
    """Subtract each type's own average vector: removes the constant offset between images and text."""
    return [normalise(data[k] - data[k].mean(0)) for k in ("img_emb", "cap_emb", "psg_emb")]


def balanced_knn(parts, own=15, other=8):
    """Nearest neighbours from every type.

    Distances across types are put on the same footing as those within a type."""
    starts = np.cumsum([0] + [len(p) for p in parts])
    all_ids, all_distances = [], []
    for a, part in enumerate(parts):
        ids, distances, reference = [], [], None
        for b in [a] + [x for x in range(len(parts)) if x != a]:
            k = own if b == a else other
            d = np.clip(1 - part @ parts[b].T, 0, 2)
            nearest = np.argpartition(d, k, axis=1)[:, :k]
            near_d = np.take_along_axis(d, nearest, 1)
            order = near_d.argsort(1)
            nearest = np.take_along_axis(nearest, order, 1)
            near_d = np.take_along_axis(near_d, order, 1)
            typical = np.median(near_d[:, min(7, k - 1)])
            reference = reference or typical
            ids.append(nearest + starts[b])
            distances.append(near_d * reference / typical)
        ids, distances = np.hstack(ids), np.hstack(distances)
        distances[:, 0] = 0  # each item is its own nearest neighbour
        order = distances.argsort(1, kind="stable")
        all_ids.append(np.take_along_axis(ids, order, 1))
        all_distances.append(np.take_along_axis(distances, order, 1))
    return np.vstack(all_ids).astype(np.int32), np.vstack(all_distances).astype(np.float32)
