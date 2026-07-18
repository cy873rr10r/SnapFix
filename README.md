# SnapFix

Photo-based support assistant: OCR reads a product/error code off a photo, SnapFix
looks it up directly in Contentstack, and an LLM (Mistral) answers from the matched
article. No match → LLM drafts a new article, pushed to Contentstack as an unpublished
draft for human approval. Approve → it's published and instantly answerable.

This is **structured retrieval + LLM generation**, not semantic RAG — no embeddings,
no vector store. The product/error code is the reliable identifier, so a fuzzy field
match against Contentstack does the job.

## Architecture

```mermaid
flowchart TD
    U["Customer: photo + question"] --> UI["Streamlit UI (app.py)"]
    UI --> OCR["ocr.py<br/>EasyOCR / pytesseract"]
    OCR -->|extracted text + codes| MATCH

    subgraph CS["Contentstack (real, single content type: support_article)"]
        DAPI["Delivery API<br/>published entries only"]
        MAPI["Management API<br/>create / publish / delete entries"]
    end

    MATCH["contentstack_client.find_match()<br/>fuzzy match on product_code / error_code"] -->|fetch published| DAPI
    MATCH -->|match found| ANSWER["answer_generator.py<br/>Mistral: article -> grounded answer"]
    ANSWER --> UI

    MATCH -->|no match: gap flagged| DRAFT["draft_generator.py<br/>Mistral: OCR + question -> new article JSON"]
    DRAFT -->|create unpublished entry| MAPI
    MAPI --> REVIEW["Pending Review tab<br/>(fetch_pending_drafts)"]
    REVIEW -->|human clicks Approve| PUBLISH["publish_entry() via Management API"]
    PUBLISH --> DAPI
    REVIEW -->|human clicks Reject| DELETE["delete_entry() via Management API"]

    UI --> U
```

**Two loops through the same store:**
- **Ask loop (read path):** photo → OCR → fuzzy match against Contentstack's *published* entries (Delivery API) → Mistral turns the matched article into a grounded answer.
- **Self-healing loop (write path):** no match → Mistral drafts a new article → pushed to Contentstack as an **unpublished** entry (Management API) → sits in Pending Review until a human approves → publish call moves it into the Delivery API's published set → it's now findable on the next ask.

**File map:**
| File | Responsibility |
|---|---|
| `app.py` | Streamlit UI — Ask tab, Pending Review tab, sidebar status |
| `ocr.py` | Image → text (EasyOCR, falls back to pytesseract) |
| `contentstack_client.py` | Delivery API reads, Management API writes, fuzzy match, connection test |
| `answer_generator.py` | Mistral: matched article → grounded natural-language answer |
| `draft_generator.py` | Mistral: OCR text + question → structured draft article JSON |
| `seed_data.py` | One-time push of published seed articles |
| `make_sample_images.py` | Generates OCR test images (match + gap cases) |

Why no vector store: the product/error code is already a reliable, exact-ish identifier, so a
fuzzy field match against a handful of Contentstack entries is sufficient and removes an entire
subsystem (embeddings, vector DB, sync/re-embed pipeline) from the 3-hour build.

## 1. Contentstack setup (do this first — highest risk, least flexible part)

1. Create a free account/stack at [contentstack.com](https://www.contentstack.com) if you
   don't have one, and note which **region** the stack lives in (NA / EU / Azure NA / Azure EU
   — shown in the stack URL / settings).
2. In the stack, create a content type:
   - **Name**: `Support Article`
   - **UID**: `support_article` (must match exactly — the app hardcodes this UID by default,
     override via `CONTENTSTACK_CONTENT_TYPE` in `.env` if you name it differently)
   - **Fields**:
     | Field name | UID | Type |
     |---|---|---|
     | Title | `title` | Text (this is Contentstack's built-in title field) |
     | Body | `body` | Multi-line text |
     | Product Code | `product_code` | Text |
     | Error Code | `error_code` | Text |
     | Version | `version` | Number |
3. Grab your credentials from **Settings > Tokens**:
   - **API Key** (stack-level, shown in Settings > Stack)
   - **Delivery Token** — create one scoped to your environment (e.g. `development`)
   - **Management Token** — create one with read+write scope
4. Note the **environment** name you're publishing to (e.g. `development`).
5. Copy `.env.example` to `.env` and fill in everything, including `CONTENTSTACK_REGION`
   (`NA`, `EU`, `AZURE_NA`, or `AZURE_EU`).

### Verify read + write access

```bash
pip install -r requirements.txt
python contentstack_client.py
```

This runs a real smoke test: fetches published entries via the Delivery API, creates a
throwaway draft entry via the Management API, then deletes it. Fix any credential issues
before moving on — everything else depends on this working.

## 2. Get a Mistral API key

Sign up at [console.mistral.ai](https://console.mistral.ai), create an API key, and set
`MISTRAL_API_KEY` in `.env`. No local model runtime (Ollama etc.) is needed.

## 3. Seed the knowledge base

```bash
python seed_data.py
```

Pushes 9 published `support_article` entries for a fictional PX-series printer line.
A few codes (`PX-720/E-21`, `PX-200/E-19`, `PX-500/E-25`) are deliberately left
un-seeded — they exist only in the sample test images, to trigger the auto-draft path.

## 4. Generate sample test images

```bash
python make_sample_images.py
```

Writes 5 mockup "printer status screen" PNGs to `sample_images/`: 3 that match seeded
articles, 2 gap codes that don't (`match_*.png` / `gap_*.png`).

## 5. Run the app

```bash
streamlit run app.py
```

- **Ask tab**: upload one of the sample images (or your own), optionally type a question,
  click "Ask SnapFix". A `match_*` image should return an instant grounded answer with a
  cited source article. A `gap_*` image should show "no article found" and auto-draft a
  new one.
- **Pending Review tab**: approve or reject the auto-drafted article. Approving calls the
  Contentstack Management API's publish endpoint on that entry.
- Re-ask the same gap image after approving — it now matches and answers instantly, citing
  the article you just approved.

## Notes

- Delivery API only ever serves **published** content by default — that's Contentstack's
  built-in governed-content guarantee, and it's why "no match" is a meaningful signal
  rather than a search-quality problem.
- Matching is fuzzy-field matching (`rapidfuzz`) on `product_code`/`error_code`, not
  semantic search — intentional simplification, see the pitch note above.

## Out of scope (roadmap, not built)

- Real webhook-triggered sync (Delivery API is queried live on every ask instead)
- Query clustering / frequency threshold before drafting (drafts on first failure)
- Customer-specific personalization via CRM/serial lookup
- Auth / multi-user roles
