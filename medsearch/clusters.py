"""Find topic groups in the shared space itself, not in the 3D picture.

UMAP to 10 dimensions, then HDBSCAN. No body-area rules and no caption pairs are used, and items that belong
to no dense group stay ungrouped. The names were written by hand after reading each group's typical words.

Run with: python -m medsearch.clusters   (needs umap-learn and scikit-learn)
"""
import numpy as np

from medsearch.common import INDEX, load_index
from medsearch.layouts import balanced_knn, centred

# group number: (a word its texts must often contain, name on the map, colour family)
NAMES = {
    0: ("resources", "Resource lists", "NIH reference pages"),
    1: ("trials", "Clinical trials", "NIH reference pages"),
    2: ("affected", "How common it is", "NIH reference pages"),
    3: ("inherited", "Inheritance", "NIH reference pages"),
    4: ("infected", "Infections and animals", "Infections"),
    5: ("ground", "Lung CT", "Lungs"),
    6: ("chest", "Chest X-rays", "Lungs"),
    7: ("positron", "PET and cancer stages", "Cancer"),
    8: ("cancer", "Breast, thyroid, radiotherapy", "Cancer"),
    9: ("neck", "Neck and glands", "Head and neck"),
    10: ("artery", "Arteries and veins", "Heart and vessels"),
    11: ("coronary", "Coronary arteries", "Heart and vessels"),
    12: ("spine", "Spine and muscle", "Bones and spine"),
    13: ("valve", "Heart ultrasound", "Heart and vessels"),
    14: ("aortic", "Aorta and chest vessels", "Heart and vessels"),
    15: ("esophagus", "Oesophagus and stomach", "Digestive system"),
    16: ("bladder", "Bladder and pelvis", "Kidneys and bladder"),
    17: ("knee", "Knee and arthritis", "Bones and spine"),
    18: ("bowel", "Bowel", "Digestive system"),
    19: ("brain", "Stroke and head CT", "Brain"),
    20: ("fetal", "Pregnancy and genetics", "Pregnancy and reproductive"),
    21: ("ultrasound", "Pelvic and endoscopic ultrasound", "Pregnancy and reproductive"),
    22: ("teeth", "Teeth", "Teeth"),
    23: ("liver", "Abdominal ultrasound", "Digestive system"),
    24: ("kidney", "Kidneys", "Kidneys and bladder"),
    25: ("liver", "Liver and abdomen", "Digestive system"),
    26: ("pancreatic", "Pancreas and adrenals", "Digestive system"),
    27: ("femoral", "Hip and pelvis", "Bones and spine"),
    28: ("sinus", "Sinuses and ear", "Head and neck"),
    29: ("vision", "Eyes", "Head and neck"),
    30: ("brain", "Brain MRI", "Brain"),
    31: ("fracture", "Fracture repair", "Bones and spine"),
    32: ("foot", "Foot and ankle", "Bones and spine"),
    33: ("phenotype", "Symptom tables", "NIH reference pages"),
    34: ("phenotype", "Symptom tables", "NIH reference pages"),
    35: ("phenotype", "Symptom tables", "NIH reference pages"),
}


def find_groups(X, ids, distances):
    import umap
    from sklearn.cluster import HDBSCAN
    from sklearn.decomposition import PCA

    start = PCA(10, random_state=0).fit_transform(X)
    reducer = umap.UMAP(
        n_components=10,
        min_dist=0.0,
        n_neighbors=ids.shape[1],
        metric="cosine",
        random_state=42,
        precomputed_knn=(ids, distances, None),
        init=(start / start.std() * 3).astype(np.float32),
    )
    return HDBSCAN(min_cluster_size=60, min_samples=5, copy=True).fit_predict(reducer.fit_transform(X))


def names_problem(groups, texts):
    """Why the hand-written names don't fit these groups, or None if they do."""
    found = set(groups.tolist()) - {-1}
    if found != set(NAMES):
        return f"found {len(found)} groups, but {len(NAMES)} are named"
    texts = [t.lower() for t in texts]
    for number, (word, name, _) in NAMES.items():
        members = np.where(groups == number)[0]
        inside = np.mean([word in texts[i] for i in members])
        overall = np.mean([word in t for t in texts])
        if inside <= 2.5 * overall:
            return f"group {number} no longer looks like {name!r}: {word!r} in {inside:.0%}, {overall:.0%} overall"
    return None


def main():
    data = load_index()
    parts = centred(data)
    X = np.vstack(parts)
    ids, distances = balanced_knn(parts, 10, 10)
    groups = find_groups(X, ids, distances)

    captions = [m["caption"] for m in data["images"]]
    articles = [p["question"] + " " + p["text"][:600] for p in data["passages"]]
    problem = names_problem(groups, captions + captions + articles)
    if problem:
        raise SystemExit(
            f"Groups not saved: {problem}.\nRead the new groups and update NAMES in clusters.py. "
            "Without groups, project_map.py still draws the map, in one colour and without names."
        )
    np.save(INDEX / "groups.npy", groups)

    grouped = groups >= 0
    neighbours = groups[ids[:, 1:]]
    same = np.mean([(n[n >= 0] == g).mean() for n, g in zip(neighbours[grouped], groups[grouped]) if (n >= 0).any()])
    share = np.bincount(groups[grouped]) / grouped.sum()
    print(f"{groups.max() + 1} groups, {1 - grouped.mean():.0%} of items ungrouped")
    print(f"True neighbours in the same group: {same:.0%} (chance {(share**2).sum():.0%})")


if __name__ == "__main__":
    main()
