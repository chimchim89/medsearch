"""Keywords against meaning against both, vector sizes, biomedical against general model, and speed.

Writes results.json, shown on the scoreboard.

Run with: python -m evaluation.evaluate
"""
import json
import time

import numpy as np

from medsearch.common import INDEX, BM25Index, load_index, metrics_from_ranks, rrf, top_k, truncate

DIMS = (768, 512, 256)
DEPTH = 100


def rank_of(answer, ranking):
    where = np.where(np.asarray(ranking) == answer)[0]
    return float(where[0]) if len(where) else np.inf


def dense_rankings(queries, documents):
    return list(np.argsort(-(queries @ documents.T), axis=1)[:, :DEPTH])


def question_to_answer(data, bm25, questions, answers):
    """Rank of the right article for every question and method. Article text only: the questions are the titles."""
    runs = {"BM25": [bm25.rank(q, DEPTH)[0] for q in questions]}
    for dim in DIMS:
        runs[f"Dense {dim}d"] = dense_rankings(truncate(data["q_emb"], dim), truncate(data["psg_emb"], dim))
    pairs = zip(runs["BM25"], runs["Dense 768d"])
    runs["Hybrid (BM25 + dense, RRF)"] = [rrf([a, b], top=DEPTH) for a, b in pairs]
    if data["base_q_emb"] is not None:
        runs["General EmbeddingGemma 768d"] = dense_rankings(data["base_q_emb"], data["base_psg_emb"])
    return {name: [rank_of(a, r) for a, r in zip(answers, run)] for name, run in runs.items()}


def caption_and_image(data):
    """Can a caption find its own scan, and a scan its own caption?"""
    out, ids = {}, range(len(data["images"]))
    for dim in DIMS:
        images, captions = truncate(data["img_emb"], dim), truncate(data["cap_emb"], dim)
        caption_queries = truncate(data["capq_emb"], dim)
        to_image = [rank_of(i, r) for i, r in zip(ids, dense_rankings(caption_queries, images))]
        to_caption = [rank_of(i, r) for i, r in zip(ids, dense_rankings(images, captions))]
        out[f"{dim}d"] = {
            "caption→image": metrics_from_ranks(to_image),
            "image→caption": metrics_from_ranks(to_caption),
        }
    return out


def speed(data, bm25, questions):
    out, everything = {}, np.vstack([data["img_emb"], data["psg_emb"]])
    for dim in DIMS:
        documents, query = truncate(everything, dim), truncate(data["q_emb"][0], dim)
        for _ in range(5):
            documents @ query  # warm up
        start = time.perf_counter()
        for _ in range(200):
            top_k(documents @ query, 10)
        ms = (time.perf_counter() - start) / 200 * 1000
        out[f"{dim}d"] = {"index_MB": round(documents.nbytes / 1e6, 1), "search_ms": round(ms, 2)}
    start = time.perf_counter()
    for q in questions[:50]:
        bm25.rank(q, 10)
    out["BM25"] = {"search_ms": round((time.perf_counter() - start) / 50 * 1000, 2)}
    return out


def main():
    data = load_index()
    questions = [q["query"] for q in data["eval"]]
    answers = [q["relevant"][0] for q in data["eval"]]
    bm25 = BM25Index([p["text"] for p in data["passages"]])

    ranks = question_to_answer(data, bm25, questions, answers)
    keyword, dense = np.array(ranks["BM25"]), np.array(ranks["Dense 768d"])
    dense_wins = np.where((keyword >= 10) & (dense == 0))[0]
    keyword_wins = np.where((dense >= 10) & (keyword == 0))[0]
    results = {
        "text": {name: metrics_from_ranks(r) for name, r in ranks.items()},
        "cross_modal": caption_and_image(data),
        "efficiency": speed(data, bm25, questions),
        "examples": {
            "dense_wins": [
                {"query": questions[i], "bm25_rank": None if np.isinf(keyword[i]) else int(keyword[i]) + 1}
                for i in dense_wins[:6]
            ],
            "counts": {
                "dense_only_top1_bm25_missed": len(dense_wins),
                "bm25_top1_dense_missed": len(keyword_wins),
                "n_queries": len(questions),
            },
        },
        "meta": {
            "n_images": len(data["images"]),
            "n_passages": len(data["passages"]),
            "n_eval_queries": len(questions),
            "model": data["manifest"]["model"],
        },
    }
    with open(INDEX / "results.json", "w") as f:
        json.dump(results, f, indent=2)

    tables = {"Question to NIH answer": results["text"]}
    tables |= {f"Caption and scan, {dim}": table for dim, table in results["cross_modal"].items()}
    for title, table in tables.items():
        print(f"\n{title}")
        for name, metrics in table.items():
            print(f"  {name:32s}" + "  ".join(f"{k} {v:.3f}" for k, v in metrics.items()))
    print("\nSpeed and size:", results["efficiency"])


if __name__ == "__main__":
    main()
