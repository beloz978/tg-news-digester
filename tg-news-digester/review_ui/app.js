let state;
let dirty = false;
const $ = id => document.getElementById(id);
const status = text => { $("status").textContent = text; };

function render(next, force = false) {
  const changed = force || !state || next.digest !== state.digest;
  state = next;
  $("version").textContent = `Версия ${state.current.revision} · ${state.approved ? "принята" : "черновик"}`;
  $("cache").textContent = `YAML-прекэш: ${state.cache_path}`;
  $("approval").textContent = state.approved ? "Принята именно эта версия. Можно скачать JSON." : "Эта версия ожидает проверки.";
  $("export").hidden = !state.approved;
  $("pending").textContent = state.pending_instructions ? `Ожидающие инструкции: ${state.pending_instructions}` : "";
  for (const id of ["revise", "feedback", "save", "approve"]) $(id).disabled = state.busy;
  $("approve").disabled = state.busy || state.approved || !!state.pending_instructions || dirty;
  if (state.busy) status("Codex готовит новую версию… Текущий текст сохранён в YAML.");
  else status(state.error || "");
  if (!changed) return;
  $("source").textContent = state.source.body;
  $("source-link").href = state.source.source_url;
  $("messages").replaceChildren();
  $("editors").replaceChildren();
  state.current.messages.forEach((message, i) => {
    const card = document.createElement("article"); card.className = "post";
    const body = document.createElement("div"); body.className = "post-body";
    // The server validates the entire message against publish.py's restricted HTML subset.
    body.innerHTML = message;
    body.querySelectorAll("a").forEach(link => { link.target = "_blank"; link.rel = "noopener noreferrer"; });
    const meta = document.createElement("div"); meta.className = "post-meta";
    meta.textContent = `Сообщение ${i + 1} · ${state.lengths[i]} / 4096 UTF-16`;
    card.append(body, meta); $("messages").append(card);
    const label = document.createElement("label"); label.htmlFor = `message-${i}`; label.textContent = `Сообщение ${i + 1}`;
    const editor = document.createElement("textarea"); editor.id = label.htmlFor; editor.rows = 14; editor.value = message;
    editor.addEventListener("input", () => { dirty = true; $("approve").disabled = true; });
    $("editors").append(label, editor);
  });
  $("history").replaceChildren();
  for (const entry of [...state.history].reverse()) {
    const details = document.createElement("details"); details.className = "history-entry";
    const summary = document.createElement("summary"); summary.textContent = `Версия ${entry.revision} · ${entry.instructions}`;
    const text = document.createElement("pre"); text.textContent = entry.messages.join("\n\n———\n\n");
    details.append(summary, text); $("history").append(details);
  }
}

async function request(path, data) {
  const response = await fetch(path, data ? {method: "POST", headers: {"Content-Type": "application/json", "X-Review-Token": state.token}, body: JSON.stringify({digest: state.digest, ...data})} : {});
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "Не удалось выполнить запрос.");
  return result;
}

async function refresh(force = false) {
  try {
    if (dirty && !force) return;
    if (dirty && !confirm("Перечитать YAML и заменить несохранённую ручную правку?")) return;
    dirty = false;
    render(await request("/api/state"), force);
  } catch (error) { status(error.message); }
}

async function act(path, data) {
  try {
    if (dirty && path !== "/api/save") throw new Error("Сначала сохраните ручную правку или перечитайте YAML.");
    if (path === "/api/revise") status("Запрашиваю новую версию…");
    const next = await request(path, data);
    dirty = false;
    render(next);
  } catch (error) { status(error.message); }
}

$("refresh").onclick = () => refresh(true);
$("revise").onclick = () => act("/api/revise", {instructions: $("instructions").value});
$("feedback").onclick = () => act("/api/feedback", {instructions: $("instructions").value});
$("approve").onclick = () => act("/api/approve", {});
$("save").onclick = () => act("/api/save", {messages: [...$("editors").querySelectorAll("textarea")].map(input => input.value)});
window.addEventListener("beforeunload", event => { if (dirty) event.preventDefault(); });
refresh();
setInterval(() => { if (state && state.busy) refresh(); }, 2000);
