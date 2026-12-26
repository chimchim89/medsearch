"""MedSearch server. Everything runs on this computer.

The model is loaded from the local cache with downloads forbidden, the server listens on 127.0.0.1 only,
and /api/privacy reports this program's open internet connections live.

Run with: python -m medsearch.server
"""
import os

os.environ["HF_HUB_OFFLINE"] = "1"  # must be set before the model libraries are imported
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"

import io
import ipaddress
import socket
import time
from pathlib import Path

import numpy as np
import psutil
import torch
from fastapi import FastAPI, File, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image

from medsearch.common import (
    INDEX, MATCH_CUTOFF, SCAN_CUTOFF, BM25Index, load_index, load_json, load_model,
    nice_question, rrf, sentences, tokenize, top_k, truncate, with_titles,
)
from medsearch.layouts import centred

STATIC = Path(__file__).parent / "static"
DIMS = (768, 512, 256)
UPLOAD_IMAGE_TOKENS = 70  # less detail than the index (280), so uploads stay fast on a CPU
MAX_SENTENCES = 80
torch.set_num_threads(os.cpu_count())

for needed in ("title_emb.npy", "map3d.json"):
    if (INDEX / "manifest.json").exists() and not (INDEX / needed).exists():
        raise SystemExit("The index is not finished. Run: python -m medsearch.setup_index")

# ---------- load the index ----------

print("Loading index...")
DATA = load_index()
IMAGES, PASSAGES = DATA["images"], DATA["passages"]
N_DOCS = len(IMAGES) + len(PASSAGES)
ARTICLES = with_titles(DATA["psg_emb"], DATA["title_emb"])
ARTICLE_TEXT = [nice_question(p["question"]) + " " + p["text"] for p in PASSAGES]  # for keyword search
VECTORS = {
    dim: {
        "img": truncate(DATA["img_emb"], dim),
        "cap": truncate(DATA["cap_emb"], dim),
        "psg": truncate(ARTICLES, dim),
    }
    for dim in DIMS
}
CAPTION_BM25 = BM25Index([m["caption"] for m in IMAGES])
ARTICLE_BM25 = BM25Index(ARTICLE_TEXT)

# Sentence vectors for "Why this result?", prepared by setup_index.py for the home-screen searches.
_sentence_file = INDEX / "sentences.npz"
SENTENCE_VECTORS = dict(np.load(_sentence_file)) if _sentence_file.exists() else {}

# ---------- load the map ----------

POINTS = load_json("map3d.json")
XYZ = np.array([[p["x"], p["y"], p["z"]] for p in POINTS])
IS_IMAGE = np.array([p["t"] == "img" for p in POINTS])
CENTRED = np.vstack(centred({**DATA, "psg_emb": ARTICLES}))
QUERY_MEAN = {  # the constant offset of each query type
    "image": DATA["img_emb"].mean(0),
    "text": np.vstack([DATA["q_emb"], DATA["capq_emb"][::6]]).mean(0),
}

# ---------- load the model ----------

print("Loading EmbeddingGemma for Biomedicine (offline)...")
MODEL = load_model()
for module in MODEL.modules():
    processor = getattr(module, "processor", None)
    if processor is not None and hasattr(processor, "image_processor"):
        processor.image_processor.max_soft_tokens = UPLOAD_IMAGE_TOKENS
        processor.image_processor.image_seq_length = UPLOAD_IMAGE_TOKENS
        if hasattr(processor, "image_seq_length"):
            processor.image_seq_length = UPLOAD_IMAGE_TOKENS
        break


def embed_query(text):
    return MODEL.encode(text, prompt_name="SearchQuery", normalize_embeddings=True, convert_to_numpy=True)


def embed_image(image):
    return MODEL.encode([{"image": image}], normalize_embeddings=True, convert_to_numpy=True)[0]


def tiny_grey(image):
    return np.asarray(image.convert("L").resize((48, 48), Image.BILINEAR), np.float32)


print("Warming up...")
embed_query("warm up")
embed_image(Image.open(INDEX / "thumbs" / "0.jpg").convert("RGB"))
GREY_THUMBS = np.stack([tiny_grey(Image.open(INDEX / "thumbs" / f"{i}.jpg")) for i in range(len(IMAGES))])

# ---------- search ----------


def dense(query, dim, kind, k):
    return top_k(VECTORS[dim][kind] @ truncate(query, dim), k)


def good_match(query):
    """Always judged on the full 768 numbers and on article text alone, as the cutoffs were chosen."""
    best_article = (DATA["psg_emb"] @ query).max()
    best_caption = (DATA["cap_emb"] @ query).max()
    return bool(best_article >= MATCH_CUTOFF or best_caption >= SCAN_CUTOFF)


def same_picture(image):
    """The indexed scan that is this very picture (mean difference under 1.5 of 255), or None."""
    difference = np.abs(GREY_THUMBS - tiny_grey(image)).mean((1, 2))
    return int(difference.argmin()) if difference.min() < 1.5 else None


def place_on_map(query, row=None, image=False, dim=768):
    """Exact cosine distance to every point, and where the star goes.

    An indexed scan gets its own dot. Anything else goes on its closest match, once the offset between
    types is removed: captions and articles for words, scans for a picture."""
    if row is None:
        similarity = CENTRED @ (query - QUERY_MEAN["image" if image else "text"])
        similarity[~IS_IMAGE if image else IS_IMAGE] = -9
        row = similarity.argmax()
    q = truncate(query, dim)
    similarity = np.concatenate([VECTORS[dim][kind] @ q for kind in ("img", "cap", "psg")])  # map3d.json order
    return {"query_xyz": XYZ[row].tolist(), "dist": np.round(1 - similarity.astype(float), 6).tolist()}


def image_hits(ids, scores):
    return [
        {"id": int(i), "caption": IMAGES[i]["caption"], "score": round(float(s), 3), "thumb": f"/thumbs/{i}.jpg"}
        for i, s in zip(ids, scores)
    ]


def passage_hits(ids, scores):
    return [
        {
            "id": int(i),
            "title": nice_question(PASSAGES[i]["question"]),
            "text": PASSAGES[i]["text"][:400],
            "qtype": PASSAGES[i]["qtype"],
            "score": round(float(s), 3),
        }
        for i, s in zip(ids, scores)
    ]


def clean_options(dim, field):
    return dim if dim in DIMS else 768, field if field in ("cap", "img") else "cap"


# ---------- web API ----------

app = FastAPI()
app.mount("/thumbs", StaticFiles(directory=INDEX / "thumbs"), name="thumbs")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/api/search")
def search(q: str, mode: str = "dense", dim: int = 768, field: str = "cap", k: int = 8):
    """field: rank scans by their caption vectors ("cap") or by pixels only ("img")."""
    dim, field = clean_options(dim, field)
    start = time.perf_counter()
    query = embed_query(q)
    embedded = time.perf_counter()

    if mode == "bm25":
        image_ids, image_scores = CAPTION_BM25.rank(q, k)
        passage_ids, passage_scores = ARTICLE_BM25.rank(q, k)
    elif mode == "hybrid":
        image_ids = np.array(rrf([dense(query, dim, field, 50)[0], CAPTION_BM25.rank(q, 50)[0]], top=k))
        passage_ids = np.array(rrf([dense(query, dim, "psg", 50)[0], ARTICLE_BM25.rank(q, 50)[0]], top=k))
        image_scores = VECTORS[dim][field][image_ids] @ truncate(query, dim)
        passage_scores = VECTORS[dim]["psg"][passage_ids] @ truncate(query, dim)
    else:
        image_ids, image_scores = dense(query, dim, field, k)
        passage_ids, passage_scores = dense(query, dim, "psg", k)
    searched = time.perf_counter()

    return {
        "images": image_hits(image_ids, image_scores),
        "passages": passage_hits(passage_ids, passage_scores),
        **place_on_map(query, dim=dim),
        "ms_embed": round((embedded - start) * 1000),
        "ms_search": round((searched - embedded) * 1000, 2),
        "good": good_match(query),
        "n_docs": N_DOCS,
        "mode": mode,
        "dim": dim,
        "field": field,
    }


@app.get("/api/compare")
def compare(q: str, k: int = 5):
    """The same question answered by keywords and by meaning."""
    query = embed_query(q)
    return {
        "good": good_match(query),
        "bm25": {
            "passages": passage_hits(*ARTICLE_BM25.rank(q, k)),
            "images": image_hits(*CAPTION_BM25.rank(q, k)),
        },
        "dense": {
            "passages": passage_hits(*dense(query, 768, "psg", k)),
            "images": image_hits(*dense(query, 768, "cap", k)),
        },
    }


@app.post("/api/search_image")
async def search_image(file: UploadFile = File(...), k: int = 8):
    try:
        image = Image.open(io.BytesIO(await file.read())).convert("RGB")
    except (OSError, ValueError, Image.DecompressionBombError):
        return JSONResponse({"error": "not a readable image"}, 400)
    start = time.perf_counter()
    row = same_picture(image)  # already indexed: use its exact full-detail vector
    query = DATA["img_emb"][row] if row is not None else embed_image(image)
    embedded = time.perf_counter()
    return {
        "images": image_hits(*dense(query, 768, "img", k)),
        "passages": passage_hits(*dense(query, 768, "psg", k)),
        **place_on_map(query, row, image=True),
        "ms_embed": round((embedded - start) * 1000),
        "n_docs": N_DOCS,
    }


@app.get("/api/image/{i}")
def similar_images(i: int, k: int = 8):
    """Use an indexed scan as the query. Nothing is embedded again."""
    if not 0 <= i < len(IMAGES):
        return JSONResponse({"error": "no such item"}, 404)
    query = DATA["img_emb"][i]
    ids, scores = dense(query, 768, "img", k + 1)
    others = ids != i
    return {
        "images": image_hits(ids[others][:k], scores[others][:k]),
        "passages": passage_hits(*dense(query, 768, "psg", k)),
        **place_on_map(query, i),
        "query_image": image_hits([i], [1.0])[0],
        "n_docs": N_DOCS,
    }


@app.get("/api/map")
def map_points():
    return FileResponse(INDEX / "map3d.json")


@app.get("/api/meta")
def meta():
    return {
        "images": [m["caption"] for m in IMAGES],
        "passages": [nice_question(p["question"]) for p in PASSAGES],
    }


@app.get("/api/item/{kind}/{i}")
def item(kind: str, i: int):
    """The full original record behind one dot."""
    if kind == "psg" and 0 <= i < len(PASSAGES):
        passage = PASSAGES[i]
        return {"title": nice_question(passage["question"]), "text": passage["text"], "source": "MedQuAD (NIH)"}
    if kind in ("img", "cap") and 0 <= i < len(IMAGES):
        image = IMAGES[i]
        return {
            "title": POINTS[i]["g"],
            "text": image["caption"],
            "source": image["image_id"],
            "thumb": f"/thumbs/{i}.jpg",
        }
    return JSONResponse({"error": "no such item"}, 404)


def sentence_vectors(i, texts):
    """New vectors are kept in memory only, so what you open is never written to disk."""
    key = str(i)
    if key not in SENTENCE_VECTORS:
        SENTENCE_VECTORS[key] = MODEL.encode(
            texts, prompt_name="Document", normalize_embeddings=True, convert_to_numpy=True, batch_size=16
        )
    return SENTENCE_VECTORS[key]


@app.get("/api/why/{kind}/{i}")
def why(kind: str, i: int, q: str, dim: int = 768, field: str = "cap", fast: bool = False):
    """Evidence for one result: its rank by meaning and by keywords, the words it shares with the query and,
    for articles, the closest sentence. fast=1 skips the sentence."""
    is_article = kind == "psg"
    if kind not in ("img", "psg") or not 0 <= i < len(PASSAGES if is_article else IMAGES):
        return JSONResponse({"error": "no such item"}, 404)
    dim, field = clean_options(dim, field)
    query = embed_query(q)
    text = ARTICLE_TEXT[i] if is_article else IMAGES[i]["caption"]
    vectors = VECTORS[dim]["psg" if is_article else field]
    similarity = vectors @ truncate(query, dim)
    keyword = (ARTICLE_BM25 if is_article else CAPTION_BM25).scores(q)
    shared = sorted(set(tokenize(q)) & set(tokenize(text)))
    out = {
        "n": len(similarity),
        "rank": int((similarity > similarity[i]).sum()) + 1,
        "keyword_rank": int((keyword > keyword[i]).sum()) + 1 if shared else None,
        "shared": shared,
    }
    if is_article and not fast:
        body = PASSAGES[i]["text"]
        all_sentences = sentences(body) or [body]
        read = all_sentences[:MAX_SENTENCES]
        closest = (truncate(sentence_vectors(i, read), dim) @ truncate(query, dim)).argmax()
        out.update(sentence=read[int(closest)], read=len(read), total=len(all_sentences))
    return out


@app.get("/api/results")
def results():
    return FileResponse(INDEX / "results.json")


@app.get("/api/fields")
def fields():
    return FileResponse(INDEX / "field_test.json")


def has_route():
    """Is there a route to the internet? connect() on a UDP socket only picks a route: no packet is sent."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))
            return not s.getsockname()[0].startswith("127.")
        except OSError:
            return False


@app.get("/api/privacy")
def privacy():
    """This program's connections to any address outside this computer and its local network, right now."""
    external = []
    for connection in psutil.Process().net_connections(kind="inet"):
        if connection.raddr:
            ip = ipaddress.ip_address(connection.raddr.ip)
            if not (ip.is_loopback or ip.is_private or ip.is_link_local):
                external.append(f"{connection.raddr.ip}:{connection.raddr.port}")
    return {"external_connections": len(external), "details": external, "laptop_online": has_route()}


if __name__ == "__main__":
    import uvicorn

    print("MedSearch is ready: http://127.0.0.1:8765")
    uvicorn.run(app, host="127.0.0.1", port=8765, log_level="warning")
