"""Is "Why this result?" right? Ranks are compared with the search and a fresh BM25, sentences with the article.

Run with: python -m checks.check_why   (the app must be running)
"""
import time

from checks.client import get
from medsearch.common import BM25Index, load_json, nice_question, tokenize

QUESTIONS = ("fluid around the lungs", "blood clot in the lung", "how do I stop my knees hurting")


def one_space(text):
    return " ".join(text.split())


def main():
    passages = load_json("passages.json")
    texts = {
        "psg": [nice_question(p["question"]) + " " + p["text"] for p in passages],
        "img": [m["caption"] for m in load_json("images.json")],
    }
    keyword = {kind: BM25Index(t) for kind, t in texts.items()}
    times = []
    for question in QUESTIONS:
        found = get("/api/search", q=question)
        for kind, hits in (("psg", found["passages"][:5]), ("img", found["images"][:3])):
            scores = keyword[kind].scores(question)
            for rank, hit in enumerate(hits, 1):
                i = hit["id"]
                start = time.time()
                why = get(f"/api/why/{kind}/{i}", q=question)
                times.append(time.time() - start)
                shared = set(tokenize(question)) & set(tokenize(texts[kind][i]))
                assert why["rank"] == rank
                assert set(why["shared"]) == shared
                assert why["keyword_rank"] == (int((scores > scores[i]).sum()) + 1 if shared else None)
                if kind == "psg":
                    assert one_space(why["sentence"]) in one_space(passages[i]["text"])
    print(f"{len(times)} explanations correct, {sum(times) / len(times):.1f} s on average, slowest {max(times):.1f} s")


if __name__ == "__main__":
    main()
