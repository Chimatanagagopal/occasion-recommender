<div align="center">

# 🎁 GiftWise

### Occasion-based product recommendations you can explain

Type an occasion like *"Wedding"*, *"Diwali"* or even *"baby naming ceremony"* and get a ranked list of gifts, each with the reason it was recommended.

[![CI](https://github.com/Chimatanagagopal/occasion-recommender/actions/workflows/ci.yml/badge.svg)](https://github.com/Chimatanagagopal/occasion-recommender/actions/workflows/ci.yml)
![React](https://img.shields.io/badge/Frontend-React%20%2B%20Vite%20%2B%20Tailwind-61dafb)
![Python](https://img.shields.io/badge/Backend-FastAPI-009688)
![Vectors](https://img.shields.io/badge/Vector%20index-FAISS%20%7C%20Pinecone-000000)
![Docker](https://img.shields.io/badge/Deploy-Docker-2496ed)

</div>

---

## Overview

Product text rarely mentions occasions. In this catalog the word "wedding" hardly appears, yet a wedding shopper wants jewellery, couple gifts and hampers. A plain keyword search finds almost nothing.

GiftWise handles this with a **hybrid ranker**: keyword search (BM25), semantic search over sentence embeddings, and occasion-to-category fit are combined. Products named for a *different* festival are demoted, near-duplicates are filtered out, and every result carries a plain-language reason such as *"Fits Wedding: Jewellery category"*.

**Measured result:** on 17 hand-labelled queries the final system scores P@5 **0.76**, against 0.14 for the naive first version and 0.54 for keyword search alone (see [Results](#results), including the limits of that evaluation).

**Runs anywhere:** no API keys are needed. Pinecone is an optional vector backend; the app uses a local FAISS index by default and falls back to it automatically if Pinecone or the embedding model is unavailable.

## Screenshots

| Home | Wedding results | Christmas results + filters |
| --- | --- | --- |
| ![Home](docs/screenshots/home.png) | ![Wedding](docs/screenshots/wedding-results.png) | ![Christmas](docs/screenshots/christmas-results.png) |

## Key features

- **Understands messy input:** typos (`birthdy`), aliases (`b'day`, `Rakhi`) and occasions it was never told about (matched by meaning, and shown as "understood as…" in the UI)
- **Hybrid ranking:** keyword + semantic + category fit, with penalties and diversity (MMR)
- **Explainable results:** a match label (Strong, Good or Weak), reasons on each card, and a signal breakdown in the quick-view dialog
- **14 featured occasions:** Birthday, Wedding, Anniversary, Diwali, Holi, Christmas, Valentine's Day, Baby Shower, Housewarming, Engagement, Mother's Day, Raksha Bandhan, Office Party, Farewell (more are understood, e.g. Retirement, Graduation)
- **Filters and sorting:** match quality, category with counts, price range (INR), in-stock only, saved only; sort by best match or price
- **Saved items** with a live counter (stored in the browser)
- **Graceful degradation:** designed fallback tiles when product images fail, local search if the AI model or Pinecone is down
- **Accessible UI:** labelled controls, keyboard-friendly dialogs, focus management, reduced-motion support
- **One-command run** with Docker Compose or the run scripts

## Architecture

```mermaid
flowchart LR
    U[User] --> F[React + Tailwind UI]
    F -->|POST /api/recommend| B[FastAPI backend]
    B --> O[Occasion resolver<br/>alias, typo, semantic fallback]
    O --> L[BM25 keyword search]
    O --> E[Sentence embeddings]
    E --> V[(Vector index<br/>FAISS or Pinecone)]
    L --> R[Hybrid ranker<br/>signals, penalties, MMR]
    V --> R
    R -->|ranked products + reasons| F
    D[(products.json<br/>cleaned at startup)] -.->|embedded and indexed<br/>automatically, cached on disk| V
```

### How a search works

1. **Startup (automatic):** the catalog is loaded and cleaned, product text is embedded with `all-MiniLM-L6-v2` (cached on disk), and the vectors are loaded into the vector index. There is no separate indexing step to run.
2. **Understand the occasion:** the text is matched by name, alias or typo; if nothing matches, it is compared by meaning with the known occasions. Truly unknown text stays unknown.
3. **Retrieve candidates:** BM25 keyword hits, nearest vectors, and products from categories that suit the occasion.
4. **Score each candidate** on semantic similarity, keyword score, category fit and whether the title names the occasion.
5. **Adjust and diversify:** products named for a different festival (a Holi hamper for Diwali) are demoted, low-quality and out-of-stock items slightly; MMR plus a same-category penalty avoids near-duplicates; weak matches are dropped.
6. **Explain:** every result gets reasons and a strength label. The UI shows them on the card and in the quick-view dialog.

### Ranking signals

| Signal | What it captures | Source |
| --- | --- | --- |
| Semantic | Meaning, e.g. "romantic" is close to "couple gifts" | `all-MiniLM-L6-v2` embeddings in FAISS or Pinecone |
| Keyword | Exact words, e.g. "Diwali" in a title | BM25 |
| Category fit | Which product categories suit the occasion | Optional hand-written boosts in `occasions.json`; otherwise computed from category embeddings |
| Title match | The product is named for the occasion | Whole-phrase title match |

Weights and thresholds are settings in `backend/app/core/config.py`. Price is not a ranking signal; it is used for display, sorting and filtering.

## Quick start

The first run downloads CPU-only PyTorch and a ~90 MB embedding model, so allow a few minutes and an internet connection.

### Option 1: run script

```powershell
# Windows (PowerShell)
git clone https://github.com/Chimatanagagopal/occasion-recommender.git
cd occasion-recommender
.\scripts\run.ps1
```

```bash
# macOS / Linux
git clone https://github.com/Chimatanagagopal/occasion-recommender.git
cd occasion-recommender
bash scripts/run.sh
```

Open <http://localhost:8000>. The built React app is served by the API itself, so there is one server and one port.

### Option 2: Docker

```bash
docker compose up --build
```

The image builds the UI, pre-downloads the model and pre-computes the embeddings, so the container starts quickly with no `.env` and no network. GitHub Actions builds this image and smoke-tests it on every push.

### Option 3: manual

Requires Python 3.12 (3.11+ should work).

```bash
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1      macOS/Linux: source .venv/bin/activate
cd backend
pip install --index-url https://download.pytorch.org/whl/cpu torch
pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env          # Windows: copy .env.example .env
uvicorn app.main:app
```

The prebuilt frontend is committed in `frontend/dist`. To work on the UI (Node 18+):

```bash
cd frontend
npm ci
npm run dev        # http://localhost:5173, proxies /api to localhost:8000
npm run build      # refreshes frontend/dist
```

### Optional: use Pinecone

Pinecone is **not required**. To use it, add both lines to `backend/.env` (never commit this file):

```
VECTOR_BACKEND=pinecone
PINECONE_API_KEY=your-key
```

The serverless index (`occasion-products`, 384 dimensions, cosine) is created on first start, and vectors are uploaded only when the catalog changes. If Pinecone cannot be reached, the app logs the reason (never the key), uses FAISS, and reports it in `/api/health`.

## Environment variables

| Variable | Default | Meaning |
| --- | --- | --- |
| `RECOMMENDER_BACKEND` | `hybrid` | `placeholder`, `bm25`, `dense` or `hybrid` |
| `VECTOR_BACKEND` | `faiss` | `faiss` or `pinecone` |
| `PINECONE_API_KEY` | empty | Only needed when `VECTOR_BACKEND=pinecone` |
| `PINECONE_INDEX` | `occasion-products` | Pinecone index name |
| `EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Embedding model |
| `W_LEX`, `MMR_LAMBDA` | `0.05`, `0.10` | Tuned with `evaluate.py --grid` |
| `UNKNOWN_MIN_SIMILARITY` | `0.35` | How strict to be about occasions the system does not know |
| `VITE_API_URL` (frontend) | empty | API base URL; empty means same origin |

`/api/health` shows which recommender and vector backend are actually in use. A value in `backend/.env` overrides the default, so check that file if the health page disagrees with what you expect. Only `.env.example` is tracked.

## API

Interactive docs are at `/docs` when the server is running.

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/api/recommend` | Ranked products for an occasion (`?debug=true` adds raw signal scores) |
| `GET` | `/api/occasions` | Featured occasions for the UI |
| `GET` | `/api/occasions/resolve?q=` | How a text was understood (occasion, method, confidence) |
| `GET` | `/api/products` | Catalog browsing (`category`, `limit`, `offset`) |
| `GET` | `/api/categories` | Category labels with counts |
| `GET` | `/api/health` | Status, recommender and vector backend in use, degraded-mode reasons |

```bash
curl -X POST http://localhost:8000/api/recommend \
  -H "Content-Type: application/json" \
  -d '{"occasion": "baby naming ceremony", "limit": 8}'
```

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/recommend `
  -ContentType "application/json" -Body '{"occasion":"Diwali","limit":8}'
```

Response (abbreviated):

```json
{
  "occasion": "baby naming ceremony",
  "total": 8,
  "understood": {"name": "Baby Shower", "matched_by": "semantic", "confidence": 0.5, "known": true},
  "results": [
    {
      "product": {"product_id": "...", "title": "Baby Shower & Newborn Gifts", "final_price": 1899.05, "...": "..."},
      "score": 0.88,
      "reasons": ["Fits Baby Shower: Milestone Gifts category", "Named for Baby Shower"],
      "explanation": {"lexical": 0.9, "dense": 0.8, "category_fit": 0.7, "title_match": 1.0, "strength": "strong"}
    }
  ]
}
```

Errors use one shape: `{"error": {"code": "...", "message": "..."}}`. The recommend endpoint is rate limited per IP.

## Results

The evaluation lives in `backend/scripts/evaluate.py`, with labels in `backend/data/eval/labels.json` and the full report in [`docs/evaluation.md`](docs/evaluation.md).

- 14 known occasions, 3 **held-out** queries that are not in the occasion file ("baby naming ceremony", "new job congratulations", "apology gift"), and 6 nonsense queries that should return nothing.
- Relevance is graded (2 = highly relevant, 1 = relevant). Metrics use the top 10 results.

| System | P@5 | nDCG@10 | MRR |
| --- | --- | --- | --- |
| Naive keyword overlap (first version) | 0.141 | 0.179 | 0.500 |
| BM25 only | 0.541 | 0.517 | 0.740 |
| Semantic only | 0.482 | 0.464 | 0.752 |
| **Hybrid (final)** | **0.765** | **0.670** | **0.873** |

| Hybrid | P@5 | nDCG@10 | MRR |
| --- | --- | --- | --- |
| Known occasions (14) | 0.857 | 0.727 | 0.964 |
| Held-out occasions (3) | 0.333 | 0.400 | 0.444 |
| Known occasions **without** hand-written boosts | 0.571 | 0.555 | 0.964 |

All six nonsense queries return an empty list.

**Ablation** (tables in `docs/evaluation.md`, measured before the final tuning round): removing category fit hurt the most, penalties helped, MMR trades a little accuracy for variety, and the keyword signal added little once the others were present, so its default weight is only 0.05. It is kept as a safety net for exact title matches and as the fallback if the model is unavailable.

Read these numbers with care; see [Known limitations](#known-limitations).

## Data handling

The task provides `products.json`, whose field names differ from the sample payload in the brief. `payload_extractor.py` follows the brief's chained `.get()` pattern with the brief's names first (`product_id` or `productId` or `id`, `title` or `name`, and so on).

- **No category names in the data.** Products carry only an opaque `categoryId`. Deriving names from product titles produced nonsense, so readable labels live in `backend/data/category_labels.json`. A payload's own `vendor_category_desc` wins if present.
- **Cleaning** (every drop is counted and logged; run `python -m app.services.catalog` from `backend/` for the report): 110 products loaded, **99 kept**. Dropped: not `ACTIVE` or not approved, placeholder or gibberish descriptions, price of 1 or less, descriptions that say nothing about the product. Three products with very short descriptions are kept and flagged low quality, so they get a small ranking penalty instead of vanishing.
- **Product images.** When I checked on 14 December 2026, the image URLs in the supplied file returned HTTP 404. The UI shows a designed fallback tile (category icon and gradient) when an image fails, and the real image whenever the link works.

## Project structure

```
occasion-recommender/
├── .github/workflows/     # CI: lint, tests, frontend build, Docker smoke test
├── backend/
│   ├── app/
│   │   ├── api/routes/    # health, products, occasions, recommend
│   │   ├── core/          # settings, logging
│   │   ├── schemas/       # Pydantic models
│   │   └── services/      # embeddings, vector_store, search, ranking, recommender, evaluation
│   ├── data/              # products.json, occasions.json, category_labels.json, eval/labels.json
│   ├── scripts/           # evaluate, compare_recommenders, check_pinecone, warm_cache
│   ├── tests/             # pytest suite
│   ├── .env.example
│   └── requirements*.txt
├── frontend/              # React + Vite + Tailwind (src/api, components, hooks, utils); dist/ is committed
├── docs/                  # evaluation.md, screenshots/
├── scripts/               # run.ps1, run.sh
├── Dockerfile
├── docker-compose.yml
└── README.md
```

## Testing and CI

```bash
cd backend && ruff check . && pytest -q                         # 123 tests; no network or model download needed
cd frontend && npm run lint && npm run test && npm run build    # 21 tests
cd backend && python -m scripts.evaluate --ablation --per-query
```

Backend tests use a fake embedder and ignore `.env`, so they behave the same on any machine. GitHub Actions runs lint, backend tests, frontend tests and the build, then builds the Docker image and checks that the running container answers the health, recommendation and page requests.

## Design decisions and trade-offs

- **Hybrid, not one method.** Keyword search is precise on exact names, semantic search handles occasions the text never mentions, and neither alone was good enough (see Results).
- **A small, optional hand-written layer.** `occasions.json` maps occasions to aliases, descriptions and, optionally, suitable categories. It improves quality (known-occasion P@5 falls from 0.86 to 0.57 without it), but the system works without it, and new products or categories need no code changes because category fit also has an automatic fallback.
- **Pinecone is optional.** At 99 products FAISS (or even NumPy) is plenty. Pinecone is supported behind the same interface to show the design scales, and it is off by default so anyone can run the project without an account.
- **Graceful degradation.** If the model cannot load, the app serves keyword plus category results and reports it in `/api/health`. If Pinecone fails, it falls back to FAISS.
- **Explainability over a bare score.** Each card says why it was recommended, and the quick-view dialog shows the signal breakdown.
- **Client-side filtering.** Filters and sorting run on the returned list, so they are instant and need no extra requests.
- **No invented features.** There is no add-to-cart or star rating, because the data has neither.

## Known limitations

- The evaluation is a small sanity check: 17 labelled queries, labelled by the author, and the final settings were tuned on the same queries, so treat the scores as indicative. The held-out occasions (P@5 0.33) show how the system behaves on occasions it was not told about.
- Some occasions have little to recommend in this 99-product catalog (for example, there are no rakhis for Raksha Bandhan).
- The image links in the supplied data return 404, so the UI mostly shows fallback tiles.
- Docker is verified by the CI smoke test on GitHub.

## Roadmap

- Held-out evaluation set labelled by a second person
- Personalisation by recipient (age, relationship, interests) and budget
- Multi-language occasion search (Hindi, Tamil)
- Click feedback to improve ranking

## AI assistance

As permitted by the brief, I used AI assistants (Claude and GitHub Copilot) to help plan and write parts of this project. I reviewed, ran and tested the code and the evaluation myself, and made the design decisions described above.

## Open-source libraries and data

Backend: [FastAPI](https://fastapi.tiangolo.com/), [Pydantic](https://docs.pydantic.dev/), [Uvicorn](https://www.uvicorn.org/), [sentence-transformers](https://www.sbert.net/) with the [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) model, [PyTorch](https://pytorch.org/) (CPU), [FAISS](https://github.com/facebookresearch/faiss), [Pinecone client](https://www.pinecone.io/), [rank-bm25](https://github.com/dorianbrown/rank_bm25), [NumPy](https://numpy.org/), [pytest](https://pytest.org/), [Ruff](https://docs.astral.sh/ruff/).
Frontend: [React](https://react.dev/), [Vite](https://vite.dev/), [Tailwind CSS](https://tailwindcss.com/), [Vitest](https://vitest.dev/), [ESLint](https://eslint.org/).

Each library is used under its own licence. The product data (`products.json`) was supplied with the assignment.

## Author

**Naga Gopal** · [LinkedIn](https://www.linkedin.com/in/naga-gopal/) · [GitHub](https://github.com/Chimatanagagopal/)

Submitted as an interview assignment. No licence file is included.