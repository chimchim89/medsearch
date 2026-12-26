"""What should scans be ranked by: their pixels, their captions, or both? Everyday against clinical wording.

"Relevant" means the caption mentions the concept, which favours caption-based methods. A small test.
Writes field_test.json, shown on the scoreboard.

Run with: python -m evaluation.short_queries
"""
import json
import re

import numpy as np

from medsearch.common import INDEX, BM25Index, load_index, load_model, rrf, top_k

# everyday wording, clinical wording, pattern for a relevant caption
CONCEPTS = [
    (
        "collapsed lung",
        "pneumothorax",
        r"pneumothora|atelecta|lung collapse|collaps\w* (\w+ )?lung",
    ),
    (
        "fluid around the lungs",
        "pleural effusion",
        r"pleural effusion|hydrothorax|h(a)?emothorax",
    ),
    (
        "fluid around the heart",
        "pericardial effusion",
        r"pericardial effusion|tamponade",
    ),
    (
        "enlarged heart",
        "cardiomegaly",
        r"cardiomegal|enlarged (heart|cardiac)|cardiac enlargement|cardiomyopath",
    ),
    (
        "blood clot in the lung",
        "pulmonary embolism",
        r"pulmonary (thrombo)?embol",
    ),
    (
        "bulging blood vessel in the brain",
        "intracranial aneurysm",
        r"aneurysm",
    ),
    (
        "bleeding in the brain",
        "intracranial hemorrhage",
        r"h(a)?emorrhag|h(a)?ematoma",
    ),
    (
        "kidney stone",
        "nephrolithiasis",
        r"nephrolith|(renal|kidney|ureter\w*) (calcul|stone)|urolith|staghorn",
    ),
    (
        "gallbladder stones",
        "cholelithiasis",
        r"cholelith|gallstone|cholecyst",
    ),
    (
        "blocked bowel",
        "bowel obstruction",
        r"(bowel|intestin\w*) obstruct|ileus|volvulus|intussuscept",
    ),
    (
        "broken hip",
        "femoral neck fracture",
        r"(hip|femur|femoral|acetabul\w*|trochanter\w*).{0,40}fractur|fractur.{0,40}(hip|femoral|femur|acetabul)",
    ),
    (
        "liver tumour",
        "hepatocellular carcinoma",
        r"hepatocellular|\bhcc\b|(liver|hepatic).{0,30}(mass|tumou?r|lesion|metasta)",
    ),
    (
        "jaw x-ray showing teeth",
        "panoramic dental radiograph",
        r"panoram|orthopantom|periapical|molar|mandib|tooth|teeth|dental|incisor",
    ),
    (
        "baby scan during pregnancy",
        "fetal ultrasound",
        r"fetal|fetus|foetal|gestation|pregnan",
    ),
]


def main():
    data = load_index()
    captions = [m["caption"] for m in data["images"]]
    bm25 = BM25Index(captions)
    model = load_model()
    scores = {}
    for column, wording in enumerate(("lay", "clinical")):
        queries = [c[column] for c in CONCEPTS]
        vectors = model.encode(queries, prompt_name="SearchQuery", normalize_embeddings=True, convert_to_numpy=True)
        table = {"image": [], "caption": [], "image+caption": [], "bm25": []}
        for query, vector, concept in zip(queries, vectors, CONCEPTS):
            by_image = top_k(data["img_emb"] @ vector, 50)[0]
            by_caption = top_k(data["cap_emb"] @ vector, 50)[0]
            found = {
                "image": by_image[:8],
                "caption": by_caption[:8],
                "image+caption": rrf([by_image, by_caption], top=8),
                "bm25": bm25.rank(query, 8)[0],
            }
            relevant = re.compile(concept[2], re.I)
            for method, ids in found.items():
                table[method].append(sum(bool(relevant.search(captions[i])) for i in ids))
        scores[wording] = table
        print(f"\n{wording} words: average relevant scans in the top 8")
        for method, counts in table.items():
            print(f"  {method:14s} {np.mean(counts):.2f}")
    with open(INDEX / "field_test.json", "w") as f:
        json.dump({"queries": [c[:2] for c in CONCEPTS], "scores": scores}, f, indent=1)


if __name__ == "__main__":
    main()
