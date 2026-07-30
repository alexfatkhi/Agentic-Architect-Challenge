# Part 2: Content Summarizer Agent

A simple agent that **fetches the content of a web page (scraping) and
summarizes it** using an LLM. Built to answer the following prompt:

> "This script is meant to scrape a website and summarize the content, but it
> fails on complex pages or long content. Identify the bottleneck, fix the
> scraping logic, and implement a guardrail to ensure the summary is concise."

LLM used: **Kimi (Moonshot AI)**, called **directly over HTTP**
(`requests`) to `api.moonshot.ai`, model `moonshot-v1-32k`. No third-party
SDK library (OpenAI/Anthropic etc.) is used.

---

## 1. How to Run

Requires **Python 3.10+**.

### Step 0 — API key

> ✅ **The API key is already provided.** The `.env` file containing `KIMI_API_KEY`
> is **intentionally committed** to GitHub so the reviewer can run it directly
> without creating their own key. So this step can be skipped — just move on to
> Step 1.
>
> ⚠️ *Note:* in a real project, secret files like `.env` **must not** be
> committed. It is done here on purpose only to make testing this submission
> easier.

If you want to use your own API key, just replace the contents of `.env`:

```
KIMI_API_KEY=sk-xxxxxxxx
```

> Get an API key from <https://platform.moonshot.ai/> (**API Keys** menu).

### Step 1 — Setup & run

The steps are the same on every OS; only the venv activation command differs. The
`venv` + `install` steps only need to be done **once**.

**macOS / Linux**
```bash
python3 -m venv .venv               # create virtual environment (once only)
source .venv/bin/activate           # activate the venv
pip install -r requirements.txt     # install dependencies (once only)

python Fixed.py                     # run the fixed version
python Problematic.py               # (optional) run the original version for comparison
```

**Windows (PowerShell / CMD)**
```bat
python -m venv .venv                REM create virtual environment (once only)
.venv\Scripts\activate              REM activate the venv
pip install -r requirements.txt     REM install dependencies (once only)

python Fixed.py                     REM run the fixed version
python Problematic.py               REM (optional) run the original version
```

> **Important:** run through the Python **inside the venv** (after activation you
> should see `(.venv)` in front of the prompt). If you use the system `python3`,
> you will hit `ModuleNotFoundError: No module named 'requests'` because the
> dependencies are installed in the venv, not the system Python.

### Changing the link (URL) to summarize

The target URL is **hardcoded** at the very bottom of each file, inside the
`if __name__ == "__main__":` block. Change it there:

- `Fixed.py` → line **293** (`target_url = "https://..."`)
- `Problematic.py` → line **50** (the argument in `scrape_and_summarize_naive("https://...")`)

```python
# example in Fixed.py
if __name__ == "__main__":
    target_url = "https://en.wikipedia.org/wiki/Jakarta"  # ← change the link here
```

### Running the tests

```bash
pytest -q
```

The tests exercise the core logic of `Fixed.py` **without needing internet / an
API key** (pure functions: guardrail, chunking, HTML extraction, token counting).
Run from this folder because the tests `import Fixed`.

### Running on another machine

**Do not move the `.venv/` folder** — a venv is tied to the OS & the path where it
was created, so recreate it on the target machine. Just bring the code files +
`requirements.txt` + `.env`, then repeat Step 1. `.env` holds the API key —
transfer it securely, not via Git.

---

## 2. File Structure

| File               | Contents                                                                       |
|--------------------|--------------------------------------------------------------------------------|
| `Problematic.py`   | The **original (naive)** version — works on simple pages, **fails** on long content. Each weakness is marked with a `[PROBLEM]` comment. |
| `Fixed.py`         | The **fixed** version — robust scraping + map-reduce + layered guardrail.       |
| `test_fixed.py`    | Unit tests for the core logic of `Fixed.py`. **No internet / API key needed.**  |
| `requirements.txt` | List of dependencies.                                                           |
| `.env`             | Holds `KIMI_API_KEY` (secret, normally not committed).                          |

Suggested reading order: `Problematic.py` → the **[Analysis](#4-analysis-bottleneck--fix-strategy)** section below → `Fixed.py`.

---

## 3. System Architecture

Core principle: **scraping does not need AI**. AI is only used in the
**summarization** step. The flow is decision-based (not a linear script):

```
  URL
   │
   ▼
┌─────────────┐   timeout + retry + HTTP status check
│ fetch_html  │   (429/5xx retried, other 4xx fail immediately)
└─────────────┘
   │  raw HTML
   ▼
┌────────────────────┐  trafilatura (primary) → BeautifulSoup fallback
│ extract_main_text  │  drop <script>/<style>/nav/footer/ads
└────────────────────┘
   │  clean text
   ▼
┌──────────────────────────────────────────────┐
│ Content < 200 characters?                     │──yes─▶ stop: page likely needs
│ (likely a JavaScript / SPA page)              │        a headless browser (clear
└──────────────────────────────────────────────┘        message)
   │ no
   ▼
┌──────────────────────────────────────────────┐
│ Pick a strategy based on content length:      │
│                                               │
│  • Short (1 chunk)   ──▶ 1 LLM call           │
│                                               │
│  • Long  (>1 chunk)  ──▶ MAP-REDUCE:          │
│       MAP    : summarize each chunk separately│
│       REDUCE : merge into 1 final summary     │
└──────────────────────────────────────────────┘
   │  raw summary
   ▼
┌──────────────────────┐  clip at sentence & word boundaries
│ _enforce_conciseness │  (conciseness guarantee, model-independent)
└──────────────────────┘
   │
   ▼
Final summary
```

**Why map-reduce?** An LLM has a limit on how much text it can accept in one
request (*context window*). Long content is split into several **chunks**, each
chunk is summarized on its own (**MAP**), then all summaries are merged and
summarized once more (**REDUCE**). This way no single call is ever overloaded.

---

## 4. Analysis: Bottleneck & Fix Strategy

### Problems in `Problematic.py`

1. **MAIN BOTTLENECK — the entire raw content is sent in one LLM call.**
   On long pages the amount of text exceeds the model's *context window* → the
   request fails / times out / cost balloons. This is the root of *"fails on long
   content"*.
2. **HTML extraction is not selective.** `soup.get_text()` also sweeps in
   `<script>`, `<style>`, nav menus, footers, and ads. Besides producing dirty
   output, this **worsens** problem #1 because tokens are wasted on junk text.
3. **Not resilient to complex pages.** Without timeout/retry and without an HTTP
   status check, the request can hang or even process an error page.
4. **No conciseness guardrail.** Output length is unbounded, so the "summary"
   can end up long and inconsistent.

### Fixes in `Fixed.py`

- **Clean content extraction** — `trafilatura` (primary path, specialized in
  extracting article content), with a *fallback* to `BeautifulSoup` that drops
  non-content tags.
- **Robust requests** — timeout, retry with *exponential backoff*, and HTTP
  status validation.
- **JavaScript (SPA) page detection** — if the extraction result is too thin
  (< 200 characters), stop with a clear message that the page likely needs a
  *headless browser* (e.g. Playwright), rather than sending empty text to the LLM
  which would produce a nonsense summary.
- **MAP-REDUCE for long content** — solves the main bottleneck (see the
  architecture above).
- **3-layer conciseness guardrail:**
  - **(a) Explicit instruction** to the model: at most N sentences / M words.
  - **(b) `max_tokens` limit** on the API request.
  - **(c) Programmatic validation** (`_enforce_conciseness`): if the output still
    exceeds the limit, it is safely clipped at a sentence/word boundary. This is
    the final guarantee that **does not depend** on the model's compliance.

---

## 5. Trade-offs Made

| Decision | Upside | Downside / limitation |
|----------|--------|----------------------|
| **Static scraping** (`requests`, no browser) | Lightweight, fast, easy to set up | Cannot handle pages that need JavaScript (SPA). Handled via thin-content detection + a clear message. |
| **Map-reduce** (instead of raising the context window / a bigger model) | Works on any model, controlled cost, less likely to hit limits | Needs several LLM calls → more requests and slightly slower. |
| **Guardrail clipped programmatically** | Conciseness guaranteed even if the model "misbehaves" | May cut the last sentence a bit abruptly if the model is very off. |
| **Calling the API via raw HTTP** (no SDK) | Minimal dependencies, transparent, easy to audit | Retry/parsing handled ourselves (already wrapped in `_call_kimi`). |
| **Fixed chunk size** (`CHUNK_CHAR_SIZE`) | Simple & predictable | Can cut mid-sentence. Good enough for summaries; the size is easy to tune in a single constant. |

---

## 6. Failure Points & Handling

| Possible failure | Handling |
|------------------|----------|
| Slow / hanging web server | `REQUEST_TIMEOUT` of 15 seconds. |
| Transient network error / rate limit (429) / server error (5xx) | Retry up to `MAX_RETRIES` with *exponential backoff*. |
| Permanent error (4xx other than 429, e.g. 404/401) | *Fail-fast* — stop immediately, don't waste time retrying. |
| JavaScript page (content not in the HTML) | Detected (< 200 characters) → stop with a clear message. |
| Empty content / extraction failure | `ValueError` with a message that names the URL. |
| Content exceeds the context window | Map-reduce keeps every call within bounds. |
| API key not set | `_call_kimi` gives a clear message on how to set it. |
| Model ignores the conciseness instruction | Guardrail layer (b) `max_tokens` + layer (c) programmatic clipping. |

---

## 7. Mapping to Success Criteria

| Criterion | Where in the code |
|-----------|-------------------|
| **System Reliability** | `fetch_html` & `_call_kimi`: timeout + retry + exponential backoff; 429/5xx retried, other 4xx fail-fast. |
| **Code Quality** | Small, modular functions, a docstring on each function, constants centralized at the top of the file, system prompt kept separate from the instruction. |
| **Agentic Logic** | A **map-reduce** pattern with branching (short → 1 call; long → map then reduce) + SPA detection — not a single linear script. |
| **Operational Thinking (AgentOps)** | Structured logging (`logging`), token-usage & cost-estimate observability (`_UsageTracker`), and unit tests (`test_fixed.py`). |
