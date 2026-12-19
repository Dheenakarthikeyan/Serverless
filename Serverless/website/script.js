// TODO: after completing Part 4 (and Part 6 if you set up the custom domain),
// replace this with your real API base URL, e.g.:
//   const API_BASE = "https://api.yourdomain.com";
//   const API_BASE = "https://abc123xyz.execute-api.us-east-1.amazonaws.com";
const API_BASE = "https://api.learnwithmithran.com";

const counterEl = document.getElementById("visitor-count");
const commentForm = document.getElementById("comment-form");
const commentsList = document.getElementById("comments-list");
const nameInput = document.getElementById("name-input");
const messageInput = document.getElementById("message-input");
const formError = document.getElementById("form-error");
const adminToggle = document.getElementById("admin-toggle");
const adminPanel = document.getElementById("admin-panel");
const adminKeyInput = document.getElementById("admin-key-input");

async function loadVisitorCount() {
  try {
    const res = await fetch(`${API_BASE}/visitors`);
    const data = await res.json();
    counterEl.textContent = data.count;
  } catch (err) {
    counterEl.textContent = "—";
    console.error("Failed to load visitor count", err);
  }
}

async function loadComments() {
  try {
    const res = await fetch(`${API_BASE}/comments`);
    const comments = await res.json();
    renderComments(comments);
  } catch (err) {
    commentsList.innerHTML = "<li class='comment-error'>Couldn't load comments.</li>";
    console.error("Failed to load comments", err);
  }
}

function renderComments(comments) {
  if (!comments.length) {
    commentsList.innerHTML =
      "<li class='comment-empty'>No comments yet — be the first to sign the guestbook!</li>";
    return;
  }

  commentsList.innerHTML = comments
    .map(
      (c) => `
      <li class="comment" data-id="${c.commentId}">
        <div class="comment-header">
          <span class="comment-name">${escapeHtml(c.name)}</span>
          <span class="comment-date">${new Date(c.timestamp).toLocaleString()}</span>
        </div>
        <p class="comment-message">${escapeHtml(c.message)}</p>
        <button class="comment-delete" data-id="${c.commentId}">Delete</button>
      </li>
    `
    )
    .join("");
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}

commentForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  formError.textContent = "";

  const name = nameInput.value.trim();
  const message = messageInput.value.trim();

  if (!name || !message) {
    formError.textContent = "Please fill in both your name and a message.";
    return;
  }

  try {
    const res = await fetch(`${API_BASE}/comments`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, message }),
    });

    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      throw new Error(data.error || "Something went wrong.");
    }

    nameInput.value = "";
    messageInput.value = "";
    await loadComments();
  } catch (err) {
    formError.textContent = err.message;
  }
});

adminToggle.addEventListener("click", () => {
  adminPanel.classList.toggle("hidden");
});

commentsList.addEventListener("click", async (event) => {
  if (!event.target.classList.contains("comment-delete")) return;

  const adminKey = adminKeyInput.value.trim();
  if (!adminKey) {
    alert("Enter the admin key first (see the Admin Tools panel).");
    return;
  }

  const id = event.target.dataset.id;

  try {
    const res = await fetch(`${API_BASE}/comments/${id}`, {
      method: "DELETE",
      headers: { "x-admin-key": adminKey },
    });

    if (!res.ok) {
      throw new Error("Delete failed. Check your admin key.");
    }

    await loadComments();
  } catch (err) {
    alert(err.message);
  }
});

loadVisitorCount();
loadComments();
