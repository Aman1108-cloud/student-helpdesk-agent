// Model text is always added as text nodes, never as HTML, so an answer
// cannot run code in the page.
const $ = (id) => document.getElementById(id);
const CITE = /\b([RF]) ?(\d+(?:\.\d+)?)\b/g;
const CHECKED = {
  search_rules: "the college rules", my_profile: "your profile", my_attendance: "your attendance",
  my_fees: "your fees", my_exam_facts: "your attendance and fees",
};
const STARTERS = ["Can I sit the end semester exam?", "How much do I still owe?",
                  "What happens if I pay my fees late?"];
let busy = false;
let chatId = "";  // kept in this tab only, so two tabs can use two students

function el(tag, className = "", text = "") {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text) node.textContent = text;
  return node;
}

function button(text, onClick, className = "") {
  const node = el("button", className, text);
  node.type = "button";
  node.addEventListener("click", onClick);
  return node;
}

async function api(path, body) {
  let response;
  try {
    response = await fetch(path, body && {
      method: "POST", headers: { "Content-Type": "application/json", "X-Chat-Id": chatId }, body: JSON.stringify(body),
    });
  } catch {
    throw new Error("The helpdesk server is not responding. Check that it is still running.");
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(typeof data.detail === "string" ? data.detail : "Something went wrong. Please try again.");
  }
  return data;
}

// ---- showing an answer ----

function addText(parent, text, citations) {
  let end = 0;
  for (const match of text.matchAll(CITE)) {
    const name = `${match[1]} ${match[2]}`;
    if (!citations.includes(name)) continue;
    parent.append(text.slice(end, match.index), button(name, () => showRule(name), "cite"));
    end = match.index + match[0].length;
  }
  parent.append(text.slice(end));
}

function addLine(parent, line, citations) {
  line.split(/\*\*(.+?)\*\*/).forEach((part, i) => {
    if (!part) return;
    const target = i % 2 ? parent.appendChild(el("strong")) : parent;
    addText(target, part, citations);
  });
}

function showAnswer({ answer, citations, tools }) {
  const reply = el("div", "reply");
  let list = null;
  for (const line of answer.split("\n").map((l) => l.trim()).filter(Boolean)) {
    const bullet = line.match(/^[*•-]\s+(.*)/);
    if (bullet) {
      list ??= reply.appendChild(el("ul"));
      addLine(list.appendChild(el("li")), bullet[1], citations);
    } else {
      list = null;
      const warning = line.startsWith("[Warning:");
      addLine(reply.appendChild(el("p", warning ? "warning" : "")),
              warning ? line.slice(1, -1) : line.replace(/^#+\s*/, ""), citations);
    }
  }
  const checked = [...new Set(tools.map((t) => CHECKED[t]).filter(Boolean))];
  if (checked.length) reply.append(el("p", "checked", `Checked: ${checked.join(", ")}`));
  add(reply);
}

function showTickets(tickets) {
  const card = el("section", "ticket");
  card.append(el("p", "", tickets.length > 1 ? "Send these tickets to the college office?" : "Send this ticket to the college office?"));
  for (const t of tickets) card.append(el("blockquote", "", `${t.category}: ${t.summary}`));
  const row = el("div", "row");
  const decide = (yes) => {
    row.replaceWith(el("p", "checked", yes ? "You chose to send it." : "You chose not to send it."));
    work(() => api("/api/decide", { approve: tickets.map(() => yes) }));
  };
  const send = button("Send ticket", () => decide(true));
  row.append(send, button("Don't send", () => decide(false), "quiet"));
  card.append(row);
  add(card);
  send.focus();
}

function add(node) {
  $("messages").append(node);
  node.scrollIntoView({ block: "nearest" });
}

// ---- asking ----

function setBusy(value) {
  busy = value;
  $("form").querySelector("button").disabled = value;
}

async function work(request) {
  setBusy(true);
  const wait = el("p", "wait", "Checking. This usually takes 10 to 30 seconds.");
  add(wait);
  const slow = setTimeout(() => { wait.textContent = "Still checking. The first question is slower while the AI model loads."; }, 30000);
  let waiting = false;
  try {
    const result = await request();
    wait.remove();
    waiting = Boolean(result.approve);
    if (waiting) showTickets(result.approve);
    else showAnswer(result);
  } catch (error) {
    wait.remove();
    const message = el("p", "error", error.message);
    message.setAttribute("role", "alert");
    add(message);
  } finally {
    clearTimeout(slow);
    setBusy(waiting);  // a waiting ticket must be answered first
    if (!waiting) $("question").focus();
  }
}

function askQuestion(text) {
  if (busy || !text.trim()) return;
  $("starters").hidden = true;
  $("question").value = "";
  add(el("div", "mine", text.trim()));
  work(() => api("/api/ask", { text: text.trim() }));
}

$("form").addEventListener("submit", (event) => {
  event.preventDefault();
  askQuestion($("question").value);
});
$("question").addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    askQuestion($("question").value);
  }
});

// ---- the rule behind a citation ----

async function showRule(name) {
  const body = $("rule-text");
  $("rule-title").textContent = `Rule ${name}`;
  $("rule-source").textContent = "";
  body.replaceChildren(el("p", "", "Loading"));
  $("rule").showModal();
  try {
    const rule = await api(`/api/rules/${encodeURIComponent(name)}`);
    $("rule-source").textContent = rule.source;
    body.replaceChildren();
    let table = null;
    for (const line of rule.text.split("\n")) {
      if (line.startsWith("| ")) {
        table ??= body.appendChild(el("table"));
        const row = table.insertRow();
        for (const cell of line.slice(2).split(" | ")) row.insertCell().textContent = cell;
      } else {
        table = null;
        body.append(el("p", "", line));
      }
    }
  } catch (error) {
    body.replaceChildren(el("p", "error", error.message));
  }
}

// ---- choosing a student ----

async function begin(student) {
  try {
    chatId = (await api("/api/login", { roll_no: student.roll_no })).chat_id;
  } catch (error) {
    return showChooseError(error);
  }
  $("who").replaceChildren(student.name, el("small", "", ` ${student.roll_no}`));
  $("choose").hidden = true;
  $("chat").hidden = $("who").hidden = $("restart").hidden = false;
  $("question").focus();
}

function showChooseError(error) {
  $("choose-error").textContent = error.message;
  $("choose-error").hidden = false;
}

$("restart").addEventListener("click", () => location.reload());
$("starters").append(...STARTERS.map((text) => button(text, () => askQuestion(text), "quiet")));

try {
  for (const student of await api("/api/students")) {
    const choice = button("", () => begin(student));
    choice.append(el("span", "", student.name), el("span", "roll", student.roll_no), el("small", "", student.note));
    $("students").appendChild(el("li")).append(choice);
  }
} catch (error) {
  showChooseError(error);
}
