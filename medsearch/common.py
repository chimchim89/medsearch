"""Shared helpers: load the index and the model, keyword search, vector search, metrics."""
import json
import os
import re
from pathlib import Path

import numpy as np
from rank_bm25 import BM25Okapi

ROOT = Path(__file__).resolve().parent.parent
INDEX = Path(os.environ.get("MEDSEARCH_INDEX", ROOT / "index"))
MODEL_NAME = "google/embeddinggemma-biomed"
URL = "http://127.0.0.1:8765"

# "No good match" is shown when the best article AND the best scan caption are both below these.
MATCH_CUTOFF = 0.75
SCAN_CUTOFF = 0.76


# ---------- text ----------

_TOKEN = re.compile(r"[a-z0-9]+")
STOP_WORDS = set(
    "a an the of and or in on at to for with by is are was were be this that these those from as it its "
    "what how who which when where why do does can i my your you he she they them their there".split()
)

# Last words of NIH topics that need "What are" instead of "What is".
PLURAL = set(
    "disorders infections tumors diseases injuries syndromes problems cysts bites neoplasms scars seizures "
    "malformations errors hiccups defects thalassemias arthropathies sores bruises stones malignancies "
    "disabilities anomalies moles burns pinworms adhesions osteochondromas gallstones calluses astrocytomas "
    "phobias hemorrhoids fistulas cramps".split()
)

# Names whose accented letters were lost in the source file.
LOST_ACCENTS = {
    "Sjgren": "Sjögren",
    "Mntriers": "Ménétrier's",
    "Mntrier": "Ménétrier",
    "Guillain-Barr ": "Guillain-Barré ",
    "Mnire": "Ménière",
    "Waldenstrm": "Waldenström",
    "Schnlein": "Schönlein",
    "Mllerian": "Müllerian",
    "Legg-Calv-": "Legg-Calvé-",
    "Szary": "Sézary",
}


def tokenize(text):
    return [t for t in _TOKEN.findall(text.lower()) if t not in STOP_WORDS]


def nice_question(question):
    """The NIH question in natural wording. The stored original is never changed."""
    q = re.sub(r"[\s?]+$", "", question.strip())
    for broken, fixed in LOST_ACCENTS.items():
        q = (q + " ").replace(broken, fixed).rstrip()
    q = re.sub(r"(?<=.)What I need to know about ", "", q)  # a booklet title pasted into the question
    match = re.match(r"What is \(are\) (.*)", q)
    if match:
        topic = match[1]
        last_word = re.sub(r"\s*\(.*?\)$", "", topic).split()[-1].lower()
        plural = last_word in PLURAL and " with " not in topic
        q = ("What are " if plural else "What is ") + topic
    return q[0].upper() + q[1:] + "?"


def sentences(text):
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9(])|\s{3,}|\n+", text)
    return [s.strip(" -") for s in parts if len(s.split()) > 2]


# ---------- index and model ----------

def load_json(name):
    with open(INDEX / name, encoding="utf-8") as f:
        return json.load(f)


def load_index():
    """Vectors and records made by the Colab notebook. Optional files come back as None."""
    if not (INDEX / "manifest.json").exists():
        raise SystemExit(f"No index found in {INDEX}. Follow the setup steps in README.md first.")
    data = {}
    for name in ("img_emb", "cap_emb", "capq_emb", "psg_emb", "q_emb", "base_psg_emb", "base_q_emb", "title_emb"):
        path = INDEX / f"{name}.npy"
        data[name] = np.load(path) if path.exists() else None
    data["images"] = load_json("images.json")
    data["passages"] = load_json("passages.json")
    data["eval"] = load_json("eval_queries.json")
    data["manifest"] = load_json("manifest.json")
    return data


def load_model():
    """The biomedical model on the CPU. Set HF_HUB_OFFLINE=1 first to forbid any download."""
    import torch
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(
        MODEL_NAME,
        device="cpu",
        model_kwargs={"dtype": torch.float32},
        config_kwargs={"audio_config": None},
    )


# ---------- vectors ----------

def truncate(x, dim):
    """Matryoshka truncation: keep the first `dim` numbers and rescale to length 1."""
    y = x[..., :dim].astype(np.float32)
    return y / np.linalg.norm(y, axis=-1, keepdims=True)


def with_titles(text, title, weight=0.25):
    """One vector per article: 75% text, 25% title.

    Used by the app, but never by the 500-question evaluation, whose questions ARE the titles."""
    v = (1 - weight) * text + weight * title
    return (v / np.linalg.norm(v, axis=1, keepdims=True)).astype(np.float32)


def top_k(scores, k):
    top = np.argpartition(-scores, min(k, len(scores) - 1))[:k]
    top = top[np.argsort(-scores[top])]
    return top, scores[top]


def rrf(rankings, k=60, top=10):
    """Reciprocal Rank Fusion of several lists of ids."""
    score = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking):
            score[item] = score.get(item, 0.0) + 1.0 / (k + rank + 1)
    return sorted(score, key=score.get, reverse=True)[:top]


class BM25Index:
    """Keyword search."""

    def __init__(self, texts):
        self.bm25 = BM25Okapi([tokenize(t) for t in texts])

    def scores(self, query):
        return self.bm25.get_scores(tokenize(query))

    def rank(self, query, k):
        return top_k(self.scores(query), k)


# ---------- metrics ----------

def metrics_from_ranks(ranks, ks=(1, 5, 10)):
    """ranks: 0-based rank of the one right answer per question (np.inf if it was not found)."""
    ranks = np.asarray(ranks, dtype=float)
    out = {f"R@{k}": float((ranks < k).mean()) for k in ks}
    out["MRR@10"] = float(np.where(ranks < 10, 1.0 / (ranks + 1), 0).mean())
    out["nDCG@10"] = float(np.where(ranks < 10, 1.0 / np.log2(ranks + 2), 0).mean())
    return out
