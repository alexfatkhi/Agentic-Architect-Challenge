# DocChat — Document Q&A Agent (Web UI)

An agent that answers questions based on **a single document** you upload
(PDF/TXT/DOCX/MD), complete with **conversation memory** and a **calculator tool**
that is only called when needed. The interface is **web (HTML/CSS/JS)** to make it
pleasant to use — not just a terminal.

LLM: **Kimi (Moonshot AI)** called via the `openai` SDK (OpenAI-compatible format = the *raw OpenAI API calls* option).

---

## Screenshots

**Main UI** — sidebar to upload the document, chat area on the right.

![Main UI](pic/ui.png)

**No document yet** — if you ask before uploading, the agent answers instantly (no LLM call) and asks you to upload a file first.

![No document state](pic/no-document.png)

**Answering from the document** — a normal question is answered straight from the uploaded document; no tool is used.

![Answering a question](pic/answering-question.png)

**Answering with the calculator tool** — for numeric questions the agent calls the calculator. A **🧮 Calculator** badge appears beside the answer, and the computation is shown below it.

![Answering with the calculator](pic/answering-using-calculator.png)

---

## How to run

### Mac / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app/server.py
```

### Windows (PowerShell / CMD)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app/server.py
```

Then open **http://localhost:8600** in a browser. Stop with `Ctrl + C`.

- The API key is read automatically from `.env` (already included to make testing easy).
- Mac/Linux note: if you are not using a venv, use `python3` / `python3 -m pip` (not `python`/`pip`).
- Windows note: activate the venv with `.venv\Scripts\activate` (not `source`). If PowerShell refuses with *"running scripts is disabled"*, run once `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` and activate again.
- **Do not** copy the `.venv` folder from another project — the scripts inside store absolute paths, so `pip` will error. Always create a fresh venv per project.

> ⚠️ **Security warning.** The `.env` file with the API key is **intentionally** included **for this submission only** so the reviewer can run it without setup. This is **not** correct practice — in general `.env`/credentials **must not** be pushed to a repository and should be in `.gitignore`. In a real project: keep the key in a local `.env`, do not commit it, and rotate/revoke any key that was ever exposed.

### Trying it in the UI

1. Click **Choose file (PDF, TXT, DOCX)** and pick a document (e.g. `data/sample_document.md`).
2. Try chatting:
   - *"I ordered 3 Lattes, what's the total after 10% tax?"* → the agent calls the **calculator** (a computation note appears).
   - *"My name is Alex."* then *"what did I order earlier and what's my name?"* → proves **conversation memory**.

### Running the tests

**Activate the venv first** — the tests import a module that needs packages from `requirements.txt` (e.g. `python-dotenv`, `openai`), so without the venv they fail with `ModuleNotFoundError`.

Mac / Linux:
```bash
source .venv/bin/activate
python -m unittest discover -s tests -v
```

Windows:
```powershell
.venv\Scripts\activate
python -m unittest discover -s tests -v
```

Once the venv is active (the prompt shows `(.venv)`), the `python` command is available and all packages are present. These 12 unit tests are offline — no network / API key.

---

## Core requirements (met)

| Requirement | Implementation |
|---|---|
| Open-source framework | `openai` SDK (raw API) → Kimi |
| Conversation memory | History kept in the browser & sent every turn → the agent remembers the name/context |
| Tool, called only when needed | Calculator (safe AST). The model itself decides via function calling |
| Based on 1 document | Upload 1 file: PDF / TXT / DOCX / MD |

---

## How the Success Criteria are met

**1. System Reliability (error & load tolerant)**
- Automatic retry + backoff when the LLM is busy (429/5xx/connection) — `app/agent.py::_create_with_retry`.
- Friendly error messages, not a raw traceback (e.g. "The AI server is busy…").
- Input validation: body/upload size is capped (413), broken JSON → 400, history is trimmed so the context does not balloon.
- Multi-threaded server (`ThreadingHTTPServer`) → serves several requests at once.
- Short-circuit: if there is no document yet, it answers instantly **without** calling the LLM (cheap & fast).

**2. Code Quality (modular, documented, clean)**
- Grouped by function: `app/` (backend), `web/` (UI), `tests/` (tests), `data/` (sample document).
- Every function has a short docstring; clear names; no `eval()` (the calculator uses AST for safety).

**3. Agentic Logic (reasoning + tool-use, not a plain script)**
- A real agent loop: model → decides to use a tool → tool executes → result returned → model continues reasoning → final answer (`app/agent.py::run_turn`).
- The "when to use a tool" decision is made by the model (function calling), not by an `if` in the code. For non-numeric questions, the tool is not called.

**4. Operational Thinking / AgentOps (logging, testing, observability)**
- **Logging** structured to the console + `logs/agent.log` (rotating), with a **request id** per request.
- **Observability**: each turn logs its metrics — latency, number of tool calls, iterations, tokens. There is a **`GET /health`** endpoint.
- **Testing**: 12 offline unit tests for the calculator (including rejecting dangerous input), document parsing, the tool dispatcher, and agent helpers.

---

## Observability

- Real-time logs in the console, also saved to `logs/agent.log`.
- Health check: `curl http://localhost:8600/health`.
- Example per-turn log line:
  `chat status=ok latency=11830ms tool_calls=1 iterations=2 tokens=921`

## Configuration (optional, via `.env`)

`MODEL` (default `kimi-k2.6`), `MOONSHOT_BASE_URL`, `PORT`, `MAX_UPLOAD_BYTES`, `MAX_HISTORY_MESSAGES`, `RETRY_ATTEMPTS`.
