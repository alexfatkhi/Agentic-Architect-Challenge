// Frontend chat. Memory = the `history` array (sent to the server on every request).
// The document comes via file upload (PDF/TXT/DOCX); parsing happens on the server.

const messagesEl = document.getElementById("messages");
const form = document.getElementById("form");
const input = document.getElementById("input");
const sendBtn = document.getElementById("send");
const fileInput = document.getElementById("fileInput");
const uploadBtn = document.querySelector(".upload-btn");
const docStatus = document.getElementById("docStatus");
const resetBtn = document.getElementById("resetBtn");

let history = [];        // conversation memory {role, content}
let documentText = "";   // document text parsed by the server

function setStatus(cls, text) {
  docStatus.className = "doc-status " + cls;
  docStatus.textContent = text;
}

// Upload a file -> send it (base64) to the server -> server returns the parsed text.
fileInput.addEventListener("change", async () => {
  const f = fileInput.files[0];
  if (!f) return;

  uploadBtn.classList.add("busy");
  setStatus("empty", `Reading "${f.name}"…`);
  try {
    const data_base64 = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result).split(",")[1]); // drop the data: prefix
      reader.onerror = reject;
      reader.readAsDataURL(f);
    });

    const res = await fetch("/api/upload", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ filename: f.name, data_base64 }),
    });
    const out = await res.json();
    if (!res.ok || out.error) throw new Error(out.error || "failed to read file");

    documentText = out.text;
    setStatus("ok", `${out.name} loaded (${out.chars.toLocaleString("en-US")} characters)`);
  } catch (err) {
    documentText = "";
    setStatus("err", err.message);
  } finally {
    uploadBtn.classList.remove("busy");
    fileInput.value = ""; // so the same file can be selected again
  }
});

resetBtn.addEventListener("click", () => {
  history = [];
  messagesEl.innerHTML = "";
});

function addBubble(role, text, notes = []) {
  const wrap = document.createElement("div");
  wrap.className = "msg " + (role === "user" ? "user" : role === "err" ? "bot err" : "bot");

  // Did the agent use the calculator tool this turn? Backend notes look like
  // "calculator: 3*1.1 = 3.3" or "calculator failed: ...".
  const usedCalculator = notes.some((n) => /^calculator/i.test(n));

  // A row that holds the bubble and, on its side, a tool marker badge.
  const row = document.createElement("div");
  row.className = "msg-row";

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.textContent = text;
  row.appendChild(bubble);

  // Side marker: shows at a glance that a tool was called for this answer.
  // The full computation is available on hover (title) and in the note below.
  if (usedCalculator) {
    const badge = document.createElement("div");
    badge.className = "tool-badge";
    badge.title = notes.join("\n");
    badge.innerHTML = '<span class="tool-icon">🧮</span><span>Calculator</span>';
    row.appendChild(badge);
  }
  wrap.appendChild(row);

  // Detailed computation note(s) shown under the bubble for transparency.
  notes.forEach((n) => {
    const note = document.createElement("div");
    note.className = "note";
    note.textContent = n;
    wrap.appendChild(note);
  });

  messagesEl.appendChild(wrap);
  messagesEl.scrollTop = messagesEl.scrollHeight;
  return wrap;
}

// LOADING indicator (typing dots).
function addTyping() {
  const wrap = document.createElement("div");
  wrap.className = "msg bot";
  wrap.innerHTML = '<div class="bubble"><span class="typing"><i></i><i></i><i></i></span></div>';
  messagesEl.appendChild(wrap);
  messagesEl.scrollTop = messagesEl.scrollHeight;
  return wrap;
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const text = input.value.trim();
  if (!text) return;

  addBubble("user", text);
  history.push({ role: "user", content: text });
  input.value = "";
  input.disabled = true;
  sendBtn.disabled = true;

  const typing = addTyping();

  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ history, document: documentText }),
    });
    const data = await res.json();
    typing.remove();

    if (!res.ok || data.error) {
      addBubble("err", data.error || "Something went wrong");
    } else {
      addBubble("bot", data.reply, data.notes || []);
      history.push({ role: "assistant", content: data.reply });
    }
  } catch (err) {
    typing.remove();
    addBubble("err", "Failed to reach the server: " + err.message);
  } finally {
    input.disabled = false;
    sendBtn.disabled = false;
    input.focus();
  }
});
