"""
Part 2 - SECTION 3: "AFTER" version (FIXED + GUARDRAIL)
================================================================================
Robust scraping + map-reduce summarization + conciseness guardrail.
Fixes the weaknesses in Problematic.py (analysis: README.md). LLM: Kimi (Moonshot AI) via HTTP.

Success Criteria: reliability (timeout+retry), code quality (modular),
agentic logic (map-reduce), AgentOps (logging, token tracking, tests).
================================================================================
"""

from __future__ import annotations

import logging
import os
import re
import time
from typing import Optional

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

load_dotenv()  # load KIMI_API_KEY from .env

# AgentOps: structured logging.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("summarizer")

# Kimi configuration. Use .get() so the module is safe to import in tests without a key;
# the real validation happens in _call_kimi().
KIMI_API_KEY = os.environ.get("KIMI_API_KEY", "")
KIMI_API_URL = "https://api.moonshot.ai/v1/chat/completions"
MODEL = "moonshot-v1-32k"

REQUEST_TIMEOUT = 15          # scraping request timeout (seconds)
LLM_TIMEOUT = 60             # LLM call timeout (seconds)
MAX_RETRIES = 3              # retries on a failed request
CHUNK_CHAR_SIZE = 12_000      # chunk size for map-reduce
MAX_TOKENS_PER_CALL = 1024    # GUARDRAIL (b): output limit at the API level
MAX_SUMMARY_WORDS = 100       # GUARDRAIL: word limit of the final summary
MAX_SUMMARY_SENTENCES = 3     # GUARDRAIL: sentence limit of the final summary

# Cost estimate (observability); adjust to your Moonshot account rate.
KIMI_PRICE_PER_1M_TOKENS = 24.0  # per 1 million total tokens

SYSTEM_PROMPT = (
    "You are a web content summarization assistant. "
    "Write a dense, accurate summary with no filler. "
    "Do not add information that is not present in the source text."
)

# A reasonable User-Agent so the server does not block us outright.
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; ContentSummarizer/1.0; +https://example.com/bot)"
    )
}


class _UsageTracker:
    """AgentOps: accumulate tokens across LLM calls for cost visibility."""

    def __init__(self) -> None:
        self.calls = 0
        self.prompt_tokens = 0
        self.completion_tokens = 0

    def record(self, prompt_tokens: int, completion_tokens: int) -> None:
        self.calls += 1
        self.prompt_tokens += prompt_tokens
        self.completion_tokens += completion_tokens

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    @property
    def estimated_cost(self) -> float:
        return self.total_tokens / 1_000_000 * KIMI_PRICE_PER_1M_TOKENS

    def report(self) -> str:
        return (
            f"{self.calls} LLM call(s) | "
            f"{self.prompt_tokens} input tokens, {self.completion_tokens} output tokens "
            f"({self.total_tokens} total) | estimated cost ~ {self.estimated_cost:.4f}"
        )


def fetch_html(url: str) -> str:
    """Fetch HTML with timeout + retry + status validation (FIX #2)."""
    # Normalize schemeless URLs (e.g. "fb.com" -> "https://fb.com").
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    last_error: Optional[Exception] = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = requests.get(url, headers=_HEADERS, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()  # raise on 4xx/5xx status
            return resp.text
        except requests.RequestException as exc:
            last_error = exc
            logger.warning("Attempt %d/%d failed for %s: %s",
                           attempt, MAX_RETRIES, url, exc)
            if attempt < MAX_RETRIES:
                time.sleep(2 ** attempt)  # exponential backoff
    raise RuntimeError(
        f"Failed to fetch {url} after {MAX_RETRIES} attempts: {last_error}"
    )


def extract_main_text(html: str) -> str:
    """
    Clean main-content extraction (FIX #1 & #2).
    Primary path is trafilatura; falls back to BeautifulSoup with non-content tags removed.
    """
    try:
        import trafilatura

        extracted = trafilatura.extract(
            html, include_comments=False, include_tables=False
        )
        if extracted and extracted.strip():
            return extracted.strip()
    except ImportError:
        pass  # trafilatura not installed -> fall back below

    # Fallback: drop non-content tags, then take <article>/<main>/<body>.
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(
        ["script", "style", "nav", "footer", "header", "aside", "form", "noscript"]
    ):
        tag.decompose()

    container = soup.find("article") or soup.find("main") or soup.body or soup
    text = container.get_text(separator="\n")

    text = re.sub(r"\n\s*\n+", "\n\n", text)  # tidy up excess whitespace
    return text.strip()


def _chunk_text(text: str, size: int = CHUNK_CHAR_SIZE) -> list[str]:
    """Split long text into chunks (the basis of map-reduce)."""
    return [text[i : i + size] for i in range(0, len(text), size)]


def _call_kimi(instruction: str, text: str, usage: _UsageTracker) -> str:
    """
    A single summarization call to Kimi via HTTP.
    Reliability: timeout + retry (429/5xx retried, other 4xx fail-fast).
    Observability: record tokens into `usage`.
    """
    if not KIMI_API_KEY:
        raise RuntimeError("KIMI_API_KEY is not set. Fill in .env: KIMI_API_KEY=sk-...")

    payload = {
        "model": MODEL,
        "max_tokens": MAX_TOKENS_PER_CALL,  # GUARDRAIL (b)
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"{instruction}\n\n---\n{text}"},
        ],
    }
    headers = {
        "Authorization": f"Bearer {KIMI_API_KEY}",
        "Content-Type": "application/json",
    }

    last_error: Optional[Exception] = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = requests.post(
                KIMI_API_URL, headers=headers, json=payload, timeout=LLM_TIMEOUT
            )

            # 4xx (except 429) = permanent -> fail-fast, do not retry.
            if 400 <= resp.status_code < 500 and resp.status_code != 429:
                raise RuntimeError(
                    f"Kimi rejected the request (status {resp.status_code}): {resp.text[:200]}"
                )
            resp.raise_for_status()  # 429/5xx -> raise so it gets retried

            data = resp.json()
            u = data.get("usage", {})
            usage.record(u.get("prompt_tokens", 0), u.get("completion_tokens", 0))
            logger.info("LLM call ok | input=%d output=%d tokens",
                        u.get("prompt_tokens", 0), u.get("completion_tokens", 0))
            return data["choices"][0]["message"]["content"].strip()

        except requests.RequestException as exc:
            last_error = exc
            logger.warning("LLM call attempt %d/%d failed: %s",
                           attempt, MAX_RETRIES, exc)
            if attempt < MAX_RETRIES:
                time.sleep(2 ** attempt)  # exponential backoff

    raise RuntimeError(
        f"Failed to call Kimi after {MAX_RETRIES} attempts: {last_error}"
    )


def _enforce_conciseness(summary: str) -> str:
    """
    GUARDRAIL (c): programmatic validation — a conciseness guarantee that does not
    depend on the model's compliance. A pure function, easy to test.
    """
    # Split into sentences; strip numbering ("1. ", "2) ") and number-only fragments.
    sentences = []
    for s in re.split(r"(?<=[.!?])\s+", summary.strip()):
        s = re.sub(r"^\s*\d+[.)]\s*", "", s).strip()
        if s and not re.fullmatch(r"\d+[.)]?", s):
            sentences.append(s)

    if len(sentences) > MAX_SUMMARY_SENTENCES:  # cap the number of sentences
        sentences = sentences[:MAX_SUMMARY_SENTENCES]

    clipped = " ".join(sentences)

    words = clipped.split()  # cap the number of words as an extra layer
    if len(words) > MAX_SUMMARY_WORDS:
        clipped = " ".join(words[:MAX_SUMMARY_WORDS]).rstrip(",;:") + "…"

    return clipped


def scrape_and_summarize(url: str) -> str:
    """
    Flow (Agentic Logic — condition-based, not a linear script):
      1. Fetch HTML (timeout + retry).
      2. Extract clean content.
      3. Choose a strategy: long -> map-reduce; short -> direct.
      4. Apply the conciseness guardrail.
    """
    usage = _UsageTracker()
    logger.info("Start processing: %s", url)

    html = fetch_html(url)
    text = extract_main_text(html)

    if not text:
        raise ValueError(f"No content could be extracted from {url}")

    # Content is too thin -> likely a JavaScript-rendered page (SPA); give a clear message.
    if len(text) < 200:
        raise ValueError(
            f"Content from {url} is too small ({len(text)} characters). "
            "This page is likely rendered via JavaScript (SPA), so its "
            "content does not appear in the raw HTML. Try a static article/news URL, "
            "or use a headless browser (e.g. Playwright) for sites like this."
        )

    concise_instruction = (
        f"Summarize the following text in ONE flowing paragraph "
        f"(at most {MAX_SUMMARY_SENTENCES} sentences, around {MAX_SUMMARY_WORDS} words). "
        f"Do not use numbering or bullet points. "
        f"Focus on the core of the page, and write the summary directly without "
        f"an opening phrase like 'Summary:'."
    )

    chunks = _chunk_text(text)
    logger.info("Content %d characters -> %d chunk(s)", len(text), len(chunks))

    if len(chunks) == 1:
        # Short content: a single call is enough.
        raw_summary = _call_kimi(concise_instruction, chunks[0], usage)
    else:
        # Long content: MAP-REDUCE (FIX #3 - the core bottleneck fix).
        # MAP: summarize each chunk separately -> no single call exceeds the context window.
        partial_instruction = (
            "Summarize the following portion of text into a few dense key points."
        )
        logger.info("MAP: summarizing %d chunk(s)...", len(chunks))
        partial_summaries = [
            _call_kimi(partial_instruction, chunk, usage) for chunk in chunks
        ]

        # REDUCE: combine the partial summaries into one final summary.
        logger.info("REDUCE: combining %d partial summaries...", len(partial_summaries))
        combined = "\n\n".join(partial_summaries)
        raw_summary = _call_kimi(concise_instruction, combined, usage)

    final_summary = _enforce_conciseness(raw_summary)  # GUARDRAIL (c)
    logger.info("Done | %s", usage.report())  # observability
    return final_summary


if __name__ == "__main__":
    target_url = "https://en.wikipedia.org/wiki/Jakarta"
    try:
        summary = scrape_and_summarize(target_url)
        print("\nFINAL SUMMARY:\n" + summary)
    except Exception as exc:
        logger.error("An error occurred: %s", exc)
