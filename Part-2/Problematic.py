"""
Part 2 - SECTION 1: "BEFORE" version (NAIVE / PROBLEMATIC)
================================================================================
Intentionally mimics a beginner pattern: WORKS on simple pages, FAILS on long
content. Each weakness is tagged [PROBLEM]. Full analysis: see README.md "Analysis".

LLM: Kimi (Moonshot AI), called directly via HTTP (requests).
================================================================================
"""

import os

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

load_dotenv()  # load KIMI_API_KEY from .env

KIMI_API_KEY = os.environ["KIMI_API_KEY"]
KIMI_API_URL = "https://api.moonshot.ai/v1/chat/completions"
MODEL = "moonshot-v1-32k"


def scrape_and_summarize_naive(url: str) -> str:
    # [PROBLEM 1] No timeout/retry/status check -> can hang / process an error page.
    response = requests.get(url)

    # [PROBLEM 2] get_text() grabs every element (script, style, nav, ads) -> dirty & token-wasteful.
    soup = BeautifulSoup(response.text, "html.parser")
    text = soup.get_text()

    # [PROBLEM 3 - BOTTLENECK] The whole text is sent in ONE call -> exceeds the
    # context window on long content (main cause of "fails on long content").
    resp = requests.post(
        KIMI_API_URL,
        headers={"Authorization": f"Bearer {KIMI_API_KEY}"},
        json={
            "model": MODEL,
            "max_tokens": 4096,  # [PROBLEM 4] No guardrail -> inconsistent summary length.
            "messages": [
                {"role": "user", "content": f"Summarize this:\n\n{text}"},
            ],
        },
    )

    return resp.json()["choices"][0]["message"]["content"]


if __name__ == "__main__":
    result = scrape_and_summarize_naive("https://en.wikipedia.org/wiki/Jakarta")
    print(result)
