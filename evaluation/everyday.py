"""Test everyday questions, with and without article titles in the search.

Each question comes with a pattern for the conditions a good answer is about. A result counts as right if its
NIH title matches. The 25% title weight was chosen on SET_1 only; SET_2 was written before seeing any result on it.
Judging by titles favours a method that reads titles, so treat this as a small, rough test.

Run with: python -m evaluation.everyday
"""
import re

import numpy as np

from medsearch.common import BM25Index, load_index, load_model, nice_question, with_titles

SET_1 = {
    "how do I stop my knees hurting": r"knee|osteoarthritis|arthritis",
    "my joints are stiff every morning": r"arthritis|ankylosing|joint",
    "burning feeling in my chest after eating": r"gerd|reflux|heartburn|esophag",
    "why do I pee so often": r"bladder|urin|diabetes|prostate",
    "stones in my kidney": r"kidney stone|urolithiasis|nephrolith",
    "my skin is itchy, red and flaky": r"psoria|dermat|eczema|skin|ichthyos",
    "I can't fall asleep at night": r"insomnia|sleep",
    "I stop breathing when I sleep": r"apnea",
    "tight chest and wheezing": r"asthma|copd|bronch",
    "my child has itchy spots all over": r"chicken|varicella|measles|rash|scabies|hives|skin",
    "sudden weakness on one side of the body": r"stroke|ischemic|hemipleg|paralysis",
    "my hands shake and I can't control it": r"tremor|parkinson",
    "grandma keeps forgetting things": r"alzheimer|dementia|memory|forget|cognitive",
    "pounding headache with flashing lights": r"migraine|headache",
    "constant ringing in my ears": r"tinnitus|ear|hearing",
    "the room spins when I stand up": r"vertigo|dizz|balance|mnire|orthostatic|hypotension",
    "cloudy vision as I get older": r"cataract|macular|vision|eye",
    "high pressure in the eye": r"glaucoma",
    "bones that break easily": r"osteopor|osteogenesis|bone",
    "always thirsty and tired": r"diabet",
    "sugar problem while pregnant": r"gestational|diabetes",
    "lump in my breast": r"breast",
    "blood in my poop": r"colorectal|colon|bleeding|hemorrhoid|crohn|colitis|rectal|gi tract",
    "can't poop for days": r"constipat|bowel|encopresis",
    "loose stools after eating milk": r"lactose|diarrhea",
    "stomach hurts when I eat bread": r"celiac|gluten",
    "painful big toe": r"gout|toe",
    "tick bit me in the woods": r"tick|lyme|rocky mountain|ehrlich|anaplasm|babesi",
    "a mole that changed shape": r"melanoma|mole|skin cancer|nevus",
    "yellow eyes and skin": r"jaundice|liver|hepat|bilirubin|gilbert|cirrhosis|bile",
    "legs feel jumpy at night": r"restless",
    "numb hand from typing": r"carpal|hand|wrist|repetitive|neuropath|nerve",
    "gums bleed when I brush": r"gum|periodon|gingiv|bleeding|teeth|dental",
    "heart beats too fast or skips": r"arrhyth|fibrillation|palpitat|tachycardia|long qt|heart",
    "too much belly weight": r"obes|overweight|weight",
    "blood that won't clot properly": r"hemophilia|bleeding|willebrand|factor|clot|thrombocyt",
    "not enough red blood cells": r"anemia|thalass",
    "feeling hopeless all the time": r"depress|mood|suicid",
    "worrying about everything": r"anxi|panic|phobia",
    "baby born too early": r"premature|prematur|preterm|newborn|respiratory distress",
    "seizures in children": r"epilep|seizure|dravet|lennox",
    "legs swell and veins bulge": r"varicose|vein|venous|edema",
    "back pain that goes down the leg": r"sciatica|back|spinal|herniated|spine",
    "swollen painful appendix": r"appendic",
    "lungs damaged by smoking": r"copd|emphysema|lung|smok|bronch",
    "coughing up blood and losing weight": r"tubercul|lung|cough",
    "flu shot side effects": r"flu|influenza|vaccin",
    "pain and rash on one side of the body": r"shingles|zoster|herpes",
    "child's spine is curved": r"scolios|spine|kypho",
    "hair falling out in patches": r"alopecia|hair",
}
SET_2 = {
    "my throat hurts when I swallow": r"throat|tonsil|pharyng|strep|swallow|dysphag",
    "my nose is always blocked": r"nose|nasal|sinus|rhinit|allerg",
    "I get out of breath climbing stairs": r"copd|breath|asthma|heart|lung|pulmonary|respirat|anemia",
    "my back has been sore for weeks": r"back|spin|disc",
    "white patches on my skin": r"vitiligo|skin|tinea|leukoplak|pigment",
    "I feel sick on boats and in cars": r"motion|nausea|vertigo|travel",
    "bad breath": r"breath|halitosis|mouth|gum|periodon|dry mouth",
    "my mouth is always dry": r"dry mouth|sj|saliva|mouth",
    "I sweat too much": r"sweat|hyperhidro",
    "kid can't sit still or pay attention": r"adhd|attention|hyperactiv",
    "child doesn't talk or make eye contact": r"autis|speech|language|communication|developmental",
    "I see things less clearly far away": r"myop|nearsight|refractive|vision|eye",
    "my heart suddenly stopped": r"cardiac arrest|heart|sudden",
    "food poisoning from chicken": r"salmonel|campylobac|food|listeri",
    "bitten by a stray dog": r"rabies|animal|bite",
    "mosquito disease with fever": r"malaria|dengue|west nile|mosquito|yellow fever|zika|chikung|encephal",
    "worms in my child's stool": r"pinworm|worm|parasit|ascari|helminth|enterobi|tapeworm",
    "low thyroid making me tired": r"thyroid|hashimoto",
    "eyes bulging and losing weight": r"thyroid|graves|eye",
    "weak bladder after having a baby": r"bladder|urin|incontinen|pelvic",
    "painful periods": r"menstru|endometri|dysmenorr|premenstr|period",
    "can't get pregnant": r"infertil|pregnan|polycystic|ovar",
    "hot flashes": r"menopaus",
    "my leg is red, hot and swollen": r"cellulit|thrombo|vein|clot|leg|edema",
    "chest pain down my left arm": r"heart|angina|coronary|chest",
    "cholesterol too high": r"cholesterol|lipid|atheroscl",
    "pain in my heel when I get up": r"heel|foot|plantar",
    "face droops on one side": r"bell|facial|stroke|palsy",
    "muscles getting weaker over time": r"dystroph|muscul|muscle|myasthen|myopath|als|amyotroph|neuropath|motor neuron",
    "legs won't move after an accident": r"spinal cord|paraly|paraple",
    "born with a hole in the heart": r"heart defect|septal|congenital heart|heart",
    "extra chromosome 21": r"down syndrome|trisomy",
    "cough with thick sticky mucus since birth": r"cystic fibrosis|cilia|bronchiect|lung",
    "sores on the genitals": r"herpes|syphil|genital|sexually|hpv|chancroid|vulv|penile",
    "liver damage from drinking": r"cirrhosis|liver|alcohol|hepat",
    "tests for bowel cancer": r"colorectal|colon|rectal",
    "cancer of the blood": r"leukemia|lymphoma|myeloma|myelodys",
    "coping with cancer treatment side effects": r"cancer|chemo|radiation|fatigue|nausea|oral complic",
    "hands go white in the cold": r"raynaud",
    "can't see colours properly": r"color|achromat|cone",
}


def score(rankings, right):
    """Return the share of questions with a correct first result, and the share of the top 5 that is correct."""
    first = np.mean([right[q][ids[0]] for q, ids in rankings.items()])
    top5 = np.mean([right[q][ids[:5]].mean() for q, ids in rankings.items()])
    return first, top5


def main():
    data = load_index()
    passages = data["passages"]
    titles = [p["question"].lower() for p in passages]
    vectors = {
        "meaning, text only": data["psg_emb"],
        "meaning, title + text": with_titles(data["psg_emb"], data["title_emb"]),
    }
    keywords = {
        "keywords, text only": BM25Index([p["text"] for p in passages]),
        "keywords, title + text": BM25Index([nice_question(p["question"]) + " " + p["text"] for p in passages]),
    }
    model = load_model()
    for name, questions in (("Set 1", SET_1), ("Set 2", SET_2)):
        right = {
            q: np.array([bool(re.search(rf"\b(?:{pattern})", t)) for t in titles]) for q, pattern in questions.items()
        }
        embedded = model.encode(list(questions), prompt_name="SearchQuery", normalize_embeddings=True)
        print(f"\n{name}: {len(questions)} questions")
        rows = {n: {q: np.argsort(-(v @ e))[:20] for q, e in zip(questions, embedded)} for n, v in vectors.items()}
        rows |= {n: {q: bm25.rank(q, 20)[0] for q in questions} for n, bm25 in keywords.items()}
        for n, rankings in rows.items():
            first, top5 = score(rankings, right)
            print(f"  {n:24s} right first {first:.0%}, right in top 5 {top5:.0%}")


if __name__ == "__main__":
    main()
