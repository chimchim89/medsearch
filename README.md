# MedSearch

A medical search engine that runs on your laptop without internet. Nothing you type gets sent anywhere.

Describe something in plain words, like "fluid around the lungs", and it finds matching scans and NIH articles by meaning, even when they use none of your words.

- 3,000 radiology images and 5,000 NIH articles
- Search with words or with a picture
- A 3D map of the whole collection that shows where your search landed
- "Why this result?" under each result
- Runs on an 8 GB laptop with no graphics card

**[Watch the demo](https://x.com/achalllll/status/2136563223533150493)**

> This is a research demo. It is not a medical device and not medical advice.

## Results

500 NIH questions, 5,000 articles, one right answer each:

| Method | Right answer first | In the top 10 |
|---|---|---|
| Keyword search (BM25) | 46.6% | 86.6% |
| **EmbeddingGemma for Biomedicine (this app)** | **71.6%** | **95.6%** |
| Keywords + meaning, equal weights | 57.8% | 91.4% |
| General EmbeddingGemma 300M | 74.4% | 95.4% |

The general model is slightly ahead on text, but the gap is within the margin of error (95% interval: −1.0 to +6.4 points). This app uses the biomedical model because it can also search the scans.

## Set it up

You need Python 3.12, a free [Hugging Face](https://huggingface.co) account and a Google account for Colab. The one-time setup needs internet. After that, searching doesn't.

**1. Accept the model terms.** Open [embeddinggemma-biomed](https://huggingface.co/google/embeddinggemma-biomed) while logged in and accept them.

**2. Build the index on Colab.** Open `notebooks/build_index_colab.ipynb` in [Google Colab](https://colab.research.google.com), choose a T4 GPU, add a Hugging Face read token as a secret called `HF_TOKEN`, and run all cells. It takes about 25 minutes and downloads `medsearch_index.zip`.

**3. Unzip it** into a folder called `index` next to this README, so that `index/manifest.json` exists.

**4. Install and finish the setup.** On Windows:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
hf auth login
python -m medsearch.setup_index
```

On Mac or Linux, use `source .venv/bin/activate` for the second line. The last step downloads the model (about 1.5 GB) and takes 15 to 25 minutes on an 8 GB laptop. You can stop it and run it again.

**5. Start it.** Double-click `start_medsearch.bat` on Windows, or run:

```
python -m medsearch.server
```

Then open http://127.0.0.1:8765

I have only run this on Windows 11. If something breaks on Mac or Linux, please open an issue.

## How it works

1. The model turns every scan, caption and article into 768 numbers that describe its meaning. That happens once, on Colab.
2. Your search is turned into 768 numbers on your laptop.
3. The app compares them with all the others and shows the closest.

Articles are ranked by 75% text and 25% title. Scans are ranked by their captions, or by the picture itself if you choose "Pixels" under Advanced.

**The map.** Models like this one place pictures and text in separate regions ([the modality gap](https://arxiv.org/abs/2203.02053)), so a plain map shows file types instead of topics. The map here [removes each type's average](https://arxiv.org/abs/2507.19054) and gives every item neighbours of every type before running UMAP. A scan's own caption is among its 50 nearest of 3,000 captions 68% of the time, against 2.5% before. A 3D map can still only approximate 768 numbers, so **True distance** shows the exact distance from your search to every dot.

**Privacy.** The server only listens on your own computer, and the model is loaded with downloads forbidden. The badge counts the app's open internet connections every 2 seconds. It is an indicator, not a security audit. To test it, turn off your Wi-Fi and search.

## What it can't do

- It gets things wrong. On 90 everyday questions I wrote myself, the right topic came first about 7 in 10 times.
- The 500 test questions follow a template ("What are the treatments for X?"), so they are easier than real ones.
- Searching by pixels alone is weak for short searches. Captions work much better.
- The "No good match" warning misses some off-topic searches, mostly random letters.
- "Why this result?" can take several seconds on long articles.
- The search examples on the home screen were chosen because they work well.

## What's in here

| Folder | What it does |
|---|---|
| `medsearch/` | The app, the setup, and the code that draws the map |
| `medsearch/prebuilt/` | The finished map and scores. Positions, labels, scores and six example NIH questions |
| `notebooks/` | Builds the index on Colab |
| `evaluation/` | Reproduces the numbers above |
| `checks/` | Tests that the running app is correct |

Run any script from this folder, for example `python -m evaluation.evaluate` or `python -m checks.check_server`. The checks need the app running, except `check_map`.

Set the `MEDSEARCH_INDEX` environment variable to keep the index somewhere else.

## Licences

- **Code:** MIT, see [LICENSE](LICENSE).
- **Model:** [Health AI Developer Foundations terms](https://developers.google.com/health-ai-developer-foundations/terms).
- **Scans and captions:** [ROCOv2](https://huggingface.co/datasets/eltorio/ROCOv2-radiology), CC BY-NC-SA 4.0, so non-commercial use only. The ready-made map in `medsearch/prebuilt/` is made from it and has the same licence.
- **NIH articles:** [MedQuAD](https://github.com/abachaa/MedQuAD), from [this copy](https://huggingface.co/datasets/keivalya/MedQuad-MedicalQnADataset).

This repository contains no scans, captions or article texts. The notebook downloads them from the original sources.
