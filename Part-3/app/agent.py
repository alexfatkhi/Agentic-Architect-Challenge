"""Agent core: configuration, calculator tool, document parsing, and reasoning loop.

Agentic loop: the model decides to use a tool -> the tool runs -> the result is
returned to the model -> the model keeps reasoning until a final answer.
"""

import ast
import io
import json
import operator
import os
import pathlib
import re
import time

from dotenv import load_dotenv
from openai import APIConnectionError, APIStatusError

# --- Configuration (from .env) ---
APP_DIR = pathlib.Path(__file__).parent      # app/ folder
BASE_DIR = APP_DIR.parent                     # project root
WEB_DIR = BASE_DIR / "web"                     # index.html, style.css, script.js
DATA_DIR = BASE_DIR / "data"                   # sample_document.md
load_dotenv(BASE_DIR / ".env")
API_KEY = os.environ.get("MOONSHOT_API_KEY", "")
BASE_URL = os.environ.get("MOONSHOT_BASE_URL", "https://api.moonshot.ai/v1")
MODEL = os.environ.get("MODEL", "kimi-k2.6")
PORT = int(os.environ.get("PORT", "8600"))
MAX_TOKENS = int(os.environ.get("MAX_TOKENS", "1024"))
MAX_UPLOAD_BYTES = int(os.environ.get("MAX_UPLOAD_BYTES", str(8 * 1024 * 1024)))
MAX_BODY_BYTES = int(os.environ.get("MAX_BODY_BYTES", str(12 * 1024 * 1024)))
MAX_HISTORY_MESSAGES = int(os.environ.get("MAX_HISTORY_MESSAGES", "40"))
RETRY_ATTEMPTS = int(os.environ.get("RETRY_ATTEMPTS", "4"))
LOG_DIR = BASE_DIR / "logs"

_BUSY_STATUS = {429, 500, 502, 503, 529}


# ==================== Tool: safe calculator ====================

# Use AST (not eval) for safety: only arithmetic operators are executed.
_BINOPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod, ast.Pow: operator.pow,
}
_UNARY_OPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}


class CalculatorError(ValueError):
    """Invalid / disallowed expression."""


def calculate(expression: str) -> float:
    """Safely evaluate arithmetic. Rejects anything but numbers & operators."""
    def _eval(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
            return _BINOPS[type(node.op)](_eval(node.left), _eval(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
            return _UNARY_OPS[type(node.op)](_eval(node.operand))
        raise CalculatorError("disallowed element")

    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as e:
        raise CalculatorError(f"invalid syntax: {e}") from e
    return _eval(tree.body)


def _format_number(value: float) -> str:
    """Tidy a number: drop the decimal tail from float rounding."""
    rounded = round(value, 2)
    return str(int(rounded)) if rounded == int(rounded) else str(rounded)


CALCULATOR_TOOL = {
    "type": "function",
    "function": {
        "name": "calculator",
        "description": (
            "Compute an arithmetic expression precisely. MUST be used for "
            "numeric calculations (totals, tax, discounts). Do not use for non-numeric input."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "expression": {"type": "string", "description": "e.g. '28000 * 3 * 1.10'"}
            },
            "required": ["expression"],
        },
    },
}
TOOLS = [CALCULATOR_TOOL]


def run_tool(name: str, arguments: str):
    """Execute a tool. Returns (content_for_model, ui_note | None). Errors become text."""
    if name != "calculator":
        return "Error: unknown tool", None
    try:
        expression = json.loads(arguments or "{}").get("expression", "")
        tidy = _format_number(calculate(expression))
        return tidy, f"calculator: {expression} = {tidy}"
    except (CalculatorError, json.JSONDecodeError, ZeroDivisionError) as e:
        return f"Error: {e}", f"calculator failed: {e}"


# ==================== Document parsing ====================

class DocumentError(ValueError):
    """Unsupported format / unreadable document."""


def extract_text(name: str, data: bytes) -> str:
    """Extract text from an uploaded file (PDF/DOCX/TXT/MD)."""
    n = (name or "").lower()
    if n.endswith(".pdf"):
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        return "\n".join((page.extract_text() or "") for page in reader.pages).strip()
    if n.endswith(".docx"):
        import docx
        return "\n".join(p.text for p in docx.Document(io.BytesIO(data)).paragraphs).strip()
    if n.endswith((".txt", ".md")):
        return data.decode("utf-8", errors="ignore").strip()
    raise DocumentError("Unsupported format. Use PDF, DOCX, TXT, or MD.")


# ==================== Agent ====================

def build_system_prompt(document: str) -> str:
    """System prompt; direct the user to upload if there is no document yet."""
    if not (document or "").strip():
        return (
            "You are a friendly assistant. There is no document yet, ask the user "
            "to upload a file first. For numeric calculations, use the calculator tool."
        )
    return (
        "You are an assistant that answers ONLY based on the document below. Rules:\n"
        "- If the answer is not in the document, say so plainly. Do not make things up.\n"
        "- Remember earlier context (e.g. the user's name).\n"
        "- For numeric calculations, call the calculator tool (do not compute it yourself).\n"
        "- Answer in plain text WITHOUT markdown (no **, *, #, backticks). Plain characters only.\n"
        "- Answer concisely and in a friendly tone.\n\n"
        f"=== DOCUMENT (the single source of truth) ===\n{document}\n=== END OF DOCUMENT ==="
    )


def has_document(document: str) -> bool:
    return bool((document or "").strip())


def to_plain_text(text: str) -> str:
    """Strip markdown markers (**, *, __, `, #) so it renders as plain text."""
    text = re.sub(r"\*\*|__|\*|`", "", text)
    return re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.M)


def _create_with_retry(client, logger=None, **kwargs):
    """Call the model with retry + backoff when the server is busy (429/5xx/connection)."""
    last = None
    for i in range(RETRY_ATTEMPTS):
        try:
            return client.chat.completions.create(**kwargs)
        except (APIStatusError, APIConnectionError) as e:
            last = e
            busy = isinstance(e, APIConnectionError) or getattr(e, "status_code", None) in _BUSY_STATUS
            if busy and i < RETRY_ATTEMPTS - 1:
                delay = 1.5 * (i + 1)
                if logger:
                    logger.warning("LLM busy, retry %d in %.1fs", i + 1, delay)
                time.sleep(delay)
                continue
            raise
    raise last  # pragma: no cover


def run_turn(client, history, document, logger=None):
    """One agent turn (may take >1 iteration if a tool is used).

    Returns: (reply, notes, meta) — meta holds metrics for observability.
    """
    messages = [{"role": "system", "content": build_system_prompt(document)}] + list(history)
    notes = []
    meta = {"iterations": 0, "tool_calls": 0, "total_tokens": 0}

    while True:
        meta["iterations"] += 1
        resp = _create_with_retry(
            client, logger=logger, model=MODEL, messages=messages,
            tools=TOOLS, max_tokens=MAX_TOKENS,
        )
        usage = getattr(resp, "usage", None)
        if usage:
            meta["total_tokens"] += getattr(usage, "total_tokens", 0) or 0

        msg = resp.choices[0].message
        if not msg.tool_calls:
            return to_plain_text(msg.content or ""), notes, meta

        # The model decided to use a tool: record it, execute it, send the result back.
        messages.append({
            "role": "assistant", "content": msg.content or "",
            "tool_calls": [
                {"id": tc.id, "type": "function",
                 "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                for tc in msg.tool_calls
            ],
        })
        for tc in msg.tool_calls:
            meta["tool_calls"] += 1
            content, note = run_tool(tc.function.name, tc.function.arguments)
            if note:
                notes.append(note)
            if logger:
                logger.info("tool: %s -> %s", tc.function.name, content)
            messages.append({"role": "tool", "tool_call_id": tc.id,
                             "name": tc.function.name, "content": content})
