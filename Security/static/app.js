(() => {
  const TOKEN_KEY = "thakur_people_token";
  const state = {
    token: sessionStorage.getItem(TOKEN_KEY),
    user: null,
    view: "overview",
    employees: [],
    unprofiled: [],
  };

  const loginScreen = document.getElementById("loginScreen");
  const portalShell = document.getElementById("portalShell");
  const loginForm = document.getElementById("loginForm");
  const loginError = document.getElementById("loginError");
  const sideNav = document.getElementById("sideNav");
  const pageContent = document.getElementById("pageContent");
  const modal = document.getElementById("modal");
  const toastRegion = document.getElementById("toastRegion");

  class ApiError extends Error {
    constructor(message, status) {
      super(message);
      this.status = status;
    }
  }

  function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, (character) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    })[character]);
  }

  function errorText(detail, fallback) {
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      return detail.map((item) => item.msg || "Invalid input").join(" · ");
    }
    return fallback;
  }

  async function request(path, options = {}) {
    const headers = { Accept: "application/json", ...(options.headers || {}) };
    let body = options.body;

    if (state.token) headers.Authorization = `Bearer ${state.token}`;
    if (body && typeof body !== "string") {
      headers["Content-Type"] = "application/json";
      body = JSON.stringify(body);
    }

    const response = await fetch(path, { ...options, headers, body });
    if (response.status === 204) return null;

    const text = await response.text();
    let payload = null;
    if (text) {
      try {
        payload = JSON.parse(text);
      } catch {
        payload = text;
      }
    }

    if (!response.ok) {
      if (response.status === 401 && state.token) {
        signOut();
        throw new ApiError("Your session expired. Please sign in again.", 401);
      }
      throw new ApiError(
        errorText(payload && payload.detail, `Request failed (${response.status})`),
        response.status,
      );
    }
    return payload;
  }

  function notify(message, type = "success") {
    const toast = document.createElement("div");
    toast.className = `toast${type === "error" ? " error" : ""}`;
    toast.textContent = message;
    toastRegion.append(toast);
    window.setTimeout(() => toast.remove(), 3600);
  }

  function initials(name) {
    const parts = String(name || "Thakur").trim().split(/\s+/).filter(Boolean);
    return parts.slice(0, 2).map((part) => part[0].toUpperCase()).join("");
  }

  function displayName(account) {
    return account?.full_name || account?.username || "Team member";
  }

  function formattedDate(value) {
    if (!value) return "Not set";
    const date = new Date(`${value}T00:00:00`);
    if (Number.isNaN(date.getTime())) return value;
    return new Intl.DateTimeFormat(undefined, {
      day: "numeric",
      month: "short",
      year: "numeric",
    }).format(date);
  }

  function showLogin(message = "") {
    portalShell.hidden = true;
    loginScreen.hidden = false;
    loginError.textContent = message;
    loginError.hidden = !message;
  }

  function signOut() {
    sessionStorage.removeItem(TOKEN_KEY);
    state.token = null;
    state.user = null;
    state.employees = [];
    state.unprofiled = [];
    showLogin();
  }

  function navigationItems() {
    if (state.user.role === "admin") {
      return [
        { id: "overview", label: "Overview", number: "01" },
        { id: "people", label: "People", number: "02" },
      ];
    }
    if (state.user.role === "ceo") {
      return [{ id: "overview", label: "Overview", number: "01" }];
    }
    return [
      { id: "overview", label: "My overview", number: "01" },
      { id: "growth", label: "Skills & education", number: "02" },
    ];
  }

  function renderNavigation() {
    sideNav.innerHTML = navigationItems().map((item) => `
      <button class="nav-item${state.view === item.id ? " active" : ""}"
              type="button" data-view="${item.id}">
        <span class="nav-icon" aria-hidden="true">${item.number}</span>
        <span>${item.label}</span>
      </button>
    `).join("");
  }

  async function enterPortal(user) {
    state.user = user;
    state.view = "overview";
    loginScreen.hidden = true;
    portalShell.hidden = false;

    document.getElementById("topbarName").textContent = displayName(user);
    document.getElementById("topbarUsername").textContent = `@${user.username}`;
    document.getElementById("topbarAvatar").textContent = initials(displayName(user));
    document.getElementById("topbarRole").textContent = `${user.role} workspace`;
    renderNavigation();
    await renderPage();
  }

  function pageHeading(kicker, title, description, actions = "") {
    return `
      <section class="page-heading">
        <div>
          <div class="eyebrow">${escapeHtml(kicker)}</div>
          <h1>${escapeHtml(title)}</h1>
          <p>${escapeHtml(description)}</p>
        </div>
        ${actions ? `<div class="page-actions">${actions}</div>` : ""}
      </section>
    `;
  }

  function employeeTableRows(profiles, includeActions = false) {
    if (!profiles.length) {
      return `<tr><td colspan="${includeActions ? 5 : 4}">
        <div class="empty-state"><strong>No employees to show</strong>
        Employee profiles will appear here once they are added.</div>
      </td></tr>`;
    }
    return profiles.map((profile) => {
      const account = profile.user;
      const id = Number(account.id);
      const name = displayName(account);
      const actions = includeActions ? `
        <td>
          <div class="table-actions">
            <button class="text-button" type="button" data-action="edit-employee"
                    data-id="${id}">Edit</button>
            ${account.disabled
              ? ""
              : `<button class="text-button danger" type="button"
                         data-action="disable-employee" data-id="${id}">Disable</button>`}
          </div>
        </td>
      ` : "";
      return `
        <tr>
          <td>
            <div class="employee-cell">
              <span class="avatar avatar-table">${escapeHtml(initials(name))}</span>
              <span class="employee-name">
                <strong>${escapeHtml(name)}</strong>
                <span>${escapeHtml(account.username)}</span>
              </span>
            </div>
          </td>
          <td>${escapeHtml(profile.job_title)}</td>
          <td>${escapeHtml(profile.department)}</td>
          <td><span class="badge${account.disabled ? " inactive" : ""}">
            ${account.disabled ? "Inactive" : "Active"}
          </span></td>
          ${actions}
        </tr>
      `;
    }).join("");
  }

  function renderEmployeeTable(profiles, includeActions = false) {
    return `
      <div class="table-wrap">
        <table class="data-table">
          <thead><tr>
            <th>Employee</th><th>Job title</th><th>Department</th><th>Status</th>
            ${includeActions ? "<th><span class=\"sr-only\">Actions</span></th>" : ""}
          </tr></thead>
          <tbody>${employeeTableRows(profiles, includeActions)}</tbody>
        </table>
      </div>
    `;
  }

  function departmentCounts(profiles) {
    const counts = new Map();
    profiles.filter((profile) => !profile.user.disabled).forEach((profile) => {
      const department = profile.department || "Unassigned";
      counts.set(department, (counts.get(department) || 0) + 1);
    });
    return [...counts.entries()].sort((left, right) => left[0].localeCompare(right[0]));
  }

  function renderDepartmentBars(entries) {
    if (!entries.length) return `<div class="empty-chart">Department data will appear here.</div>`;
    const maximum = Math.max(...entries.map(([, count]) => count), 1);
    return `<div class="department-list">${entries.map(([department, count]) => `
      <div class="department-row">
        <div class="department-meta">
          <span>${escapeHtml(department)}</span><strong>${count}</strong>
        </div>
        <div class="bar-track">
          <div class="bar-fill" style="width:${Math.round((count / maximum) * 100)}%"></div>
        </div>
      </div>
    `).join("")}</div>`;
  }

  function renderAdminOverview() {
    const active = state.employees.filter((profile) => !profile.user.disabled).length;
    const departments = departmentCounts(state.employees);
    const recent = [...state.employees]
      .sort((left, right) => right.start_date.localeCompare(left.start_date))
      .slice(0, 5);
    const unprofiled = state.unprofiled.length
      ? `<div class="unprofiled-list">${state.unprofiled.map((account) => `
          <div class="unprofiled-item">
            <div>
              <strong>${escapeHtml(displayName(account))}</strong>
              <span>${escapeHtml(account.email || account.username)}</span>
            </div>
            <button class="text-button" type="button" data-action="complete-profile"
                    data-id="${Number(account.id)}">Complete profile</button>
          </div>
        `).join("")}</div>`
      : `<div class="empty-chart">All employee accounts have profiles.</div>`;

    pageContent.innerHTML = `
      ${pageHeading(
        "PEOPLE OPERATIONS",
        `Good to see you, ${displayName(state.user).split(" ")[0]}.`,
        "A clear view of your people, teams, and company records.",
        `<button class="button button-primary" type="button" data-action="create-employee">
          <span aria-hidden="true">+</span> Add employee
        </button>`,
      )}
      <section class="metric-grid" aria-label="People overview">
        <article class="metric-card accent-card">
          <div class="metric-label">Active employees</div>
          <div class="metric-value">${active}</div>
          <div class="metric-detail">With a completed employee profile</div>
        </article>
        <article class="metric-card">
          <div class="metric-label">Departments</div>
          <div class="metric-value">${departments.length}</div>
          <div class="metric-detail">Across active employee profiles</div>
        </article>
        <article class="metric-card">
          <div class="metric-label">Profiles to complete</div>
          <div class="metric-value">${state.unprofiled.length}</div>
          <div class="metric-detail">Employee accounts without a profile</div>
        </article>
      </section>
      <section class="content-grid">
        <article class="panel">
          <header class="panel-head">
            <div><h2>Recent team members</h2><p>Latest employee start dates</p></div>
            <button class="text-button" type="button" data-view="people">View directory</button>
          </header>
          ${renderEmployeeTable(recent)}
        </article>
        <div>
          <article class="panel">
            <header class="panel-head">
              <div><h2>Team distribution</h2><p>Active employees by department</p></div>
            </header>
            <div class="panel-body">${renderDepartmentBars(departments)}</div>
          </article>
          <article class="panel">
            <header class="panel-head">
              <div><h2>Needs attention</h2><p>Accounts waiting for profile details</p></div>
            </header>
            <div class="panel-body">${unprofiled}</div>
          </article>
        </div>
      </section>
    `;
  }

  function renderPeoplePage() {
    pageContent.innerHTML = `
      ${pageHeading(
        "DIRECTORY",
        "Your people.",
        "Manage employee records and keep the company directory current.",
        `<button class="button button-primary" type="button" data-action="create-employee">
          <span aria-hidden="true">+</span> Add employee
        </button>`,
      )}
      <div class="toolbar">
        <label class="search-box">
          <span aria-hidden="true">⌕</span>
          <input id="employeeSearch" type="search" placeholder="Search name, username, department">
        </label>
        <span class="result-count" id="employeeCount"></span>
      </div>
      <section class="panel">
        <div id="employeeTable"></div>
      </section>
    `;
    updatePeopleTable("");
  }

  function updatePeopleTable(query) {
    const table = document.getElementById("employeeTable");
    if (!table) return;
    const normalized = query.trim().toLowerCase();
    const matches = state.employees.filter((profile) => {
      const searchable = [
        profile.user.full_name,
        profile.user.username,
        profile.user.email,
        profile.department,
        profile.job_title,
      ].join(" ").toLowerCase();
      return searchable.includes(normalized);
    });
    table.innerHTML = renderEmployeeTable(matches, true);
    const count = document.getElementById("employeeCount");
    if (count) count.textContent = `${matches.length} of ${state.employees.length} profiles`;
  }

  function renderCeoDashboard(data) {
    const departments = (data.employees_by_department || [])
      .map((item) => [item.department, item.count]);
    pageContent.innerHTML = `
      ${pageHeading(
        "LEADERSHIP VIEW",
        `Welcome, ${displayName(state.user).split(" ")[0]}.`,
        "A high-level view of active people and the teams they make stronger.",
      )}
      <section class="metric-grid" aria-label="Company headcount">
        <article class="metric-card accent-card">
          <div class="metric-label">Active headcount</div>
          <div class="metric-value">${Number(data.active_headcount || 0)}</div>
          <div class="metric-detail">Current active employee accounts</div>
        </article>
        <article class="metric-card">
          <div class="metric-label">Departments</div>
          <div class="metric-value">${departments.length}</div>
          <div class="metric-detail">With active employee profiles</div>
        </article>
        <article class="metric-card">
          <div class="metric-label">Company</div>
          <div class="metric-value">TH</div>
          <div class="metric-detail">People working toward one future</div>
        </article>
      </section>
      <section class="panel">
        <header class="panel-head">
          <div><h2>People by department</h2><p>Active employees with a completed profile</p></div>
        </header>
        <div class="panel-body">${renderDepartmentBars(departments)}</div>
      </section>
    `;
  }

  function renderProfile(profile) {
    const account = profile.user;
    const manager = profile.manager_user_id === null
      ? "No manager assigned"
      : `Employee ID ${profile.manager_user_id}`;
    pageContent.innerHTML = `
      ${pageHeading(
        "YOUR SPACE",
        "Your profile.",
        "A snapshot of your role and place in the Thakur team.",
      )}
      <section class="profile-hero">
        <span class="avatar">${escapeHtml(initials(displayName(account)))}</span>
        <div>
          <h2>${escapeHtml(displayName(account))}</h2>
          <p>${escapeHtml(profile.job_title)} · ${escapeHtml(profile.department)}</p>
        </div>
        <span class="badge">${escapeHtml(account.role)}</span>
      </section>
      <section class="panel" style="margin-top:16px">
        <header class="panel-head">
          <div><h2>Work details</h2><p>Your current company information</p></div>
        </header>
        <div class="panel-body facts-grid">
          <div class="fact"><span>Company email</span><strong>${escapeHtml(account.email || "Not set")}</strong></div>
          <div class="fact"><span>Department</span><strong>${escapeHtml(profile.department)}</strong></div>
          <div class="fact"><span>Work location</span><strong>${escapeHtml(profile.work_location)}</strong></div>
          <div class="fact"><span>Start date</span><strong>${escapeHtml(formattedDate(profile.start_date))}</strong></div>
          <div class="fact"><span>Work phone</span><strong>${escapeHtml(profile.work_phone || "Not set")}</strong></div>
          <div class="fact"><span>Manager</span><strong>${escapeHtml(manager)}</strong></div>
        </div>
      </section>
      <section class="profile-shortcut">
        <div><span class="eyebrow">KEEP GROWING</span><strong>Showcase your skills and learning.</strong></div>
        <button class="button button-primary" type="button" data-view="growth">Open my learning</button>
      </section>
    `;
  }

  function renderMissingProfile() {
    pageContent.innerHTML = `
      ${pageHeading("YOUR SPACE", "Profile in progress.", "Your account is active, but your employee profile is not set up yet.")}
      <section class="panel"><div class="empty-state">
        <strong>Your profile is being prepared</strong>
        Please contact your administrator to complete your employee profile.
      </div></section>
    `;
  }

  function renderGrowth(skills, education) {
    const skillContent = skills.length
      ? `<div class="tag-list">${skills.map((skill) => `
          <span class="skill-tag">${escapeHtml(skill.name)}</span>
        `).join("")}</div>`
      : `<div class="empty-chart">Your skills will appear here as you add them.</div>`;
    const educationContent = education.length
      ? `<div class="education-list">${education.map((item) => `
          <div class="education-item">
            <span class="timeline-dot"></span>
            <div>
              <strong>${escapeHtml(item.qualification)} · ${escapeHtml(item.institution)}</strong>
              <p>${escapeHtml(item.field_of_study || "Field not specified")} · ${item.start_year}–${item.end_year || "Present"}</p>
            </div>
          </div>
        `).join("")}</div>`
      : `<div class="empty-chart">Add your education to build your profile.</div>`;

    pageContent.innerHTML = `
      ${pageHeading(
        "YOUR GROWTH",
        "Skills & education.",
        "Keep your experience and learning in one thoughtful place.",
      )}
      <section class="content-grid">
        <article class="panel">
          <header class="panel-head">
            <div><h2>Skills</h2><p>What you bring to the team</p></div>
            <button class="button button-soft" type="button" data-action="add-skill">Add skill</button>
          </header>
          <div class="panel-body">${skillContent}</div>
        </article>
        <article class="panel">
          <header class="panel-head">
            <div><h2>Education</h2><p>Your learning journey</p></div>
            <button class="button button-soft" type="button" data-action="add-education">Add education</button>
          </header>
          <div class="panel-body">${educationContent}</div>
        </article>
      </section>
    `;
  }

  async function renderPage() {
    pageContent.innerHTML = `<div class="loading">Preparing your workspace</div>`;
    try {
      if (state.user.role === "admin") {
        if (state.view === "people") {
          state.employees = await request("/admin/employees");
          renderPeoplePage();
        } else {
          const [employees, unprofiled] = await Promise.all([
            request("/admin/employees"),
            request("/admin/accounts/unprofiled"),
          ]);
          state.employees = employees;
          state.unprofiled = unprofiled;
          renderAdminOverview();
        }
      } else if (state.user.role === "ceo") {
        const data = await request("/ceo/dashboard");
        renderCeoDashboard(data);
      } else if (state.view === "growth") {
        const [skills, education] = await Promise.all([
          request("/employees/me/skills"),
          request("/employees/me/education"),
        ]);
        renderGrowth(skills, education);
      } else {
        const profile = await request("/employees/me");
        renderProfile(profile);
      }
    } catch (error) {
      if (error.status === 404 && state.user?.role === "employee" && state.view === "overview") {
        renderMissingProfile();
        return;
      }
      pageContent.innerHTML = `
        <section class="panel"><div class="empty-state">
          <strong>We couldn’t load this view</strong>
          ${escapeHtml(error.message)}
          <p><button class="button button-quiet" type="button" data-action="refresh">Try again</button></p>
        </div></section>
      `;
    }
  }

  function openModal(markup, onSubmit) {
    modal.innerHTML = markup;
    modal.showModal();
    const closeButton = modal.querySelector("[data-close-modal]");
    closeButton?.addEventListener("click", () => modal.close());
    const form = modal.querySelector("form");
    form?.addEventListener("submit", async (event) => {
      event.preventDefault();
      const submit = form.querySelector('[type="submit"]');
      submit.disabled = true;
      try {
        await onSubmit(new FormData(form));
        modal.close();
      } catch (error) {
        notify(error.message, "error");
        submit.disabled = false;
      }
    });
  }

  function modalFrame(title, description, body, submitLabel) {
    return `
      <form class="modal-form">
        <header class="modal-head">
          <div>
            <div class="eyebrow">THAKUR PEOPLE</div>
            <h2>${escapeHtml(title)}</h2>
            <p>${escapeHtml(description)}</p>
          </div>
          <button class="modal-close" type="button" data-close-modal aria-label="Close">×</button>
        </header>
        <div class="modal-body">${body}</div>
        <footer class="modal-foot">
          <button class="button button-quiet" type="button" data-close-modal>Cancel</button>
          <button class="button button-primary" type="submit">${escapeHtml(submitLabel)}</button>
        </footer>
      </form>
    `;
  }

  function employeeFields(profile = null, account = null, creating = false) {
    const name = account?.full_name || "";
    const email = account?.email || "";
    return `
      ${creating ? `
        <div class="field-grid">
          <label class="field"><span>Username</span>
            <input name="username" minlength="3" maxlength="50"
                   pattern="[A-Za-z0-9_.\\x2D]+" required>
          </label>
          <label class="field"><span>Temporary password</span>
            <input name="temporary_password" type="password" minlength="12"
                   maxlength="128" autocomplete="new-password" required>
          </label>
        </div>
      ` : ""}
      <div class="field-grid">
        <label class="field"><span>Full name</span>
          <input name="full_name" maxlength="100" value="${escapeHtml(name)}" required>
        </label>
        <label class="field"><span>Company email</span>
          <input name="company_email" type="email" maxlength="254"
                 value="${escapeHtml(email)}" required>
        </label>
      </div>
      <div class="field-grid">
        <label class="field"><span>Job title</span>
          <input name="job_title" maxlength="100"
                 value="${escapeHtml(profile?.job_title || "")}" required>
        </label>
        <label class="field"><span>Department</span>
          <input name="department" maxlength="100"
                 value="${escapeHtml(profile?.department || "")}" required>
        </label>
      </div>
      <div class="field-grid">
        <label class="field"><span>Start date</span>
          <input name="start_date" type="date"
                 value="${escapeHtml(profile?.start_date || "")}" required>
        </label>
        <label class="field"><span>Work location</span>
          <input name="work_location" maxlength="100"
                 value="${escapeHtml(profile?.work_location || "")}" required>
        </label>
      </div>
      <div class="field-grid">
        <label class="field"><span>Work phone <small>Optional</small></span>
          <input name="work_phone" maxlength="30"
                 value="${escapeHtml(profile?.work_phone || "")}">
        </label>
        <label class="field"><span>Manager ID <small>Optional</small></span>
          <input name="manager_user_id" type="number" min="1" step="1"
                 value="${escapeHtml(profile?.manager_user_id ?? "")}">
        </label>
      </div>
      <p class="form-hint">The manager ID must belong to an active employee with a profile. Leave blank for no manager.</p>
    `;
  }

  function profilePayload(formData) {
    const manager = String(formData.get("manager_user_id") || "").trim();
    return {
      job_title: String(formData.get("job_title")).trim(),
      department: String(formData.get("department")).trim(),
      work_phone: String(formData.get("work_phone") || "").trim() || null,
      start_date: formData.get("start_date"),
      manager_user_id: manager ? Number(manager) : null,
      work_location: String(formData.get("work_location")).trim(),
    };
  }

  function openEmployeeModal(profile = null) {
    const creating = profile === null;
    const account = profile?.user || null;
    const title = creating ? "Welcome a new teammate" : "Update employee";
    const body = employeeFields(profile, account, creating);
    openModal(modalFrame(
      title,
      creating ? "Create an employee account and work profile." : `Editing employee ID ${account.id}.`,
      body,
      creating ? "Create employee" : "Save changes",
    ), async (formData) => {
      if (creating) {
        await request("/admin/employees", {
          method: "POST",
          body: {
            username: String(formData.get("username")).trim(),
            company_email: String(formData.get("company_email")).trim(),
            full_name: String(formData.get("full_name")).trim(),
            temporary_password: formData.get("temporary_password"),
            profile: profilePayload(formData),
          },
        });
        notify("Employee account created.");
      } else {
        await request(`/admin/employees/${account.id}`, {
          method: "PATCH",
          body: {
            company_email: String(formData.get("company_email")).trim(),
            full_name: String(formData.get("full_name")).trim(),
            ...profilePayload(formData),
          },
        });
        notify("Employee profile updated.");
      }
      await renderPage();
    });
  }

  function openProfileCompletion(account) {
    openModal(modalFrame(
      "Complete employee profile",
      `Add work details for ${displayName(account)} (account ${account.id}).`,
      employeeFields(null, null, false),
      "Save profile",
    ), async (formData) => {
      await request(`/admin/employees/${account.id}/profile`, {
        method: "POST",
        body: profilePayload(formData),
      });
      notify("Employee profile completed.");
      await renderPage();
    });
  }

  function openSkillModal() {
    const body = `
      <label class="field"><span>Skill</span>
        <input name="name" maxlength="100" placeholder="e.g. Project management" required>
      </label>
    `;
    openModal(modalFrame("Add a skill", "Share a strength you use at work.", body, "Add skill"), async (formData) => {
      await request("/employees/me/skills", {
        method: "POST",
        body: { name: String(formData.get("name")).trim() },
      });
      notify("Skill added to your profile.");
      await renderPage();
    });
  }

  function openEducationModal() {
    const body = `
      <label class="field"><span>Institution</span>
        <input name="institution" maxlength="150" required>
      </label>
      <div class="field-grid">
        <label class="field"><span>Qualification</span>
          <input name="qualification" maxlength="100" required>
        </label>
        <label class="field"><span>Field of study <small>Optional</small></span>
          <input name="field_of_study" maxlength="100">
        </label>
      </div>
      <div class="field-grid">
        <label class="field"><span>Start year</span>
          <input name="start_year" type="number" min="1950" max="2100" required>
        </label>
        <label class="field"><span>End year <small>Leave blank if ongoing</small></span>
          <input name="end_year" type="number" min="1950" max="2100">
        </label>
      </div>
    `;
    openModal(modalFrame("Add education", "Capture a qualification or a learning milestone.", body, "Add education"), async (formData) => {
      const endYear = String(formData.get("end_year") || "").trim();
      await request("/employees/me/education", {
        method: "POST",
        body: {
          institution: String(formData.get("institution")).trim(),
          qualification: String(formData.get("qualification")).trim(),
          field_of_study: String(formData.get("field_of_study") || "").trim() || null,
          start_year: Number(formData.get("start_year")),
          end_year: endYear ? Number(endYear) : null,
        },
      });
      notify("Education added to your profile.");
      await renderPage();
    });
  }

  sideNav.addEventListener("click", (event) => {
    const button = event.target.closest("[data-view]");
    if (!button) return;
    state.view = button.dataset.view;
    renderNavigation();
    renderPage();
  });

  pageContent.addEventListener("input", (event) => {
    if (event.target.id === "employeeSearch") updatePeopleTable(event.target.value);
  });

  pageContent.addEventListener("click", async (event) => {
    const button = event.target.closest("[data-action], [data-view]");
    if (!button) return;
    if (button.dataset.view) {
      state.view = button.dataset.view;
      renderNavigation();
      await renderPage();
      return;
    }
    const id = Number(button.dataset.id);
    try {
      switch (button.dataset.action) {
        case "create-employee":
          openEmployeeModal();
          break;
        case "edit-employee":
          openEmployeeModal(state.employees.find((profile) => profile.user.id === id));
          break;
        case "complete-profile":
          openProfileCompletion(state.unprofiled.find((account) => account.id === id));
          break;
        case "disable-employee":
          if (window.confirm("Disable this employee account? They will no longer be able to sign in.")) {
            await request(`/admin/employees/${id}/disable`, { method: "POST" });
            notify("Employee account disabled.");
            await renderPage();
          }
          break;
        case "add-skill":
          openSkillModal();
          break;
        case "add-education":
          openEducationModal();
          break;
        case "refresh":
          await renderPage();
          break;
        default:
          break;
      }
    } catch (error) {
      notify(error.message, "error");
    }
  });

  loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    loginError.hidden = true;
    const button = loginForm.querySelector('[type="submit"]');
    button.disabled = true;
    button.querySelector("span").textContent = "Signing in...";
    const formData = new FormData(loginForm);
    const credentials = new URLSearchParams();
    credentials.set("username", String(formData.get("username")).trim());
    credentials.set("password", String(formData.get("password")));
    try {
      const result = await request("/login", {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: credentials.toString(),
      });
      state.token = result.access_token;
      sessionStorage.setItem(TOKEN_KEY, state.token);
      const user = await request("/users/me/");
      loginForm.reset();
      await enterPortal(user);
    } catch (error) {
      loginError.textContent = error.message;
      loginError.hidden = false;
    } finally {
      button.disabled = false;
      button.querySelector("span").textContent = "Sign in";
    }
  });

  document.getElementById("logoutButton").addEventListener("click", signOut);
  modal.addEventListener("click", (event) => {
    if (event.target === modal) modal.close();
  });

  async function start() {
    if (!state.token) {
      showLogin();
      return;
    }
    try {
      const user = await request("/users/me/");
      await enterPortal(user);
    } catch (error) {
      if (!state.token) {
        showLogin(error.message);
      } else {
        signOut();
      }
    }
  }

  start();
})();
