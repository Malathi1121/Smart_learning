/* Smart LMS Frontend — Connects cleanly to Modules M1 through M6 */

const state = {
  token: localStorage.getItem("smart_lms_token") || "",
  user: null,
  roles: [],
  skills: [],
  activeQuizCourseId: null,
};

const LEVEL_LABELS = { 0: "None", 1: "Beginner", 2: "Intermediate", 3: "Advanced" };

async function api(path, options = {}) {
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  if (state.token) headers["Authorization"] = `Bearer ${state.token}`;
  const res = await fetch(path, { ...options, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
  return data;
}

function showToast(msg, isError = false) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.style.background = isError ? "#dc2626" : "#4f46e5";
  el.classList.remove("hidden");
  clearTimeout(window._toastTimer);
  window._toastTimer = setTimeout(() => el.classList.add("hidden"), 3200);
}

function fillDemo(email, password) {
  document.getElementById("login-email").value = email;
  document.getElementById("login-password").value = password;
}
window.fillDemo = fillDemo;

function esc(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

// ---------------- Init & Auth ----------------
async function loadCatalogRefs() {
  const [roles, skills] = await Promise.all([api("/api/roles"), api("/api/skills")]);
  state.roles = roles;
  state.skills = skills;

  const roleOpts = roles.map((r) => `<option value="${r.id}">${esc(r.title)}</option>`).join("");
  document.getElementById("reg-role").innerHTML = roleOpts;
  document.getElementById("prof-role").innerHTML = roleOpts;

  const skillOpts = skills.map((s) => `<option value="${s.id}">${esc(s.name)} (${esc(s.category)})</option>`).join("");
  document.getElementById("add-skill-select").innerHTML = skillOpts;
  document.getElementById("new-course-skill").innerHTML = skillOpts;
}

async function enterApp() {
  document.getElementById("auth-screen").classList.add("hidden");
  document.getElementById("app-shell").classList.remove("hidden");
  document.getElementById("sidebar-user-name").textContent = state.user.name;
  document.getElementById("sidebar-user-email").textContent = state.user.email;
  document.getElementById("sidebar-role-badge").textContent = state.user.role;

  const isStaff = state.user.role === "admin" || state.user.role === "trainer";
  document.getElementById("admin-forms").classList.toggle("hidden", !isStaff);

  await loadCatalogRefs();
  await switchView("dashboard");
}

function logout() {
  state.token = "";
  state.user = null;
  localStorage.removeItem("smart_lms_token");
  document.getElementById("app-shell").classList.add("hidden");
  document.getElementById("auth-screen").classList.remove("hidden");
}

async function switchView(viewName) {
  document.querySelectorAll(".nav-btn").forEach((b) => b.classList.toggle("active", b.dataset.view === viewName));
  document.querySelectorAll(".view").forEach((v) => v.classList.toggle("active", v.id === `view-${viewName}`));

  try {
    if (viewName === "dashboard") await renderDashboard();
    else if (viewName === "recommendations") await renderRecommendations();
    else if (viewName === "progress") await renderProgress();
    else if (viewName === "report") await renderReport();
    else if (viewName === "profile") await renderProfile();
    else if (viewName === "catalog") await renderCatalog();
  } catch (err) {
    showToast(err.message, true);
  }
}
window.switchView = switchView;

// ---------------- M3: Skill Gap Dashboard ----------------
async function renderDashboard() {
  const gap = await api("/api/analysis/gaps");
  document.getElementById("dash-target-role").textContent = gap.target_role_title || "Not selected";
  document.getElementById("stat-readiness").textContent = `${gap.readiness_percent}%`;
  document.getElementById("readiness-bar").style.width = `${gap.readiness_percent}%`;
  document.getElementById("stat-matched").textContent = gap.matched_count;
  document.getElementById("stat-partial").textContent = gap.partial_count;
  document.getElementById("stat-missing").textContent = gap.missing_count;

  const list = document.getElementById("gap-list");
  if (!gap.skills.length) {
    list.innerHTML = `<p class="muted">Select a target role in your profile to run skill gap analysis.</p>`;
    return;
  }

  list.innerHTML = gap.skills
    .map((s) => {
      const cells = [1, 2, 3]
        .map((lvl) => {
          let cls = "gap-cell";
          if (lvl <= s.current_level) cls += " filled";
          else if (lvl <= s.required_level) cls += s.status === "missing" ? " missing" : " partial";
          return `<div class="${cls}" title="Level ${lvl}: ${LEVEL_LABELS[lvl]}"></div>`;
        })
        .join("");

      return `
        <div class="gap-row">
          <div class="gap-row-top">
            <div>
              <strong>${esc(s.skill_name)}</strong>
              <span class="muted"> · ${esc(s.category)} · ${esc(s.priority)} priority</span>
            </div>
            <div class="btn-row" style="align-items:center;">
              <span class="muted">You: <strong>${esc(s.current_level_label)}</strong> / Required: <strong>${esc(s.required_level_label)}</strong></span>
              <span class="badge badge-${s.status}">${s.status}</span>
            </div>
          </div>
          <div class="gap-meter">${cells}</div>
        </div>
      `;
    })
    .join("");
}

// ---------------- M4: Recommendations ----------------
async function renderRecommendations() {
  const data = await api("/api/recommendations");
  const grid = document.getElementById("recommendations-grid");
  if (!data.recommendations.length) {
    grid.innerHTML = `<div class="card"><h3>All Set!</h3><p class="muted">${esc(data.message || "No skill gaps left to close for your target role.")}</p></div>`;
    return;
  }

  grid.innerHTML = data.recommendations
    .map(
      (r) => `
      <div class="rec-card">
        <div class="rec-card-top">
          <h3>${esc(r.title)}</h3>
          <span class="badge badge-${r.gap_type}">${r.gap_type}</span>
        </div>
        <p class="muted">${esc(r.description)}</p>
        <p style="font-size:0.86rem;"><strong>Why:</strong> ${esc(r.reason)}</p>
        <div class="rec-meta">
          <span>Skill: ${esc(r.skill_name)}</span>
          <span>· ${esc(r.difficulty_label)}</span>
          <span>· ${r.duration_hrs} hrs</span>
        </div>
        <div class="rec-actions">
          <button class="btn btn-primary btn-sm" onclick="startCourse(${r.course_id})">
            ${r.progress_status === "in_progress" ? "Continue Course" : "Start Course"}
          </button>
          <button class="btn btn-secondary btn-sm" onclick="openQuiz(${r.course_id})">Take Quiz</button>
          <a class="btn btn-ghost btn-sm" href="${esc(r.content_url)}" target="_blank" rel="noopener">Docs ↗</a>
        </div>
      </div>`
    )
    .join("");
}

async function startCourse(courseId) {
  await api("/api/progress/update", {
    method: "POST",
    body: JSON.stringify({ course_id: courseId, status: "in_progress", percent_complete: 50 }),
  });
  showToast("Course marked In Progress!");
  await switchView("progress");
}
window.startCourse = startCourse;

// ---------------- M5: Progress & Assessments ----------------
async function renderProgress() {
  const rows = await api("/api/progress");
  const tbody = document.getElementById("progress-tbody");
  tbody.innerHTML = rows
    .map(
      (r) => `
      <tr>
        <td><strong>${esc(r.title)}</strong></td>
        <td>${esc(r.skill_name)}</td>
        <td>${esc(r.difficulty_label)}</td>
        <td><span class="badge badge-${r.status}">${r.status.replace("_", " ")}</span></td>
        <td>${r.percent_complete}%</td>
        <td>${r.score !== null && r.score !== undefined ? `${r.score}%` : "—"}</td>
        <td>
          <div class="btn-row">
            ${r.status === "not_started" ? `<button class="btn btn-ghost btn-sm" onclick="startCourse(${r.course_id})">Start</button>` : ""}
            <button class="btn btn-primary btn-sm" onclick="openQuiz(${r.course_id})">Quiz</button>
          </div>
        </td>
      </tr>`
    )
    .join("");
}

async function openQuiz(courseId) {
  const quiz = await api(`/api/assessments/${courseId}`);
  state.activeQuizCourseId = courseId;
  document.getElementById("quiz-title").textContent = quiz.course_title;
  document.getElementById("quiz-subtitle").textContent = `Skill: ${quiz.skill_name} · Pass score: ${quiz.passing_score}%`;
  document.getElementById("quiz-result").classList.add("hidden");

  const form = document.getElementById("quiz-form");
  form.innerHTML =
    quiz.questions
      .map(
        (q, idx) => `
        <div class="quiz-question">
          <strong>Q${idx + 1}. ${esc(q.question)}</strong>
          ${q.options
            .map(
              (opt, oi) => `
              <label class="quiz-option">
                <input type="radio" name="q_${q.id}" value="${oi}" required />
                <span>${esc(opt)}</span>
              </label>`
            )
            .join("")}
        </div>`
      )
      .join("") + `<button type="submit" class="btn btn-primary">Submit Assessment</button>`;

  document.getElementById("quiz-modal").classList.remove("hidden");
}
window.openQuiz = openQuiz;

function closeQuizModal() {
  document.getElementById("quiz-modal").classList.add("hidden");
}
window.closeQuizModal = closeQuizModal;

document.getElementById("quiz-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const fd = new FormData(e.target);
  const answers = {};
  for (const [k, v] of fd.entries()) {
    answers[k.replace("q_", "")] = Number(v);
  }
  const res = await api("/api/assessments/submit", {
    method: "POST",
    body: JSON.stringify({ course_id: state.activeQuizCourseId, answers }),
  });

  const box = document.getElementById("quiz-result");
  box.classList.remove("hidden");
  box.innerHTML = `
    <h4 class="${res.passed ? "text-success" : "text-warning"}">
      ${res.passed ? "Passed!" : "Not Passed Yet"} — Score: ${res.score}% (${res.correct}/${res.total})
    </h4>
    <p class="muted">
      ${res.passed
        ? res.skill_upgraded
          ? `Course completed and <strong>${esc(res.skill_name)}</strong> upgraded to <strong>${esc(res.new_skill_level_label)}</strong>!`
          : `Course marked completed.`
        : `Score at least ${res.passing_score}% to complete this course and upgrade your skill.`}
    </p>
  `;
  showToast(res.passed ? `Passed (${res.score}%)! Skill updated.` : `Scored ${res.score}%. Try again!`);
  await renderProgress();
});

// ---------------- M6: Readiness Report ----------------
async function renderReport() {
  const report = await api("/api/reports");
  const container = document.getElementById("report-container");
  const { learner, summary, skill_gaps, course_progress } = report;

  container.innerHTML = `
    <div class="view-header" style="margin-bottom:1rem;">
      <div>
        <h2>${esc(learner.name)}</h2>
        <p class="muted">${esc(learner.email)} · Target Role: <strong>${esc(learner.target_role_title || "Not Set")}</strong></p>
      </div>
      <span class="muted">Generated: ${esc(report.generated_at)}</span>
    </div>

    <div class="stats-grid">
      <div class="stat-card accent"><span class="stat-label">Readiness Score</span><div class="stat-value">${summary.readiness_percent}%</div></div>
      <div class="stat-card"><span class="stat-label">Matched / Partial / Missing</span><div class="stat-value" style="font-size:1.4rem;">${summary.matched_skills} / ${summary.partial_skills} / ${summary.missing_skills}</div></div>
      <div class="stat-card"><span class="stat-label">Courses Completed</span><div class="stat-value text-success">${summary.courses_completed}</div></div>
      <div class="stat-card"><span class="stat-label">Avg Quiz Score</span><div class="stat-value">${summary.average_score !== null ? `${summary.average_score}%` : "N/A"}</div></div>
    </div>

    <h3>Skill Gap Breakdown</h3>
    <div class="table-wrap" style="margin-bottom:1.25rem;">
      <table>
        <thead><tr><th>Skill</th><th>Current Level</th><th>Required Level</th><th>Priority</th><th>Status</th></tr></thead>
        <tbody>
          ${skill_gaps
            .map(
              (s) => `<tr><td>${esc(s.skill_name)}</td><td>${esc(s.current_level_label)}</td><td>${esc(s.required_level_label)}</td><td>${esc(s.priority)}</td><td><span class="badge badge-${s.status}">${s.status}</span></td></tr>`
            )
            .join("")}
        </tbody>
      </table>
    </div>

    <h3>Tracked Courses &amp; Assessments</h3>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Course</th><th>Skill</th><th>Status</th><th>Progress</th><th>Score</th></tr></thead>
        <tbody>
          ${course_progress.length
            ? course_progress
                .map(
                  (c) => `<tr><td>${esc(c.title)}</td><td>${esc(c.skill_name)}</td><td><span class="badge badge-${c.status}">${c.status.replace("_", " ")}</span></td><td>${c.percent_complete}%</td><td>${c.score !== null ? `${c.score}%` : "—"}</td></tr>`
                )
                .join("")
            : `<tr><td colspan="5" class="muted">No courses started yet.</td></tr>`}
        </tbody>
      </table>
    </div>
  `;
}

document.getElementById("export-csv-btn").addEventListener("click", () => {
  window.location.href = `/api/reports/export?token=${encodeURIComponent(state.token)}`;
});

// ---------------- M1: Profile ----------------
async function renderProfile() {
  const profile = await api("/api/profile");
  state.user = profile;
  document.getElementById("prof-name").value = profile.name;
  document.getElementById("prof-role").value = profile.target_role_id || "";

  const skillsEl = document.getElementById("profile-skills-list");
  skillsEl.innerHTML = profile.skills.length
    ? profile.skills
        .map(
          (s) => `
          <span class="chip">
            ${esc(s.skill_name)} · <strong>${esc(s.level_label)}</strong>
            <button type="button" title="Remove skill" onclick="removeSkill(${s.skill_id})">×</button>
          </span>`
        )
        .join("")
    : `<p class="muted">No skills added yet.</p>`;

  const compEl = document.getElementById("profile-completed-list");
  compEl.innerHTML = profile.completed_courses.length
    ? profile.completed_courses
        .map((c) => `<div>• <strong>${esc(c.title)}</strong> (${esc(c.skill_name)}) — Score: ${c.score ?? "N/A"}%</div>`)
        .join("")
    : `No completed courses yet.`;
}

document.getElementById("profile-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const name = document.getElementById("prof-name").value.trim();
  const target_role_id = Number(document.getElementById("prof-role").value);
  state.user = await api("/api/profile", { method: "PUT", body: JSON.stringify({ name, target_role_id }) });
  document.getElementById("sidebar-user-name").textContent = state.user.name;
  showToast("Profile updated! Skill gaps recalculated.");
});

document.getElementById("add-skill-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const skill_id = Number(document.getElementById("add-skill-select").value);
  const level = Number(document.getElementById("add-skill-level").value);
  const updated = state.user.skills.filter((s) => s.skill_id !== skill_id).map((s) => ({ skill_id: s.skill_id, level: s.level }));
  updated.push({ skill_id, level });
  await api("/api/profile", { method: "PUT", body: JSON.stringify({ skills: updated }) });
  showToast("Skill saved!");
  await renderProfile();
});

async function removeSkill(skillId) {
  const updated = state.user.skills.filter((s) => s.skill_id !== skillId).map((s) => ({ skill_id: s.skill_id, level: s.level }));
  await api("/api/profile", { method: "PUT", body: JSON.stringify({ skills: updated }) });
  showToast("Skill removed.");
  await renderProfile();
}
window.removeSkill = removeSkill;

// ---------------- M2: Catalog ----------------
async function renderCatalog() {
  await loadCatalogRefs();
  const grid = document.getElementById("catalog-roles-grid");
  grid.innerHTML = state.roles
    .map(
      (r) => `
      <div class="rec-card">
        <h3>${esc(r.title)}</h3>
        <p class="muted">${esc(r.description)}</p>
        <div class="chip-list">
          ${r.required_skills
            .map((q) => `<span class="chip">${esc(q.skill_name)} · L${q.required_level}</span>`)
            .join("")}
        </div>
      </div>`
    )
    .join("");
}

document.getElementById("admin-skill-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const name = document.getElementById("new-skill-name").value.trim();
  const category = document.getElementById("new-skill-cat").value.trim();
  await api("/api/skills", { method: "POST", body: JSON.stringify({ name, category }) });
  e.target.reset();
  showToast(`Skill '${name}' added!`);
  await renderCatalog();
});

document.getElementById("admin-course-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  await api("/api/courses", {
    method: "POST",
    body: JSON.stringify({
      title: document.getElementById("new-course-title").value.trim(),
      skill_id: Number(document.getElementById("new-course-skill").value),
      difficulty: Number(document.getElementById("new-course-diff").value),
      duration_hrs: Number(document.getElementById("new-course-hrs").value),
      description: document.getElementById("new-course-desc").value.trim(),
    }),
  });
  e.target.reset();
  showToast("New course & quiz created!");
  await renderCatalog();
});

// ---------------- Wire Events ----------------
document.querySelectorAll(".nav-btn").forEach((btn) =>
  btn.addEventListener("click", () => switchView(btn.dataset.view))
);
document.getElementById("logout-btn").addEventListener("click", logout);

document.getElementById("tab-login").addEventListener("click", () => {
  document.getElementById("tab-login").classList.add("active");
  document.getElementById("tab-register").classList.remove("active");
  document.getElementById("login-form").classList.remove("hidden");
  document.getElementById("register-form").classList.add("hidden");
});
document.getElementById("tab-register").addEventListener("click", () => {
  document.getElementById("tab-register").classList.add("active");
  document.getElementById("tab-login").classList.remove("active");
  document.getElementById("register-form").classList.remove("hidden");
  document.getElementById("login-form").classList.add("hidden");
});

document.getElementById("login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const errEl = document.getElementById("auth-error");
  errEl.classList.add("hidden");
  try {
    const res = await api("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({
        email: document.getElementById("login-email").value.trim(),
        password: document.getElementById("login-password").value,
      }),
    });
    state.token = res.token;
    state.user = res.user;
    localStorage.setItem("smart_lms_token", res.token);
    await enterApp();
  } catch (err) {
    errEl.textContent = err.message;
    errEl.classList.remove("hidden");
  }
});

document.getElementById("register-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const errEl = document.getElementById("auth-error");
  errEl.classList.add("hidden");
  try {
    const res = await api("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({
        name: document.getElementById("reg-name").value.trim(),
        email: document.getElementById("reg-email").value.trim(),
        password: document.getElementById("reg-password").value,
        target_role_id: Number(document.getElementById("reg-role").value),
      }),
    });
    state.token = res.token;
    state.user = res.user;
    localStorage.setItem("smart_lms_token", res.token);
    await enterApp();
  } catch (err) {
    errEl.textContent = err.message;
    errEl.classList.remove("hidden");
  }
});

// Boot
(async function boot() {
  try {
    await loadCatalogRefs();
    if (state.token) {
      state.user = await api("/api/profile");
      await enterApp();
    }
  } catch {
    logout();
  }
})();
