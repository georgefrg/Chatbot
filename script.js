const form = document.querySelector("#chat-form");
const input = document.querySelector("#chat-input");
const messages = document.querySelector("#chat-messages");
const clearButton = document.querySelector("#clear-chat");
const startButton = document.querySelector("#start-chat");

function escapeText(text) {
  const element = document.createElement("span");
  element.textContent = text;
  return element.innerHTML;
}

function addMessage(text, role) {
  const wrapper = document.createElement("div");
  wrapper.className = `message ${role}-message`;

  if (role === "assistant") {
    wrapper.innerHTML = `
      <div class="avatar">N</div>
      <div class="message-body">
        <strong>Neon</strong>
        <p>${escapeText(text)}</p>
      </div>
    `;
  } else {
    wrapper.innerHTML = `
      <div class="message-body">
        <strong>You</strong>
        <p>${escapeText(text)}</p>
      </div>
    `;
  }

  messages.appendChild(wrapper);
  messages.scrollTop = messages.scrollHeight;
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const text = input.value.trim();
  if (!text) return;

  addMessage(text, "user");
  input.value = "";

  const thinking = document.createElement("div");
  thinking.className = "message assistant-message";
  thinking.innerHTML = `
    <div class="avatar">N</div>
    <div class="message-body">
      <strong>Neon</strong>
      <p>Thinking...</p>
    </div>
  `;
  messages.appendChild(thinking);
  messages.scrollTop = messages.scrollHeight;

  fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message: text }),
  })
    .then(async (response) => {
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || "The model could not complete the response.");
      }
      return data.response;
    })
    .then((reply) => {
      thinking.remove();
      addMessage(reply, "assistant");
    })
    .catch((error) => {
      thinking.remove();
      addMessage(error.message || "The model request failed.", "assistant");
    });
});

clearButton.addEventListener("click", () => {
  fetch("/api/clear", { method: "POST" })
    .finally(() => {
      messages.innerHTML = `
        <div class="message assistant-message">
          <div class="avatar">N</div>
          <div class="message-body">
            <strong>Neon</strong>
            <p>Hello, I'm Neon. What would you like to explore today?</p>
          </div>
        </div>
      `;
    });
});

startButton.addEventListener("click", () => {
  document.querySelector(".chat-window").scrollIntoView({ behavior: "smooth", block: "center" });
  window.setTimeout(() => input.focus(), 500);
});
