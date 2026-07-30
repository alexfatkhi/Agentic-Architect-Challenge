#!/usr/bin/env python3
"""Generator for the full PDF documentation of the DocChat project.

Run:  python build_docs.py   ->  produces DocChat-Documentation.pdf
"""

from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    ListFlowable, ListItem, PageBreak, Paragraph, SimpleDocTemplate,
    Spacer, Table, TableStyle,
)

OUT = "DocChat-Documentation.pdf"

# --- Theme colors (blue/teal, matching the app) ---
BLUE = colors.HexColor("#1f6feb")
TEAL = colors.HexColor("#159e86")
GRAY = colors.HexColor("#5b6472")
LIGHT_GRAY = colors.HexColor("#eef1f5")
LINE = colors.HexColor("#d0d7de")

styles = getSampleStyleSheet()
S_TITLE = ParagraphStyle("t", parent=styles["Title"], textColor=BLUE, fontSize=26, leading=30)
S_SUB = ParagraphStyle("s", parent=styles["Normal"], textColor=GRAY, fontSize=12, alignment=TA_CENTER)
S_H1 = ParagraphStyle("h1", parent=styles["Heading1"], textColor=BLUE, fontSize=16, spaceBefore=14, spaceAfter=6)
S_H2 = ParagraphStyle("h2", parent=styles["Heading2"], textColor=TEAL, fontSize=13, spaceBefore=10, spaceAfter=4)
S_BODY = ParagraphStyle("b", parent=styles["Normal"], fontSize=10.5, leading=15, spaceAfter=5)
S_BULLET = ParagraphStyle("bl", parent=S_BODY, spaceAfter=2)
S_CELL = ParagraphStyle("c", parent=styles["Normal"], fontSize=9.5, leading=13)
S_CELL_H = ParagraphStyle("ch", parent=S_CELL, textColor=colors.white, fontName="Helvetica-Bold")
S_CODE = ParagraphStyle("code", parent=styles["Code"], fontSize=9, leading=12, textColor=colors.HexColor("#0b3d2e"))

flow = []


def h1(t): flow.append(Paragraph(t, S_H1))
def h2(t): flow.append(Paragraph(t, S_H2))
def p(t): flow.append(Paragraph(t, S_BODY))
def gap(h=4): flow.append(Spacer(1, h))


def bullets(items):
    flow.append(ListFlowable(
        [ListItem(Paragraph(t, S_BULLET), leftIndent=6) for t in items],
        bulletType="bullet", bulletColor=TEAL, start="circle", leftIndent=12,
    ))
    gap(4)


def code(text):
    """A code block on a gray background."""
    inner = Paragraph(escape(text).replace("\n", "<br/>").replace(" ", "&nbsp;"), S_CODE)
    t = Table([[inner]], colWidths=[165 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_GRAY),
        ("BOX", (0, 0), (-1, -1), 0.5, LINE),
        ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    flow.append(t)
    gap(6)


def table(header, rows, widths):
    data = [[Paragraph(escape(c), S_CELL_H) for c in header]]
    data += [[Paragraph(escape(str(c)), S_CELL) for c in r] for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BLUE),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_GRAY]),
        ("GRID", (0, 0), (-1, -1), 0.4, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    flow.append(t)
    gap(8)


# ==================== DOCUMENT CONTENT ====================

# --- Cover ---
flow.append(Spacer(1, 60))
flow.append(Paragraph("DocChat", S_TITLE))
flow.append(Spacer(1, 6))
flow.append(Paragraph("AI-based Document Q&amp;A Agent (Web)", S_SUB))
flow.append(Spacer(1, 4))
flow.append(Paragraph("Full Documentation for Beginners &amp; Software Engineers", S_SUB))
flow.append(Spacer(1, 40))
flow.append(Paragraph("Part 3: Practical Evaluation", S_SUB))
flow.append(Paragraph("LLM: Kimi (Moonshot AI) &nbsp;|&nbsp; Language: Python + HTML/CSS/JS", S_SUB))
flow.append(PageBreak())

# --- Manual table of contents ---
h1("Table of Contents")
bullets([
    "1. Project Overview", "2. Prompt Context &amp; Evaluation Criteria",
    "3. Core Concepts (for Beginners)", "4. Technologies &amp; Libraries Used",
    "5. System Architecture", "6. Full Workflow (Flow)",
    "7. How the Agentic Loop Works (Reasoning + Tool)", "8. Feature List",
    "9. File Structure &amp; Module Descriptions", "10. API Endpoints",
    "11. Security &amp; Reliability", "12. Observability / AgentOps",
    "13. Testing", "14. How to Run", "15. Example Conversation Session",
    "16. Mapping to Success Criteria", "17. Possible Future Work",
    "18. Glossary of Terms",
])
flow.append(PageBreak())

# --- 1. Overview ---
h1("1. Project Overview")
p("DocChat is a <b>simple AI agent</b> that answers questions based on "
  "<b>a single document you upload</b> (PDF, TXT, or DOCX). Users interact "
  "through a <b>web (chat) interface</b> in the browser, not a terminal, to make it "
  "easy to test.")
p("The core idea: you upload a document (for example a cafe menu or a sales report), "
  "then ask in everyday language. The AI reads that document and answers. If the "
  "question needs numeric calculation, the AI automatically uses the <b>calculator</b>. "
  "The AI also <b>remembers</b> the earlier conversation (e.g. your name).")
p("What makes it an <b>agent</b> (not just a chatbot): the AI can <b>make a "
  "decision</b> about when to use a helper (tool) and when it is enough to answer directly.")

# --- 2. Prompt Context ---
h1("2. Prompt Context &amp; Evaluation Criteria")
p("This project answers the <b>Part 3: Practical Evaluation</b> task with 4 core requirements:")
table(["Requirement", "Met with"], [
    ["Use an open-source framework", "openai SDK (raw API) calling Kimi"],
    ["Conversation memory", "History stored &amp; sent every turn; the AI remembers context"],
    ["Tool called only when needed", "Calculator; the AI decides via function calling"],
    ["Answer from 1 document", "Upload 1 PDF/TXT/DOCX file as the source"],
], [55 * mm, 110 * mm])
p("There are also the evaluation <b>Success Criteria</b>: System Reliability, Code Quality, "
  "Agentic Logic, and Operational Thinking (AgentOps). The mapping is in Section 16.")

# --- 3. Core Concepts ---
h1("3. Core Concepts (for Beginners)")
p("Before the technical part, here are the key terms used in the project:")
table(["Term", "Meaning (simple)"], [
    ["LLM", "Large Language Model — the AI 'brain' that understands &amp; generates text (here: Kimi)"],
    ["API", "How programs talk to each other over the internet. We 'call' the AI server via an API"],
    ["API key", "A secret key that is the identity &amp; permission to use the API (kept in the .env file)"],
    ["Frontend", "The part the user sees in the browser (HTML/CSS/JS)"],
    ["Backend / server", "The behind-the-scenes program that processes requests (server.py)"],
    ["Endpoint", "An address/door on the server for a specific function, e.g. /api/chat"],
    ["Tool / function calling", "The AI's ability to call functions we built (e.g. the calculator) when needed"],
    ["Agent", "An AI that can plan &amp; decide actions (use tools), not just answer"],
], [40 * mm, 125 * mm])

# --- 4. Technologies ---
h1("4. Technologies &amp; Libraries Used")
table(["Component", "Used for"], [
    ["Python 3", "The main backend language"],
    ["openai (SDK)", "Calling the LLM in OpenAI format (Kimi-compatible)"],
    ["Kimi / Moonshot AI", "The LLM provider (model kimi-k2.6)"],
    ["http.server (Python built-in)", "A web server without a heavy framework"],
    ["python-dotenv", "Reading configuration &amp; the API key from the .env file"],
    ["pypdf", "Reading text from PDF files"],
    ["python-docx", "Reading text from DOCX (Word) files"],
    ["HTML / CSS / JavaScript", "The web interface (chat, upload, loading animation)"],
    ["unittest (Python built-in)", "Running automated tests"],
    ["reportlab", "Building this PDF document"],
], [55 * mm, 110 * mm])

# --- 5. Architecture ---
h1("5. System Architecture")
p("There are 3 layers: <b>Browser (frontend)</b> -> <b>Server (backend)</b> -> <b>LLM Kimi</b>. "
  "The server acts as a safe intermediary.")
code(
    "  BROWSER (index.html, style.css, script.js)\n"
    "      |  HTTP (fetch)\n"
    "      v\n"
    "  SERVER  server.py  ->  agent.py\n"
    "      |     - serve UI            - system prompt\n"
    "      |     - validate input      - tool-use loop + retry\n"
    "      |     - logging (AgentOps)  - calculator (safe AST)\n"
    "      |     - parse document      - parse PDF/DOCX/TXT\n"
    "      v\n"
    "  LLM Kimi (Moonshot) via the openai SDK"
)
p("<b>Why is a server needed?</b> If the browser called the AI directly: (1) the API key "
  "leaks in the JS code, (2) it is often blocked by CORS rules, (3) PDF/DOCX are hard to "
  "read in the browser. This small server solves all three, while the interface stays pure "
  "HTML/CSS/JS.")

# --- 6. Flow ---
h1("6. Full Workflow (Flow)")
h2("A. Document Upload Flow")
bullets([
    "The user clicks the 'Choose file' button and picks a PDF/TXT/DOCX.",
    "JavaScript turns the file into base64 and sends it to the server (POST /api/upload).",
    "The server reads the file contents: pypdf for PDF, python-docx for DOCX, directly for TXT.",
    "The server returns the extracted text; the browser stores it for use during chat.",
])
h2("B. Chat Flow (with a document)")
bullets([
    "The user types a question; it is displayed, then sent to the server (POST /api/chat) "
    "along with the full history (memory) and the document text.",
    "The server calls agent.run_turn: it assembles the system prompt + document + history.",
    "The LLM decides: answer directly, or call the calculator tool if there is a calculation.",
    "If a tool is used: the server runs the calculator, sends the result back to the LLM, "
    "and the LLM continues until the final answer.",
    "The server records metrics (latency, tool count, tokens) then sends the answer to the browser.",
    "The browser shows the answer; if a tool was used, a computation note appears.",
])
h2("C. No-Document Flow")
bullets([
    "If there is no document yet, the server answers 'There is no document yet...' WITHOUT "
    "calling the LLM. This is cheap &amp; instant.",
])

# --- 7. Agentic Loop ---
h1("7. How the Agentic Loop Works (Reasoning + Tool)")
p("This is what sets an 'agent' apart from a plain API call. Instead of a single "
  "question-answer, there is a <b>loop</b>: the AI may call a tool, read the result, then think again.")
code(
    "1. Send: document + history + tool list  ->  LLM\n"
    "2. The LLM answers, OR requests the 'calculator' tool with an expression\n"
    "3. If it requests a tool  ->  server computes  ->  send result back to LLM  ->  repeat (2)\n"
    "4. If it requests no tool  ->  that is the final answer"
)
p("Example: the question \"3 Lattes @30,000 + 10% tax, how much?\" makes the LLM call the "
  "calculator with the expression 30000 * 3 * 1.10, get 99000, then compose the answer "
  "sentence. For an ordinary question (\"how much is a Latte?\") the LLM does not call a tool.")
p("<b>The decision to use a tool is made by the LLM itself</b> (not an if-rule in the code). "
  "We only write a clear tool description: when it should be used.")

# --- 8. Features ---
h1("8. Feature List")
bullets([
    "Upload PDF, TXT, and DOCX documents as the answer source.",
    "Single-page web chat with message bubbles.",
    "Conversation memory: the AI remembers the name &amp; context during the session.",
    "Automatic calculator tool (called only when there is a calculation).",
    "Loading indicator (dot animation) while waiting for an answer.",
    "Plain-text answers (markdown such as ** is cleaned automatically).",
    "Instant reply when there is no document (without calling the AI).",
    "Auto-retry when the AI server is busy, plus friendly error messages.",
    "Logging &amp; a /health endpoint for monitoring (AgentOps).",
    "A button to reset the conversation &amp; change the document anytime.",
])

# --- 9. File structure ---
h1("9. File Structure &amp; Module Descriptions")
table(["File", "Role"], [
    ["index.html", "Page skeleton: document panel + chat area"],
    ["style.css", "Look: dark theme, blue/teal colors, loading animation"],
    ["script.js", "UI logic: send chat, upload file, keep memory in the browser"],
    ["agent.py", "Configuration + calculator tool + document parsing + agent logic"],
    ["server.py", "HTTP server: routing, validation, error handling, logging"],
    ["test_agent.py", "Automated unit tests (offline)"],
    ["sample_document.md", "Sample document (Kopi Senja menu) to try"],
    [".env", "Secret configuration: the Kimi API key"],
    ["requirements.txt", "List of libraries to install"],
    ["logs/agent.log", "Activity log (created automatically at runtime)"],
], [42 * mm, 123 * mm])
h2("Key functions in agent.py")
bullets([
    "calculate(expression): a safe calculator using AST (not eval).",
    "run_tool(name, args): runs a tool &amp; prepares a note for the UI.",
    "extract_text(name, data): reads text from PDF/DOCX/TXT.",
    "build_system_prompt(document): assembles the instruction + document for the LLM.",
    "to_plain_text(text): cleans markdown markers from the answer.",
    "run_turn(...): the main agent loop (decides on tools, retry, collects metrics).",
])
h2("Key functions in server.py")
bullets([
    "do_GET / do_POST: handle browser requests.",
    "_handle_upload: read &amp; parse the uploaded file.",
    "_handle_chat: run the agent, handle errors, record logs.",
    "_setup_log: set up logging to console + file.",
])

# --- 10. Endpoints ---
h1("10. API Endpoints")
table(["Method &amp; Path", "Function"], [
    ["GET /", "Serve the chat page (index.html)"],
    ["GET /health", "Server health check (status, model, key)"],
    ["POST /api/upload", "Receive a file (base64), return the parsed text"],
    ["POST /api/chat", "Receive history + document, return the agent's answer + tool notes"],
], [55 * mm, 110 * mm])

# --- 11. Security ---
h1("11. Security &amp; Reliability")
bullets([
    "The calculator uses AST parsing, not eval() — dangerous code is rejected.",
    "The API key is kept on the server (.env), never sent to the browser.",
    "Static files use a whitelist — safe from path traversal.",
    "Upload size limit (8 MB) &amp; body limit (12 MB) — prevent giant payloads.",
    "History is trimmed automatically — prevent the context from ballooning.",
    "Retry + tiered delay when the AI is busy (429/5xx); friendly error messages.",
    "Multi-threaded server — serves several requests at once.",
])

# --- 12. Observability ---
h1("12. Observability / AgentOps")
p("Every request is given a short ID and logged to the console + the file logs/agent.log. "
  "Every chat turn records key metrics.")
code(
    "18:36:39 | INFO | [bc839991] chat status=ok latency=11830ms\n"
    "                  tool_calls=1 iterations=2 tokens=921"
)
bullets([
    "latency: how many ms the request took to process.",
    "tool_calls: how many times a tool was called.",
    "iterations: how many rounds of the agent loop.",
    "tokens: total tokens used (for cost estimation).",
    "The GET /health endpoint for a quick server health check.",
])

# --- 13. Testing ---
h1("13. Testing")
p("There are 12 offline unit tests (no internet/API key) in test_agent.py, covering:")
bullets([
    "Calculator: correct results &amp; rejecting dangerous input.",
    "Tool dispatcher: success, unknown tool, broken arguments.",
    "Document parsing: TXT, DOCX, and an unsupported format.",
    "Agent helpers: document detection, system prompt, markdown cleaner.",
])
p("Run with: <font face='Courier'>python -m unittest -v</font>")

# --- 14. How to run ---
h1("14. How to Run")
code(
    "python3 -m venv .venv\n"
    "source .venv/bin/activate\n"
    "pip install -r requirements.txt\n"
    "python server.py            # open http://localhost:8600\n"
    "python -m unittest -v       # run the tests"
)
p("The API key is read automatically from .env. Stop the server with Ctrl+C. On Mac, use "
  "python3 / python3 -m pip if you are not using a virtualenv.")

# --- 15. Example session ---
h1("15. Example Conversation Session")
code(
    "You : Hi, I'm Alex.\n"
    "Bot : Hi Alex! How can I help with this document?\n\n"
    "You : How much is a Caffe Latte?             (answered from the document, no tool)\n"
    "Bot : A Caffe Latte is Rp 30,000.\n\n"
    "You : I order 3 Lattes, total after 10% tax?   (triggers the calculator)\n"
    "Bot : [calculator: 30000 * 3 * 1.10 = 99000]\n"
    "      The total is Rp 99,000.\n\n"
    "You : What did I order earlier?               (proves memory)\n"
    "Bot : Earlier you ordered 3 Caffe Lattes, Alex."
)

# --- 16. Success criteria mapping ---
h1("16. Mapping to Success Criteria")
table(["Criterion", "Evidence in the project"], [
    ["System Reliability", "Retry+backoff, friendly error messages, size limits, multi-thread, no-document short-circuit"],
    ["Code Quality", "Modular (agent/server/test), short docstrings, no eval, clear names"],
    ["Agentic Logic", "reasoning->tool->result->reasoning loop; tool decision by the LLM"],
    ["Operational Thinking", "Logging + request id, per-turn metrics, /health, 12 unit tests"],
], [45 * mm, 120 * mm])

# --- 17. Future work ---
h1("17. Possible Future Work")
bullets([
    "Add other tools (e.g. web search, currency conversion).",
    "Support multiple documents at once + retrieval of relevant chunks (RAG).",
    "Store memory permanently (a database) so it persists across sessions.",
    "Stream the answer token-by-token for a more responsive feel.",
    "User authentication &amp; a per-user quota limit.",
])

# --- 18. Glossary ---
h1("18. Glossary of Terms")
table(["Term", "Explanation"], [
    ["base64", "A way to turn a (binary) file into text so it is easy to send over JSON"],
    ["CORS", "A browser security rule about who may call which server"],
    ["AST", "Abstract Syntax Tree — a tree structure of code; used to make calculation safe"],
    ["backoff", "Adding a delay after each failure before trying again"],
    ["endpoint", "The address of a function on the server (e.g. /api/chat)"],
    ["prompt", "The instruction/text given to the LLM"],
    ["system prompt", "The base instruction that sets the AI's role &amp; rules"],
    ["token", "A small piece of text; the AI's cost &amp; limits are counted per token"],
    ["latency", "The wait time until the answer appears"],
    ["virtualenv (venv)", "An isolated Python environment specific to the project"],
], [42 * mm, 123 * mm])

flow.append(Spacer(1, 16))
p("<i>This document is generated automatically by build_docs.py. To update it, run: "
  "python build_docs.py</i>")


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(GRAY)
    canvas.drawString(20 * mm, 12 * mm, "DocChat - Full Documentation")
    canvas.drawRightString(190 * mm, 12 * mm, "Page %d" % doc.page)
    canvas.setStrokeColor(LINE)
    canvas.line(20 * mm, 15 * mm, 190 * mm, 15 * mm)
    canvas.restoreState()


def main():
    doc = SimpleDocTemplate(
        OUT, pagesize=A4, title="DocChat - Full Documentation",
        author="DocChat", leftMargin=20 * mm, rightMargin=20 * mm,
        topMargin=18 * mm, bottomMargin=20 * mm,
    )
    doc.build(flow, onFirstPage=footer, onLaterPages=footer)
    print(f"PDF created: {OUT}")


if __name__ == "__main__":
    main()
