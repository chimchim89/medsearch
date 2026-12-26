# MedSearch

Offline medical search. Type a description or give it a scan, and it finds matching radiology images and NIH articles by meaning. It runs on your laptop CPU.

It uses [EmbeddingGemma for Biomedicine](https://huggingface.co/google/embeddinggemma-biomed) to index 3,000 scans from ROCOv2 and 5,000 articles from MedQuAD.

[Demo video](https://x.com/achalllll/status/2136563223533150493)

This is a research demo. Don't use it for medical decisions.

## Setup

You need Python 3.12, a Hugging Face account and a Google account. Setup takes about an hour, mostly waiting.

1. Accept the terms on the [model page](https://huggingface.co/google/embeddinggemma-biomed).
2. Open `notebooks/build_index_colab.ipynb` in [Colab](https://colab.research.google.com) with a T4 GPU. Add your Hugging Face read token as a secret named `HF_TOKEN` and run all cells. It downloads `medsearch_index.zip`.
3. Unzip it into a folder named `index` in this repo. `index/manifest.json` should exist.
4. Install. On Windows, use Command Prompt, because PowerShell can block the activate step:

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
hf auth login
python -m medsearch.setup_index
```

On Mac or Linux, activate with `source .venv/bin/activate`.

`setup_index` downloads the model (1.5 GB) and embeds the article titles. It takes 15 to 25 minutes on an 8 GB laptop. If you stop it, run it again and it continues.

## Run

With the environment activated:

```
python -m medsearch.server
```

Open http://127.0.0.1:8765. On Windows you can double-click `start_medsearch.bat` instead.

Only tested on Windows 11.

## Results

500 NIH questions, 5,000 articles, one correct article per question.

| Method | Correct first | In top 10 |
|---|---|---|
| BM25 | 46.6% | 86.6% |
| BM25 + EmbeddingGemma Biomedicine (RRF) | 57.8% | 91.4% |
| EmbeddingGemma Biomedicine (used here) | 71.6% | 95.6% |
| EmbeddingGemma 300M | 74.4% | 95.4% |

The difference between the two EmbeddingGemma models is not significant (95% interval: -1.0 to +6.4 points). I use the biomedical one because it also handles images.

To reproduce: `python -m evaluation.evaluate`. The 300M row also needs access to [embeddinggemma-300m](https://huggingface.co/google/embeddinggemma-300m) before you run the notebook. Without it, that row is skipped.

## How it works

- Scans, captions and articles are embedded once on Colab, 768 numbers each.
- Your query is embedded on the laptop and compared with all of them by cosine similarity.
- Articles are ranked by 75% text and 25% title. Scans are ranked by caption, or by image if you pick "Pixels".
- The 3D map is UMAP. Each type is centred first, because the model puts images and text in [separate regions](https://arxiv.org/abs/2203.02053). Positions are approximate. The "True distance" view is exact.
- The server listens on 127.0.0.1 only and loads the model with downloads turned off.

## Limitations

- On 90 everyday questions written for this project, the first result was on the right topic 70% of the time.
- The 500 test questions follow templates ("What are the treatments for X?"), so they are easier than real ones.
- Ranking by image is weak for short text queries.
- The "No good match" warning misses some unrelated queries.

## Code

- `medsearch/`: server, web page, index setup and map
- `medsearch/prebuilt/`: finished map and scores
- `notebooks/`: builds the index
- `evaluation/`: experiments behind the numbers above
- `checks/`: tests for the running app

Set `MEDSEARCH_INDEX` to keep the index in another folder.

## License

The code is MIT. The model and data have their own terms:

- Model: [Health AI Developer Foundations](https://developers.google.com/health-ai-developer-foundations/terms)
- Scans and captions: [ROCOv2](https://huggingface.co/datasets/eltorio/ROCOv2-radiology), CC BY-NC-SA 4.0, non-commercial. This also covers the map in `medsearch/prebuilt/`.
- Articles: [MedQuAD](https://github.com/abachaa/MedQuAD), CC BY 4.0, from [this copy](https://huggingface.co/datasets/keivalya/MedQuad-MedicalQnADataset)

No scans, captions or article texts are included in this repo.
