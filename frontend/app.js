const SECTION_LABELS = {
  title: "Project Title",
  goal: "Goal",
  audience: "Target Audience",
  deliverables: "Deliverables",
  timeline: "Timeline",
  budget: "Budget",
  constraints: "Constraints",
};

const state = {
  view: "landing",
  currentProject: null,
  projects: [],
};

function showToast(message, isError = false) {
  const el = document.getElementById("toast");
  if (!el) return;
  el.textContent = message;
  el.classList.toggle("error", isError);
  el.classList.remove("hidden");
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => el.classList.add("hidden"), 4500);
}

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data.detail) detail = data.detail;
    } catch (_) {}
    throw new Error(detail);
  }
  const contentType = res.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    return res.json();
  }
  return res.text();
}

function setView(viewName) {
  state.view = viewName;
  const isLanding = viewName === "landing";

  const landingEl = document.getElementById("view-landing");
  const workspaceEl = document.getElementById("workspace-main");
  const stepperEl = document.getElementById("stepper-bar");
  const landingNavEl = document.getElementById("landing-nav");

  landingEl.classList.toggle("hidden", !isLanding);
  workspaceEl.classList.toggle("hidden", isLanding);
  stepperEl.classList.toggle("hidden", isLanding);
  landingNavEl.classList.toggle("hidden", !isLanding);

  if (!isLanding) {
    workspaceEl.querySelectorAll(".view").forEach((v) => v.classList.add("hidden"));
    const target = document.getElementById(`view-${viewName}`);
    if (target) target.classList.remove("hidden");
  }

  document.querySelectorAll(".step-pill").forEach((pill) => {
    const step = pill.dataset.step;
    pill.classList.toggle("active", step === viewName);
    const needsProject = ["brief", "testing", "final"].includes(step);
    pill.disabled = needsProject && !state.currentProject;
  });

  window.scrollTo({ top: 0, behavior: "smooth" });
}

async function refreshAIStatus() {
  const pill = document.getElementById("ai-status-pill");
  if (!pill) return;
  try {
    const health = await api("/api/health");
    if (health.ai_configured) {
      pill.textContent = `AI Ready · ${health.model}`;
      pill.className = "ai-pill ready";
      pill.title = "Gemini API key is configured in .env";
    } else {
      pill.textContent = "Manual Mode (No API Key)";
      pill.className = "ai-pill manual";
      pill.title = "Add GEMINI_API_KEY in .env to enable AI drafting";
    }
  } catch (_) {
    pill.textContent = "Backend Offline";
    pill.className = "ai-pill manual";
  }
}

async function loadDashboard() {
  setView("dashboard");
  try {
    const data = await api("/api/projects");
    state.projects = data.projects || [];
    renderDashboard();
  } catch (err) {
    showToast(err.message, true);
  }
}

async function loadSamplesAndOpen({ openFirstEditor = false } = {}) {
  try {
    const existing = await api("/api/projects");
    let projects = existing.projects || [];
    if (projects.length === 0) {
      await api("/api/projects/seed-samples", { method: "POST" });
      const refreshed = await api("/api/projects");
      projects = refreshed.projects || [];
    }
    state.projects = projects;
    if (openFirstEditor && projects.length > 0) {
      await openProject(projects[0].id, "brief");
      showToast("Loaded sample project in Brief Editor.");
    } else {
      renderDashboard();
      setView("dashboard");
      showToast("Sample projects ready.");
    }
  } catch (err) {
    showToast(err.message, true);
  }
}

function renderDashboard() {
  const list = document.getElementById("projects-list");
  const seedBtn = document.getElementById("btn-load-samples");
  seedBtn.classList.toggle("hidden", state.projects.length > 0);
  list.replaceChildren();

  if (state.projects.length === 0) {
    const empty = document.createElement("div");
    empty.className = "card";
    const h3 = document.createElement("h3");
    h3.textContent = "No projects yet";
    const p = document.createElement("p");
    p.className = "muted";
    p.textContent = "Click '+ New Request' to paste a client request, or click 'Load Sample Projects' to test immediately.";
    empty.append(h3, p);
    list.append(empty);
    return;
  }

  for (const proj of state.projects) {
    const card = document.createElement("div");
    card.className = "card project-card";

    const top = document.createElement("div");
    const h3 = document.createElement("h3");
    h3.textContent = proj.title;

    const badge = document.createElement("span");
    badge.className = "badge" + (proj.status !== "Draft" ? " approved" : "");
    badge.textContent = proj.status;

    const meta = document.createElement("p");
    meta.className = "muted";
    meta.textContent = `Open questions: ${proj.open_questions} · Submissions: ${proj.submissions_count}`;

    top.append(h3, badge, meta);

    const actions = document.createElement("div");
    actions.className = "form-actions";

    const openBtn = document.createElement("button");
    openBtn.type = "button";
    openBtn.className = "btn btn-primary btn-sm";
    openBtn.textContent = "Open";
    openBtn.addEventListener("click", () => openProject(proj.id));

    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "btn btn-danger btn-sm";
    delBtn.textContent = "Delete";
    delBtn.addEventListener("click", async () => {
      try {
        await api(`/api/projects/${proj.id}`, { method: "DELETE" });
        if (state.currentProject && state.currentProject.id === proj.id) {
          state.currentProject = null;
        }
        showToast("Project deleted.");
        await loadDashboard();
      } catch (err) {
        showToast(err.message, true);
      }
    });

    actions.append(openBtn, delBtn);
    card.append(top, actions);
    list.append(card);
  }
}

async function openProject(projectId, targetView = "brief") {
  try {
    const data = await api(`/api/projects/${projectId}`);
    state.currentProject = data.project;
    renderAllProjectViews();
    setView(targetView);
  } catch (err) {
    showToast(err.message, true);
  }
}

function renderAllProjectViews() {
  const p = state.currentProject;
  if (!p) return;

  // Brief Editor
  document.getElementById("brief-project-title").textContent = p.title;
  document.getElementById("original-request-display").textContent = p.original_request;

  const briefBadge = document.getElementById("brief-approval-badge");
  briefBadge.textContent = p.brief_approved ? "Approved" : "Not Approved";
  briefBadge.className = "badge" + (p.brief_approved ? " approved" : "");
  document.getElementById("brief-approved-at").textContent = p.brief_approved_at
    ? `Approved at ${new Date(p.brief_approved_at).toLocaleString()}`
    : "";

  const fieldsContainer = document.getElementById("brief-fields-container");
  fieldsContainer.replaceChildren();

  for (const key of Object.keys(SECTION_LABELS)) {
    const field = p.brief[key] || { value: "", status: "Missing", quote: "" };
    const card = document.createElement("div");
    card.className = "card brief-field-card";
    card.dataset.section = key;

    const header = document.createElement("div");
    header.className = "card-header-row";
    const h3 = document.createElement("h3");
    h3.textContent = SECTION_LABELS[key];
    const badge = document.createElement("span");
    badge.className = `badge ${field.status}`;
    badge.textContent = field.status;
    header.append(h3, badge);

    const valInput = document.createElement("textarea");
    valInput.rows = key === "title" ? 1 : 2;
    valInput.className = "brief-val";
    valInput.placeholder = `Enter ${SECTION_LABELS[key].toLowerCase()}...`;
    valInput.value = field.value || "";

    const row2 = document.createElement("div");
    row2.className = "row-2";

    const statusSelect = document.createElement("select");
    statusSelect.className = "brief-status";
    for (const opt of ["Confirmed", "Unclear", "Missing"]) {
      const o = document.createElement("option");
      o.value = opt;
      o.textContent = opt;
      o.selected = field.status === opt;
      statusSelect.append(o);
    }
    statusSelect.addEventListener("change", () => {
      badge.className = `badge ${statusSelect.value}`;
      badge.textContent = statusSelect.value;
    });

    const quoteInput = document.createElement("input");
    quoteInput.type = "text";
    quoteInput.className = "brief-quote";
    quoteInput.placeholder = "Exact quote from original request (required if Confirmed)";
    quoteInput.value = field.quote || "";

    row2.append(statusSelect, quoteInput);
    card.append(header, valInput, row2);
    fieldsContainer.append(card);
  }

  renderQuestions(p.questions || []);

  // Testing View
  const testBadge = document.getElementById("test-approval-badge");
  testBadge.textContent = p.test_approved ? "Test Approved" : "Test Not Approved";
  testBadge.className = "badge" + (p.test_approved ? " approved" : "");
  document.getElementById("test-instructions").value = p.test_instructions || "";
  renderSubmissions(p.submissions || []);

  // Final View
  const finalBadge = document.getElementById("final-approval-badge");
  finalBadge.textContent = p.final_approved ? "Approved for Export" : "Not Approved";
  finalBadge.className = "badge" + (p.final_approved ? " approved" : "");
  document.getElementById("final-approved-at").textContent = p.final_approved_at
    ? `Approved at ${new Date(p.final_approved_at).toLocaleString()}`
    : "";
  document.getElementById("final-message").value = p.final_message || "";
  document.getElementById("btn-copy-final").disabled = !p.final_approved;
  document.getElementById("btn-download-final").disabled = !p.final_approved;
}

function renderQuestions(questions) {
  const container = document.getElementById("questions-container");
  container.replaceChildren();
  if (questions.length === 0) {
    const p = document.createElement("p");
    p.className = "muted";
    p.textContent = "No clarification questions yet.";
    container.append(p);
    return;
  }
  questions.forEach((q) => addQuestionRow(q));
}

function addQuestionRow(q = { question: "", answer: "", resolved: false }) {
  const container = document.getElementById("questions-container");
  const placeholder = container.querySelector("p.muted");
  if (placeholder) placeholder.remove();

  const row = document.createElement("div");
  row.className = "question-row";

  const qInput = document.createElement("input");
  qInput.type = "text";
  qInput.className = "q-text";
  qInput.placeholder = "Clarification question for client...";
  qInput.value = q.question || "";

  const aInput = document.createElement("input");
  aInput.type = "text";
  aInput.className = "q-answer";
  aInput.placeholder = "Client answer / agency note (optional)...";
  aInput.value = q.answer || "";

  const controls = document.createElement("div");
  controls.className = "question-controls";

  const label = document.createElement("label");
  const cb = document.createElement("input");
  cb.type = "checkbox";
  cb.className = "q-resolved";
  cb.checked = Boolean(q.resolved);
  label.append(cb, " Resolved");

  const rmBtn = document.createElement("button");
  rmBtn.type = "button";
  rmBtn.className = "btn btn-danger btn-sm";
  rmBtn.textContent = "Remove";
  rmBtn.addEventListener("click", () => row.remove());

  controls.append(label, rmBtn);
  row.append(qInput, aInput, controls);
  container.append(row);
}

function collectBriefPayload() {
  const brief = {};
  document.querySelectorAll(".brief-field-card").forEach((card) => {
    const section = card.dataset.section;
    brief[section] = {
      value: card.querySelector(".brief-val").value,
      status: card.querySelector(".brief-status").value,
      quote: card.querySelector(".brief-quote").value,
    };
  });
  const questions = [];
  document.querySelectorAll(".question-row").forEach((row) => {
    const text = row.querySelector(".q-text").value.trim();
    if (text) {
      questions.push({
        question: text,
        answer: row.querySelector(".q-answer").value.trim(),
        resolved: row.querySelector(".q-resolved").checked,
      });
    }
  });
  return { brief, questions };
}

function renderSubmissions(submissions) {
  const list = document.getElementById("submissions-list");
  list.replaceChildren();
  for (const s of submissions) {
    const card = document.createElement("div");
    card.className = "card";

    const header = document.createElement("div");
    header.className = "card-header-row";
    const h3 = document.createElement("h3");
    h3.textContent = s.freelancer_name;
    const badge = document.createElement("span");
    badge.className = "badge" + (s.shortlisted ? " approved" : "");
    badge.textContent = s.shortlisted ? "Shortlisted" : "Under Review";
    header.append(h3, badge);

    const body = document.createElement("pre");
    body.className = "verbatim-text";
    body.textContent = s.content;

    const actions = document.createElement("div");
    actions.className = "form-actions";

    const toggleBtn = document.createElement("button");
    toggleBtn.type = "button";
    toggleBtn.className = s.shortlisted ? "btn btn-outline btn-sm" : "btn btn-accent btn-sm";
    toggleBtn.textContent = s.shortlisted ? "Remove Shortlist" : "Shortlist Freelancer";
    toggleBtn.addEventListener("click", async () => {
      try {
        const data = await api(
          `/api/projects/${state.currentProject.id}/submissions/${s.id}/shortlist`,
          { method: "PATCH", body: JSON.stringify({ shortlisted: !s.shortlisted }) }
        );
        state.currentProject = data.project;
        renderAllProjectViews();
      } catch (err) {
        showToast(err.message, true);
      }
    });

    const aiScoreBtn = document.createElement("button");
    aiScoreBtn.type = "button";
    aiScoreBtn.className = "btn btn-outline btn-sm";
    aiScoreBtn.textContent = "AI Score (Advisory)";
    aiScoreBtn.addEventListener("click", async () => {
      aiScoreBtn.disabled = true;
      aiScoreBtn.textContent = "Scoring...";
      try {
        const data = await api(
          `/api/projects/${state.currentProject.id}/submissions/${s.id}/ai-score`,
          { method: "POST" }
        );
        state.currentProject = data.project;
        renderAllProjectViews();
        showToast("Advisory AI score added. Human makes final selection.");
      } catch (err) {
        showToast(err.message, true);
      } finally {
        aiScoreBtn.disabled = false;
        aiScoreBtn.textContent = "AI Score (Advisory)";
      }
    });

    actions.append(toggleBtn, aiScoreBtn);

    if (s.ai_score !== null && s.ai_score !== undefined) {
      const scoreEl = document.createElement("p");
      scoreEl.className = "muted";
      scoreEl.textContent = `Advisory AI Score: ${s.ai_score}/10 — ${s.ai_notes || ""}`;
      card.append(header, scoreEl, body, actions);
    } else {
      card.append(header, body, actions);
    }
    list.append(card);
  }
}

async function copyTextSafely(text) {
  if (navigator.clipboard && window.isSecureContext) {
    await navigator.clipboard.writeText(text);
    return;
  }
  const ta = document.createElement("textarea");
  ta.value = text;
  ta.style.position = "fixed";
  ta.style.opacity = "0";
  document.body.appendChild(ta);
  ta.select();
  document.execCommand("copy");
  ta.remove();
}

document.addEventListener("DOMContentLoaded", () => {
  const brandHome = document.getElementById("brand-home");
  brandHome.addEventListener("click", () => setView("landing"));
  brandHome.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      setView("landing");
    }
  });

  document.querySelectorAll(".nav-link[data-scroll]").forEach((link) => {
    link.addEventListener("click", (e) => {
      e.preventDefault();
      setView("landing");
      const target = document.getElementById(link.dataset.scroll);
      if (target) target.scrollIntoView({ behavior: "smooth" });
    });
  });

  document.getElementById("btn-nav-dashboard").addEventListener("click", loadDashboard);
  document.getElementById("btn-nav-new").addEventListener("click", () => setView("input"));
  document.getElementById("btn-hero-start").addEventListener("click", () => setView("input"));
  document.getElementById("btn-hero-demo").addEventListener("click", () => loadSamplesAndOpen());
  document.getElementById("btn-preview-open").addEventListener("click", () =>
    loadSamplesAndOpen({ openFirstEditor: true })
  );
  document.getElementById("btn-how-workspace").addEventListener("click", loadDashboard);
  document.getElementById("btn-cta-launch").addEventListener("click", loadDashboard);
  document.getElementById("btn-dash-new").addEventListener("click", () => setView("input"));
  document.getElementById("btn-input-cancel").addEventListener("click", loadDashboard);

  document.getElementById("btn-load-samples").addEventListener("click", async () => {
    try {
      await api("/api/projects/seed-samples", { method: "POST" });
      showToast("Sample dummy projects loaded.");
      await loadDashboard();
    } catch (err) {
      showToast(err.message, true);
    }
  });

  document.querySelectorAll(".step-pill").forEach((pill) => {
    pill.addEventListener("click", () => {
      const step = pill.dataset.step;
      if (step === "landing") setView("landing");
      else if (step === "dashboard") loadDashboard();
      else setView(step);
    });
  });

  document.getElementById("form-create-project").addEventListener("submit", async (e) => {
    e.preventDefault();
    const original_request = document.getElementById("input-request").value.trim();
    const companiesRaw = document.getElementById("input-companies").value;
    const company_names = companiesRaw
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    try {
      const data = await api("/api/projects", {
        method: "POST",
        body: JSON.stringify({ original_request, company_names }),
      });
      document.getElementById("form-create-project").reset();
      state.currentProject = data.project;
      renderAllProjectViews();
      setView("brief");
      showToast("Project created. Edit manually or click 'Draft with AI'.");
    } catch (err) {
      showToast(err.message, true);
    }
  });

  document.getElementById("btn-add-question").addEventListener("click", () => addQuestionRow());

  document.getElementById("btn-ai-extract").addEventListener("click", async () => {
    const btn = document.getElementById("btn-ai-extract");
    btn.disabled = true;
    btn.textContent = "Drafting...";
    try {
      const data = await api(`/api/projects/${state.currentProject.id}/ai-extract`, {
        method: "POST",
      });
      state.currentProject = data.project;
      renderAllProjectViews();
      showToast("AI draft ready. Review and edit before approving.");
    } catch (err) {
      showToast(err.message, true);
    } finally {
      btn.disabled = false;
      btn.textContent = "Draft with AI";
    }
  });

  document.getElementById("btn-save-brief").addEventListener("click", async () => {
    try {
      const payload = collectBriefPayload();
      const data = await api(`/api/projects/${state.currentProject.id}/brief`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      state.currentProject = data.project;
      renderAllProjectViews();
      showToast("Brief saved. Approvals reset until re-approved.");
    } catch (err) {
      showToast(err.message, true);
    }
  });

  document.getElementById("btn-approve-brief").addEventListener("click", async () => {
    try {
      const payload = collectBriefPayload();
      await api(`/api/projects/${state.currentProject.id}/brief`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      const data = await api(`/api/projects/${state.currentProject.id}/brief/approve`, {
        method: "POST",
      });
      state.currentProject = data.project;
      renderAllProjectViews();
      showToast("Brief approved.");
    } catch (err) {
      showToast(err.message, true);
    }
  });

  document.getElementById("btn-ai-test").addEventListener("click", async () => {
    const btn = document.getElementById("btn-ai-test");
    btn.disabled = true;
    btn.textContent = "Drafting...";
    try {
      const data = await api(`/api/projects/${state.currentProject.id}/ai-test`, {
        method: "POST",
      });
      state.currentProject = data.project;
      renderAllProjectViews();
      showToast("AI sample test drafted. Review and approve before sharing.");
    } catch (err) {
      showToast(err.message, true);
    } finally {
      btn.disabled = false;
      btn.textContent = "Draft Test with AI";
    }
  });

  document.getElementById("btn-save-test").addEventListener("click", async () => {
    try {
      const instructions = document.getElementById("test-instructions").value;
      const data = await api(`/api/projects/${state.currentProject.id}/test`, {
        method: "PUT",
        body: JSON.stringify({ instructions }),
      });
      state.currentProject = data.project;
      renderAllProjectViews();
      showToast("Sample test saved.");
    } catch (err) {
      showToast(err.message, true);
    }
  });

  document.getElementById("btn-approve-test").addEventListener("click", async () => {
    try {
      const instructions = document.getElementById("test-instructions").value;
      await api(`/api/projects/${state.currentProject.id}/test`, {
        method: "PUT",
        body: JSON.stringify({ instructions }),
      });
      const data = await api(`/api/projects/${state.currentProject.id}/test/approve`, {
        method: "POST",
      });
      state.currentProject = data.project;
      renderAllProjectViews();
      showToast("Sample test approved.");
    } catch (err) {
      showToast(err.message, true);
    }
  });

  document.getElementById("form-add-submission").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const freelancer_name = document.getElementById("sub-name").value.trim();
      const content = document.getElementById("sub-content").value.trim();
      const data = await api(`/api/projects/${state.currentProject.id}/submissions`, {
        method: "POST",
        body: JSON.stringify({ freelancer_name, content }),
      });
      document.getElementById("form-add-submission").reset();
      state.currentProject = data.project;
      renderAllProjectViews();
      showToast("Submission added.");
    } catch (err) {
      showToast(err.message, true);
    }
  });

  document.getElementById("btn-ai-final").addEventListener("click", async () => {
    const btn = document.getElementById("btn-ai-final");
    btn.disabled = true;
    btn.textContent = "Drafting...";
    try {
      const data = await api(`/api/projects/${state.currentProject.id}/ai-final`, {
        method: "POST",
      });
      state.currentProject = data.project;
      renderAllProjectViews();
      showToast("AI final message drafted. Review and approve before exporting.");
    } catch (err) {
      showToast(err.message, true);
    } finally {
      btn.disabled = false;
      btn.textContent = "Draft Final Message with AI";
    }
  });

  document.getElementById("btn-save-final").addEventListener("click", async () => {
    try {
      const message = document.getElementById("final-message").value;
      const data = await api(`/api/projects/${state.currentProject.id}/final`, {
        method: "PUT",
        body: JSON.stringify({ message }),
      });
      state.currentProject = data.project;
      renderAllProjectViews();
      showToast("Final message saved. Approval reset.");
    } catch (err) {
      showToast(err.message, true);
    }
  });

  document.getElementById("btn-approve-final").addEventListener("click", async () => {
    try {
      const message = document.getElementById("final-message").value;
      await api(`/api/projects/${state.currentProject.id}/final`, {
        method: "PUT",
        body: JSON.stringify({ message }),
      });
      const data = await api(`/api/projects/${state.currentProject.id}/final/approve`, {
        method: "POST",
      });
      state.currentProject = data.project;
      renderAllProjectViews();
      showToast("Final brief approved for export.");
    } catch (err) {
      showToast(err.message, true);
    }
  });

  document.getElementById("btn-copy-final").addEventListener("click", async () => {
    try {
      const data = await api(`/api/projects/${state.currentProject.id}/final/export`);
      await copyTextSafely(data.message);
      showToast("Approved brief copied to clipboard.");
    } catch (err) {
      showToast(err.message, true);
    }
  });

  document.getElementById("btn-download-final").addEventListener("click", () => {
    window.location.href = `/api/projects/${state.currentProject.id}/final/export?download=true`;
  });

  setView("landing");
  refreshAIStatus();
});
