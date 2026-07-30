"""
Unit tests for the core logic of Fixed.py.
Only PURE functions are tested (no network / no real API key),
so it is safe to run anywhere: `pytest -q`.
"""

import Fixed


# --- _chunk_text: basis of map-reduce ----------------------------------------

def test_chunk_short_text_stays_single():
    # Text shorter than the chunk size -> still 1 chunk.
    chunks = Fixed._chunk_text("abc", size=10)
    assert chunks == ["abc"]


def test_chunk_long_text_splits_and_intact():
    # 25 characters with size 10 -> 3 chunks (10 + 10 + 5).
    text = "x" * 25
    chunks = Fixed._chunk_text(text, size=10)
    assert len(chunks) == 3
    assert [len(c) for c in chunks] == [10, 10, 5]
    assert "".join(chunks) == text  # no characters lost


# --- _enforce_conciseness: conciseness guardrail -----------------------------

def test_guardrail_limits_sentence_count():
    text = "One. Two. Three. Four. Five."
    result = Fixed._enforce_conciseness(text)
    # Must not exceed the configured sentence limit.
    sentence_count = result.count(".") + result.count("!") + result.count("?")
    assert sentence_count <= Fixed.MAX_SUMMARY_SENTENCES


def test_guardrail_limits_word_count():
    # A single very long sentence (200 words) must be clipped to the word limit.
    text = " ".join(["word"] * 200) + "."
    result = Fixed._enforce_conciseness(text)
    word_count = len(result.replace("…", "").split())
    assert word_count <= Fixed.MAX_SUMMARY_WORDS


def test_guardrail_strips_numbering():
    text = "1. First point. 2. Second point."
    result = Fixed._enforce_conciseness(text)
    assert not result.startswith("1.")


# --- extract_main_text: clean content extraction -----------------------------

def test_extraction_removes_script_and_style():
    html = """
    <html><body>
      <script>var evil = 1;</script>
      <style>.x{color:red}</style>
      <article><p>This is the important article content.</p></article>
      <footer>copyright 2026</footer>
    </body></html>
    """
    text = Fixed.extract_main_text(html)
    assert "important article content" in text
    assert "evil" not in text
    assert "color:red" not in text


# --- _UsageTracker: cost observability ---------------------------------------

def test_usage_tracker_accumulates_tokens():
    u = Fixed._UsageTracker()
    u.record(prompt_tokens=100, completion_tokens=50)
    u.record(prompt_tokens=200, completion_tokens=25)
    assert u.calls == 2
    assert u.prompt_tokens == 300
    assert u.completion_tokens == 75
    assert u.total_tokens == 375


def test_usage_tracker_estimates_cost():
    u = Fixed._UsageTracker()
    u.record(prompt_tokens=500_000, completion_tokens=500_000)  # 1 million tokens
    # 1 million tokens * (price / 1 million) = exactly one price-per-1M.
    assert u.estimated_cost == Fixed.KIMI_PRICE_PER_1M_TOKENS
