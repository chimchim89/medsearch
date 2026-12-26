"""Is the biomedical model better than the general one on text? Paired bootstrap interval and exact sign test.

Run with: python -m evaluation.compare_models
"""
import math

import numpy as np

from medsearch.common import load_index


def ranks(queries, documents, answers):
    scores = queries @ documents.T
    return (scores > scores[np.arange(len(answers)), answers][:, None]).sum(1)


def ndcg(rank):
    return np.where(rank < 10, 1 / np.log2(rank + 2), 0)


def main():
    data = load_index()
    if data["base_q_emb"] is None:
        raise SystemExit("The index was built without the general model. See the notebook, step 6.")
    answers = np.array([q["relevant"][0] for q in data["eval"]])
    biomedical = ranks(data["q_emb"], data["psg_emb"], answers)
    general = ranks(data["base_q_emb"], data["base_psg_emb"], answers)

    n = len(answers)
    samples = np.random.default_rng(0).integers(0, n, (10000, n))
    for name, a, b in (
        ("R@1", biomedical == 0, general == 0),
        ("R@10", biomedical < 10, general < 10),
        ("nDCG@10", ndcg(biomedical), ndcg(general)),
    ):
        difference = b.astype(float) - a
        low, high = np.percentile(difference[samples].mean(1), [2.5, 97.5])
        print(f"{name}: biomedical {a.mean():.3f}, general {b.mean():.3f}, "
              f"difference {difference.mean():+.3f}, 95% interval {low:+.3f} to {high:+.3f}")

    only_general = int(((general == 0) & (biomedical > 0)).sum())
    only_biomedical = int(((biomedical == 0) & (general > 0)).sum())
    total = only_general + only_biomedical
    tail = sum(math.comb(total, k) for k in range(min(only_general, only_biomedical) + 1))
    print(f"right first only with general {only_general}, only with biomedical {only_biomedical}, "
          f"sign test p = {min(1, 2 * tail / 2**total):.2g}")


if __name__ == "__main__":
    main()
