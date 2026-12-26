"""Finish the index after unzipping medsearch_index.zip into the index folder.

Run once with: python -m medsearch.setup_index
Downloads the model on the first run. If stopped, run it again and it continues.
"""
import hashlib
import re
import shutil
from pathlib import Path

import numpy as np

from medsearch.common import INDEX, load_index, load_model, nice_question, sentences, with_titles

HERE = Path(__file__).parent
PREBUILT = HERE / "prebuilt"
STEP = 500


def fingerprint(data):
    """Hash the records in order. The prebuilt map is only valid for the same collection."""
    h = hashlib.sha256()
    for m in data["images"]:
        h.update(f"{m['image_id']}\n{m['caption']}\n".encode())
    for p in data["passages"]:
        h.update(f"{p['question']}\n{p['text']}\n".encode())
    return h.hexdigest()


def embed_titles(model, passages):
    titles = [nice_question(p["question"]) for p in passages]
    parts = INDEX / "title_parts"
    parts.mkdir(exist_ok=True)
    vectors = []
    for start in range(0, len(titles), STEP):
        file = parts / f"{start}.npy"
        if not file.exists():
            batch = titles[start : start + STEP]
            np.save(file, model.encode(batch, prompt_name="Document", normalize_embeddings=True, batch_size=32))
        vectors.append(np.load(file))
        print(f"  {min(start + STEP, len(titles))} of {len(titles)} titles", flush=True)
    vectors = np.vstack(vectors).astype(np.float32)
    assert len(vectors) == len(titles), "delete the title_parts folder and run this again"
    np.save(INDEX / "title_emb.npy", vectors)
    shutil.rmtree(parts)
    return vectors


def home_screen_searches():
    script = (HERE / "static" / "app.js").read_text(encoding="utf-8")
    block = re.search(r"const EXAMPLES = \[(.*?)\]", script, re.S)[1]
    return [a or b for a, b in re.findall(r"'([^']+)'|\"([^\"]+)\"", block)]


def prepare_sentences(model, data):
    """Embed sentences ahead of time for the example searches on the home screen."""
    queries = model.encode(home_screen_searches(), prompt_name="SearchQuery", normalize_embeddings=True)
    articles = with_titles(data["psg_emb"], data["title_emb"])
    ids = np.unique(np.argsort(-(queries @ articles.T), axis=1)[:, :8])
    texts = {i: (sentences(data["passages"][i]["text"]) or [data["passages"][i]["text"]])[:80] for i in ids}
    flat = [s for i in ids for s in texts[i]]
    vectors = model.encode(flat, prompt_name="Document", normalize_embeddings=True, batch_size=16)
    ends = np.cumsum([len(texts[i]) for i in ids])[:-1]
    np.savez(INDEX / "sentences.npz", **{str(i): v for i, v in zip(ids, np.split(vectors, ends))})


def main():
    data = load_index()
    same = fingerprint(data) == (PREBUILT / "fingerprint.txt").read_text().strip()
    for name in ("map3d.json", "results.json", "field_test.json"):
        if same and not (INDEX / name).exists():
            shutil.copy(PREBUILT / name, INDEX / name)
            print("Copied", name)

    if data["title_emb"] is None or not (INDEX / "sentences.npz").exists():
        print("Loading the model...")
        model = load_model()
        if data["title_emb"] is None:
            print("Embedding article titles...")
            data["title_emb"] = embed_titles(model, data["passages"])
        if not (INDEX / "sentences.npz").exists():
            print("Preparing the home-screen searches...")
            prepare_sentences(model, data)

    if (INDEX / "map3d.json").exists():
        print("Done. Start the app with: python -m medsearch.server")
    else:
        print("Your collection differs from the original, so it needs its own map and scores. Run:")
        print("  pip install umap-learn scikit-learn")
        print("  python -m medsearch.clusters   (topic colours, skip it if it says the groups do not match)")
        for module in ("medsearch.project_map", "evaluation.evaluate", "evaluation.short_queries"):
            print(f"  python -m {module}")


if __name__ == "__main__":
    main()
