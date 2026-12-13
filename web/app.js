const form = document.querySelector("#research-form");
const topicInput = document.querySelector("#topic");
const submitButton = document.querySelector("#submit-button");
const statusElement = document.querySelector("#status");
const resultsElement = document.querySelector("#results");
const sortSelect = document.querySelector("#sort-select");
let currentResults = [];

const agentView = document.querySelector("#agent-view");
const researchView = document.querySelector("#research-view");
const agentNav = document.querySelector("#agent-nav");
const researchNav = document.querySelector("#research-nav");
const chatMessages = document.querySelector("#chat-messages");
const chatForm = document.querySelector("#chat-form");
const chatInput = document.querySelector("#chat-input");
const agentMode = document.querySelector("#agent-mode");
let chatHistory = [];

function escapeHtml(value) {
  const element = document.createElement("div");
  element.textContent = String(value ?? "");
  return element.innerHTML;
}

function sortedResults() {
  const results = [...currentResults];
  if (sortSelect.value === "newest") {
    return results.sort((a, b) => (b.record_id || 0) - (a.record_id || 0));
  }
  if (sortSelect.value === "az") {
    return results.sort((a, b) => a.title.localeCompare(b.title));
  }
  return results;
}

function renderResults(results) {
  currentResults = results;
  if (!results.length) {
    resultsElement.innerHTML = '<div class="empty"><strong>No research records found</strong><br>Try another topic or a broader search.</div>';
    return;
  }

  const overview = results.find((result) => result.ai_summary)?.ai_summary;
  const overviewMarkup = overview ? `
    <section class="ai-overview">
      <div class="ai-overview-label">Qwen AI overview</div>
      <p>${escapeHtml(overview)}</p>
    </section>
  ` : "";

  resultsElement.innerHTML = overviewMarkup + sortedResults().map((result, index) => `
    <article class="result">
      <div class="result-top">
        <span class="record-number">Record ${String(index + 1).padStart(2, "0")}</span>
        <button class="copy-button" type="button" data-copy="${escapeHtml(result.title)}" title="Copy title">Copy</button>
      </div>
      <h3>${result.url
        ? `<a href="${escapeHtml(result.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(result.title)}</a>`
        : escapeHtml(result.title)}</h3>
      <p class="summary">${escapeHtml(result.summary)}</p>
      <div class="meta">
        <span>${escapeHtml(result.topic)}</span>
        <span>${escapeHtml(result.author || "Research Community")}</span>
        ${result.year ? `<span>${escapeHtml(result.year)}</span>` : ""}
        <span>${escapeHtml(result.source)}</span>
        <span>${escapeHtml(result.status)}</span>
      </div>
    </article>
  `).join("");
}

async function loadResults() {
  try {
    const response = await fetch("/api/results");
    if (!response.ok) throw new Error("Could not load saved results.");
    const results = await response.json();
    renderResults(results);
    statusElement.textContent = results.length
      ? `${results.length} records in your library`
      : "Ready to discover";
  } catch (error) {
    statusElement.textContent = error.message;
  }
}

async function loadModelStatus() {
  const status = document.querySelector("#model-status");
  try {
    const response = await fetch("/api/model");
    if (!response.ok) throw new Error();
    const model = await response.json();
    status.textContent = model.available ? `${model.model} · local` : "Model unavailable";
    status.classList.toggle("available", model.available);
  } catch {
    status.textContent = "Model unavailable";
  }
}

function setView(view) {
  const agentActive = view === "agent";
  agentView.classList.toggle("hidden", !agentActive);
  researchView.classList.toggle("hidden", agentActive);
  agentNav.classList.toggle("active", agentActive);
  researchNav.classList.toggle("active", !agentActive);
}

function appendChatMessage(role, content) {
  const article = document.createElement("article");
  article.className = `chat-message ${role}`;
  const avatar = document.createElement("span");
  avatar.className = "chat-avatar";
  avatar.textContent = role === "user" ? "U" : "J";
  const paragraph = document.createElement("p");
  paragraph.textContent = content;
  article.append(avatar, paragraph);
  chatMessages.append(article);
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

agentNav.addEventListener("click", () => setView("agent"));
researchNav.addEventListener("click", () => setView("research"));
document.querySelector("#library-button").addEventListener("click", () => setView("research"));

chatForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = chatInput.value.trim();
  if (!message) return;
  appendChatMessage("user", message);
  chatHistory.push({ role: "user", content: message });
  chatInput.value = "";
  const sendButton = document.querySelector("#chat-send");
  sendButton.disabled = true;
  appendChatMessage("assistant", agentMode.value === "coding" ? "Working in the project..." : "Thinking...");

  try {
    const endpoint = agentMode.value === "coding" ? "/api/agent" : "/api/chat";
    const body = agentMode.value === "coding"
      ? { message }
      : { message, history: chatHistory };
    const response = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || "Jarvis could not complete the request.");
    chatMessages.lastElementChild.remove();
    appendChatMessage("assistant", payload.reply);
    chatHistory.push({ role: "assistant", content: payload.reply });
  } catch (error) {
    chatMessages.lastElementChild.remove();
    appendChatMessage("assistant", error.message);
  } finally {
    sendButton.disabled = false;
  }
});

document.querySelector("#voice-button").addEventListener("click", () => {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) {
    appendChatMessage("assistant", "Voice input is not supported by this browser.");
    return;
  }
  const recognition = new SpeechRecognition();
  recognition.lang = "en-US";
  recognition.interimResults = false;
  recognition.onresult = (event) => {
    chatInput.value = event.results[0][0].transcript;
    chatForm.requestSubmit();
  };
  recognition.onerror = () => appendChatMessage("assistant", "I could not hear the request clearly.");
  recognition.start();
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const topic = topicInput.value.trim();
  submitButton.disabled = true;
  submitButton.querySelector("span").textContent = "Searching";
  statusElement.textContent = "Agent is researching...";

  try {
    const response = await fetch("/api/research", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ topic }),
    });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || "Research failed.");
    statusElement.textContent = `${payload.length} relevant records found`;
    renderResults(payload);
  } catch (error) {
    statusElement.textContent = error.message;
  } finally {
    submitButton.disabled = false;
    submitButton.querySelector("span").textContent = "Search";
  }
});

document.querySelectorAll("[data-topic]").forEach((button) => {
  button.addEventListener("click", () => {
    topicInput.value = button.dataset.topic;
    form.requestSubmit();
  });
});

document.querySelector("#clear-button").addEventListener("click", async () => {
  const response = await fetch("/api/results", { method: "DELETE" });
  if (response.ok) {
    renderResults([]);
    statusElement.textContent = "Library cleared";
  }
});

sortSelect.addEventListener("change", () => renderResults(currentResults));

resultsElement.addEventListener("click", async (event) => {
  const button = event.target.closest("[data-copy]");
  if (!button) return;
  await navigator.clipboard.writeText(button.dataset.copy);
  button.textContent = "Copied";
  setTimeout(() => { button.textContent = "Copy"; }, 1200);
});

loadResults();
loadModelStatus();
setView("agent");
