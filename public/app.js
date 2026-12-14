// student-track frontend: a small single-page app without a build step.
// Pages are chosen by the URL hash (#/classes, #/class/3/attendance, ...).

const app = document.getElementById("app");
let me = null; // the logged-in user, or null
let sessionChecked = false;

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

// Create an element. Text children are inserted as text, never as HTML.
function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2).toLowerCase(), v);
    else if (k === "class") el.className = v;
    else if (k === "value") el.value = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children.flat()) {
    if (c === null || c === undefined || c === false) continue;
    el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return el;
}

class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

async function api(method, path, body) {
  let res;
  try {
    res = await fetch(path, {
      method,
      headers: body ? { "Content-Type": "application/json" } : {},
      body: body ? JSON.stringify(body) : undefined,
      credentials: "same-origin",
    });
  } catch {
    throw new ApiError(0, t("errNetwork"));
  }
  let data = null;
  try {
    data = await res.json();
  } catch {
    /* empty body */
  }
  if (!res.ok) {
    let msg = t("errGeneric");
    if (data && typeof data.detail === "string") msg = translateServerError(data.detail);
    else if (data && Array.isArray(data.detail))
      msg = data.detail.map((d) => `${(d.loc || []).slice(-1)[0]}: ${d.msg}`).join("\n");
    if (res.status === 401 && !["/api/login", "/api/me"].includes(path)) {
      me = null;
      go("#/login");
    }
    throw new ApiError(res.status, msg);
  }
  return data;
}

function go(hash) {
  if (location.hash === hash) render();
  else location.hash = hash;
}

function todayLocal() {
  const d = new Date();
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function formData(form) {
  return Object.fromEntries(new FormData(form).entries());
}

// A message line under a form. Returns {el, ok(text), error(text), clear()}.
function messageLine() {
  const el = h("p", { class: "msg", role: "status" });
  return {
    el,
    ok(text) {
      el.className = "msg ok";
      el.textContent = text;
    },
    error(text) {
      el.className = "msg error";
      el.textContent = text;
    },
    clear() {
      el.className = "msg";
      el.textContent = "";
    },
  };
}

function field(label, input) {
  return h("label", { class: "field" }, h("span", {}, label), input);
}

// kind is "attendance" or "submission": "late" means 遲到 for attendance, 遲交 for homework.
function statusBadge(status, kind = "attendance") {
  return h("span", { class: `badge badge-${status}` }, t(kind === "submission" ? `sub_${status}` : status));
}

// Runs an async action, showing errors in `msg` (or an alert).
async function attempt(fn, msg) {
  try {
    msg?.clear();
    return await fn();
  } catch (e) {
    if (msg) msg.error(e.message);
    else alert(e.message);
    return undefined;
  }
}

// ---------------------------------------------------------------------------
// Layout
// ---------------------------------------------------------------------------

function header() {
  const langBtn = h(
    "button",
    {
      class: "btn-link lang",
      type: "button",
      onclick: () => {
        setLang(getLang() === "zh" ? "en" : "zh");
        render();
      },
    },
    t("switchLang")
  );
  const right = [langBtn];
  if (me) {
    right.unshift(
      h("a", { href: "#/account", class: "user" }, me.name),
      h(
        "button",
        {
          class: "btn-link",
          type: "button",
          onclick: async () => {
            await attempt(() => api("POST", "/api/logout"));
            me = null;
            go("#/login");
          },
        },
        t("logout")
      )
    );
  }
  const home = me ? (me.role === "teacher" ? "#/classes" : "#/my") : "#/login";
  const nav =
    me && me.role === "teacher"
      ? h(
          "nav",
          {},
          h("a", { href: "#/classes" }, t("classes")),
          h("a", { href: "#/students" }, t("allStudents"))
        )
      : null;
  return h(
    "header",
    { class: "topbar" },
    h("a", { href: home, class: "brand" }, t("appName")),
    nav,
    h("div", { class: "spacer" }),
    ...right
  );
}

function page(...content) {
  document.title = t("appName");
  app.replaceChildren(header(), h("main", {}, ...content));
}

// ---------------------------------------------------------------------------
// Login and first-time setup
// ---------------------------------------------------------------------------

async function loginPage() {
  const status = await attempt(() => api("GET", "/api/status"));
  if (status && status.needs_setup) return setupPage();

  const msg = messageLine();
  const form = h(
    "form",
    {
      class: "card narrow",
      onsubmit: async (e) => {
        e.preventDefault();
        const user = await attempt(() => api("POST", "/api/login", formData(form)), msg);
        if (user) {
          me = user;
          go(user.role === "teacher" ? "#/classes" : "#/my");
        }
      },
    },
    h("h1", {}, t("login")),
    field(t("username"), h("input", { name: "username", autocomplete: "username", required: true })),
    field(
      t("password"),
      h("input", { name: "password", type: "password", autocomplete: "current-password", required: true })
    ),
    h("button", { class: "btn primary", type: "submit" }, t("login")),
    msg.el
  );
  page(form);
}

function setupPage() {
  const msg = messageLine();
  const form = h(
    "form",
    {
      class: "card narrow",
      onsubmit: async (e) => {
        e.preventDefault();
        const user = await attempt(() => api("POST", "/api/setup", formData(form)), msg);
        if (user) {
          me = user;
          go("#/classes");
        }
      },
    },
    h("h1", {}, t("setupTitle")),
    h("p", { class: "help" }, t("setupHelp")),
    field(t("setupCode"), h("input", { name: "setup_code", type: "password", required: true })),
    field(t("username"), h("input", { name: "username", autocomplete: "username", required: true })),
    field(t("name"), h("input", { name: "name", required: true })),
    field(
      t("password"),
      h("input", { name: "password", type: "password", minlength: 8, autocomplete: "new-password", required: true })
    ),
    h("button", { class: "btn primary", type: "submit" }, t("setupButton")),
    msg.el
  );
  page(form);
}

// ---------------------------------------------------------------------------
// Account
// ---------------------------------------------------------------------------

function accountPage() {
  const pwMsg = messageLine();
  const pwForm = h(
    "form",
    {
      class: "card",
      onsubmit: async (e) => {
        e.preventDefault();
        const ok = await attempt(() => api("POST", "/api/me/password", formData(pwForm)), pwMsg);
        if (ok) {
          pwForm.reset();
          pwMsg.ok(t("passwordChanged"));
        }
      },
    },
    h("h2", {}, t("changePassword")),
    field(t("currentPassword"), h("input", { name: "old_password", type: "password", required: true })),
    field(
      t("newPassword"),
      h("input", { name: "new_password", type: "password", minlength: 8, autocomplete: "new-password", required: true })
    ),
    h("button", { class: "btn primary", type: "submit" }, t("save")),
    pwMsg.el
  );

  const parts = [h("h1", {}, `${t("account")}: ${me.name} (${me.username})`), pwForm];

  if (me.role === "teacher") {
    const tMsg = messageLine();
    const tForm = h(
      "form",
      {
        class: "card",
        onsubmit: async (e) => {
          e.preventDefault();
          const ok = await attempt(() => api("POST", "/api/teachers", formData(tForm)), tMsg);
          if (ok) {
            tForm.reset();
            tMsg.ok(t("teacherAdded"));
          }
        },
      },
      h("h2", {}, t("addTeacher")),
      field(t("username"), h("input", { name: "username", required: true })),
      field(t("name"), h("input", { name: "name", required: true })),
      field(t("password"), h("input", { name: "password", type: "password", minlength: 8, required: true })),
      h("button", { class: "btn", type: "submit" }, t("add")),
      tMsg.el
    );
    parts.push(tForm);
  }
  page(...parts);
}

// ---------------------------------------------------------------------------
// Teacher: classes
// ---------------------------------------------------------------------------

async function classesPage() {
  const classes = await attempt(() => api("GET", "/api/classes"));
  if (!classes) return;
  const msg = messageLine();
  const form = h(
    "form",
    {
      class: "card inline-form",
      onsubmit: async (e) => {
        e.preventDefault();
        const c = await attempt(() => api("POST", "/api/classes", formData(form)), msg);
        if (c) go(`#/class/${c.id}/students`);
      },
    },
    h("h2", {}, t("newClass")),
    field(t("className"), h("input", { name: "name", required: true, maxlength: 80 })),
    field(`${t("description")} (${t("optional")})`, h("input", { name: "description", maxlength: 500 })),
    h("button", { class: "btn primary", type: "submit" }, t("create")),
    msg.el
  );
  const list = classes.length
    ? h(
        "div",
        { class: "grid" },
        classes.map((c) =>
          h(
            "a",
            { class: "card class-card", href: `#/class/${c.id}/attendance` },
            h("h3", {}, c.name),
            c.description ? h("p", { class: "help" }, c.description) : null,
            h("p", {}, t("studentsCount", { n: c.student_count }))
          )
        )
      )
    : h("p", { class: "help" }, t("none"));
  page(h("h1", {}, t("classes")), list, form);
}

async function classPage(classId, tab) {
  const cls = await attempt(() => api("GET", `/api/classes/${classId}`));
  if (!cls) return;
  const tabs = ["attendance", "assignments", "students", "summary"];
  const tabKey = {
    attendance: "tabAttendance",
    assignments: "tabAssignments",
    students: "tabStudents",
    summary: "tabSummary",
  };
  if (!tabs.includes(tab)) tab = "attendance";
  const tabBar = h(
    "div",
    { class: "tabs", role: "tablist" },
    tabs.map((name) =>
      h(
        "a",
        { href: `#/class/${classId}/${name}`, class: name === tab ? "tab active" : "tab", role: "tab" },
        t(tabKey[name])
      )
    )
  );
  const body = h("div", {}, h("p", { class: "help" }, t("loading")));
  const editBtn = h(
    "button",
    { class: "btn small", type: "button", onclick: () => editClassDialog(cls) },
    t("renameClass")
  );
  page(
    h("div", { class: "title-row" }, h("h1", {}, cls.name), editBtn),
    cls.description ? h("p", { class: "help" }, cls.description) : null,
    tabBar,
    body
  );
  const renderers = {
    students: classStudentsTab,
    attendance: attendanceTab,
    assignments: assignmentsTab,
    summary: summaryTab,
  };
  await renderers[tab](cls, body);
}

function editClassDialog(cls) {
  const msg = messageLine();
  const dialog = h("dialog", { class: "card" });
  const form = h(
    "form",
    {
      onsubmit: async (e) => {
        e.preventDefault();
        const ok = await attempt(() => api("PUT", `/api/classes/${cls.id}`, formData(form)), msg);
        if (ok) {
          dialog.close();
          render();
        }
      },
    },
    h("h2", {}, t("renameClass")),
    field(t("className"), h("input", { name: "name", value: cls.name, required: true, maxlength: 80 })),
    field(t("description"), h("input", { name: "description", value: cls.description, maxlength: 500 })),
    h(
      "div",
      { class: "row" },
      h("button", { class: "btn primary", type: "submit" }, t("save")),
      h("button", { class: "btn", type: "button", onclick: () => dialog.close() }, t("cancel")),
      h("div", { class: "spacer" }),
      h(
        "button",
        {
          class: "btn danger",
          type: "button",
          onclick: async () => {
            if (!confirm(`${t("confirmDelete", { name: cls.name })}\n${t("deleteClassHelp")}`)) return;
            const ok = await attempt(() => api("DELETE", `/api/classes/${cls.id}`), msg);
            if (ok) {
              dialog.close();
              go("#/classes");
            }
          },
        },
        t("deleteClass")
      )
    ),
    msg.el
  );
  dialog.append(form);
  dialog.addEventListener("close", () => dialog.remove());
  document.body.append(dialog);
  dialog.showModal();
}

// ---------------------------------------------------------------------------
// Teacher: class tabs
// ---------------------------------------------------------------------------

async function classStudentsTab(cls, container) {
  const students = await attempt(() => api("GET", `/api/classes/${cls.id}/students`));
  if (!students) return;
  const msg = messageLine();
  const form = h(
    "form",
    {
      class: "card inline-form",
      onsubmit: async (e) => {
        e.preventDefault();
        const data = formData(form);
        if (!data.name) delete data.name;
        if (!data.password) delete data.password;
        const res = await attempt(() => api("POST", `/api/classes/${cls.id}/students`, data), msg);
        if (res) {
          form.reset();
          await classStudentsTab(cls, container);
          const m = container.querySelector(".msg");
          if (m) {
            m.className = "msg ok";
            m.textContent = t(res.created ? "studentCreated" : "studentAdded", { name: res.name });
          }
        }
      },
    },
    h("h2", {}, t("addStudent")),
    h("p", { class: "help" }, t("addStudentHelp")),
    field(t("username"), h("input", { name: "username", required: true })),
    field(t("name"), h("input", { name: "name" })),
    field(t("startingPassword"), h("input", { name: "password", type: "text", minlength: 6 })),
    h("button", { class: "btn primary", type: "submit" }, t("add")),
    msg.el
  );
  const table = students.length
    ? h(
        "table",
        {},
        h("thead", {}, h("tr", {}, h("th", {}, t("name")), h("th", {}, t("username")), h("th", {}))),
        h(
          "tbody",
          {},
          students.map((s) =>
            h(
              "tr",
              {},
              h("td", {}, s.name),
              h("td", {}, s.username),
              h(
                "td",
                { class: "actions" },
                resetPasswordButton(s),
                h(
                  "button",
                  {
                    class: "btn small",
                    type: "button",
                    onclick: async () => {
                      if (!confirm(t("confirmRemove", { name: s.name }))) return;
                      const ok = await attempt(() => api("DELETE", `/api/classes/${cls.id}/students/${s.id}`));
                      if (ok) classStudentsTab(cls, container);
                    },
                  },
                  t("removeFromClass")
                )
              )
            )
          )
        )
      )
    : h("p", { class: "help" }, t("noStudents"));
  container.replaceChildren(table, form);
}

function resetPasswordButton(s) {
  return h(
    "button",
    {
      class: "btn small",
      type: "button",
      onclick: async () => {
        const pw = prompt(t("newPasswordFor", { name: s.name }));
        if (!pw) return;
        const ok = await attempt(() => api("PUT", `/api/students/${s.id}`, { new_password: pw }));
        if (ok) alert(t("passwordReset"));
      },
    },
    t("resetPassword")
  );
}

const ATTENDANCE = ["present", "late", "absent", "leave"];

async function attendanceTab(cls, container, date = todayLocal()) {
  const data = await attempt(() => api("GET", `/api/classes/${cls.id}/attendance?date=${encodeURIComponent(date)}`));
  if (!data) return;
  const msg = messageLine();
  const dateInput = h("input", {
    type: "date",
    value: date,
    onchange: () => attendanceTab(cls, container, dateInput.value || todayLocal()),
  });
  if (!data.records.length) {
    container.replaceChildren(h("p", { class: "help" }, t("noStudents")));
    return;
  }
  const rows = data.records.map((r) => {
    const name = `att-${r.student_id}`;
    const radios = ATTENDANCE.map((s) =>
      h(
        "label",
        { class: `choice choice-${s}` },
        h("input", { type: "radio", name, value: s, checked: r.status === s }),
        h("span", {}, t(s))
      )
    );
    const note = h("input", { class: "note", value: r.note, placeholder: t("note"), maxlength: 200 });
    return {
      r,
      note,
      el: h(
        "tr",
        {},
        h("td", {}, r.name, r.recorded ? null : h("span", { class: "hint" }, ` (${t("notRecorded")})`)),
        h("td", {}, h("div", { class: "choices" }, radios)),
        h("td", {}, note)
      ),
    };
  });
  const table = h("table", { class: "attendance" }, h("tbody", {}, rows.map((x) => x.el)));
  const save = async () => {
    const records = rows.map(({ r, note }) => ({
      student_id: r.student_id,
      status: table.querySelector(`input[name="att-${r.student_id}"]:checked`).value,
      note: note.value,
    }));
    const ok = await attempt(
      () => api("PUT", `/api/classes/${cls.id}/attendance`, { date: dateInput.value, records }),
      msg
    );
    if (ok) {
      await attendanceTab(cls, container, dateInput.value);
      const m = container.querySelector(".msg");
      m.className = "msg ok";
      m.textContent = t("saved");
    }
  };
  container.replaceChildren(
    h(
      "div",
      { class: "row" },
      field(t("date"), dateInput),
      h("div", { class: "spacer" }),
      h(
        "button",
        {
          class: "btn",
          type: "button",
          onclick: () => table.querySelectorAll('input[value="present"]').forEach((i) => (i.checked = true)),
        },
        t("allPresent")
      )
    ),
    table,
    h("div", { class: "row" }, h("button", { class: "btn primary", type: "button", onclick: save }, t("save"))),
    msg.el
  );
}

async function summaryTab(cls, container) {
  const data = await attempt(() => api("GET", `/api/classes/${cls.id}/attendance/summary`));
  if (!data) return;
  if (!data.students.length) {
    container.replaceChildren(h("p", { class: "help" }, t("noStudents")));
    return;
  }
  container.replaceChildren(
    h("p", {}, t("daysRecorded", { n: data.days_recorded })),
    h(
      "table",
      {},
      h("thead", {}, h("tr", {}, h("th", {}, t("name")), ATTENDANCE.map((s) => h("th", { class: "num" }, t(s))))),
      h(
        "tbody",
        {},
        data.students.map((s) =>
          h("tr", {}, h("td", {}, s.name), ATTENDANCE.map((k) => h("td", { class: `num cell-${k}` }, s[k])))
        )
      )
    )
  );
}

async function assignmentsTab(cls, container) {
  const list = await attempt(() => api("GET", `/api/classes/${cls.id}/assignments`));
  if (!list) return;
  const msg = messageLine();
  const form = assignmentForm({}, async (data) => {
    const a = await attempt(() => api("POST", `/api/classes/${cls.id}/assignments`, data), msg);
    if (a) go(`#/assignment/${a.id}`);
  }, msg);
  form.prepend(h("h2", {}, t("newAssignment")));
  const items = list.length
    ? h(
        "div",
        { class: "list" },
        list.map((a) =>
          h(
            "a",
            { class: "card list-item", href: `#/assignment/${a.id}` },
            h("strong", {}, a.title),
            h("span", { class: "help" }, a.due_date ? t("due", { date: a.due_date }) : t("noDueDate")),
            h("span", {}, t("submittedCount", { done: a.done_count, total: a.student_count }))
          )
        )
      )
    : h("p", { class: "help" }, t("none"));
  container.replaceChildren(items, form);
}

function assignmentForm(a, onSubmit, msg) {
  const form = h(
    "form",
    {
      class: "card inline-form",
      onsubmit: (e) => {
        e.preventDefault();
        onSubmit(formData(form));
      },
    },
    field(t("title"), h("input", { name: "title", value: a.title || "", required: true, maxlength: 120 })),
    field(t("dueDate"), h("input", { name: "due_date", type: "date", value: a.due_date || "" })),
    field(
      `${t("description")} (${t("optional")})`,
      h("textarea", { name: "description", maxlength: 2000, rows: 2 }, a.description || "")
    ),
    h("button", { class: "btn primary", type: "submit" }, a.id ? t("save") : t("create")),
    msg.el
  );
  return form;
}

// ---------------------------------------------------------------------------
// Teacher: one assignment
// ---------------------------------------------------------------------------

const SUBMISSION = ["submitted", "late", "missing"];

async function assignmentPage(assignmentId) {
  const data = await attempt(() => api("GET", `/api/assignments/${assignmentId}/submissions`));
  if (!data) return;
  const a = data.assignment;
  const msg = messageLine();
  const rows = data.records.map((r) => {
    const name = `sub-${r.student_id}`;
    const note = h("input", { class: "note", value: r.note, placeholder: t("note"), maxlength: 200 });
    const who = r.updated_by ? `${t("updatedBy")}: ${t(r.updated_by === "student" ? "byStudent" : "byTeacher")}` : "";
    return {
      r,
      note,
      el: h(
        "tr",
        {},
        h("td", {}, r.name, who ? h("div", { class: "hint" }, who) : null),
        h(
          "td",
          {},
          h(
            "div",
            { class: "choices" },
            SUBMISSION.map((s) =>
              h(
                "label",
                { class: `choice choice-${s}` },
                h("input", { type: "radio", name, value: s, checked: r.status === s }),
                h("span", {}, t(`sub_${s}`))
              )
            )
          )
        ),
        h("td", {}, note)
      ),
    };
  });
  const table = h("table", { class: "attendance" }, h("tbody", {}, rows.map((x) => x.el)));
  const save = async () => {
    const records = rows.map(({ r, note }) => ({
      student_id: r.student_id,
      status: table.querySelector(`input[name="sub-${r.student_id}"]:checked`).value,
      note: note.value,
    }));
    const ok = await attempt(() => api("PUT", `/api/assignments/${a.id}/submissions`, { records }), msg);
    if (ok) msg.ok(t("saved"));
  };

  const editMsg = messageLine();
  const editForm = assignmentForm(a, async (d) => {
    const ok = await attempt(() => api("PUT", `/api/assignments/${a.id}`, d), editMsg);
    if (ok) render();
  }, editMsg);
  editForm.prepend(h("h2", {}, t("editAssignment")));
  editForm.append(
    h(
      "button",
      {
        class: "btn danger",
        type: "button",
        onclick: async () => {
          if (!confirm(t("confirmDelete", { name: a.title }))) return;
          const ok = await attempt(() => api("DELETE", `/api/assignments/${a.id}`), editMsg);
          if (ok) go(`#/class/${a.class_id}/assignments`);
        },
      },
      t("deleteAssignment")
    )
  );

  page(
    h("a", { href: `#/class/${a.class_id}/assignments`, class: "back" }, `← ${t("back")}`),
    h("h1", {}, a.title),
    h("p", { class: "help" }, a.due_date ? t("due", { date: a.due_date }) : t("noDueDate")),
    a.description ? h("p", { class: "description" }, a.description) : null,
    rows.length ? table : h("p", { class: "help" }, t("noStudents")),
    rows.length
      ? h("div", { class: "row" }, h("button", { class: "btn primary", type: "button", onclick: save }, t("save")))
      : null,
    msg.el,
    editForm
  );
}

// ---------------------------------------------------------------------------
// Teacher: all students
// ---------------------------------------------------------------------------

async function studentsPage() {
  const students = await attempt(() => api("GET", "/api/students"));
  if (!students) return;
  const table = students.length
    ? h(
        "table",
        {},
        h(
          "thead",
          {},
          h("tr", {}, h("th", {}, t("name")), h("th", {}, t("username")), h("th", { class: "num" }, t("classCount")), h("th", {}))
        ),
        h(
          "tbody",
          {},
          students.map((s) =>
            h(
              "tr",
              {},
              h("td", {}, s.name),
              h("td", {}, s.username),
              h("td", { class: "num" }, s.class_count),
              h(
                "td",
                { class: "actions" },
                resetPasswordButton(s),
                h(
                  "button",
                  {
                    class: "btn small danger",
                    type: "button",
                    onclick: async () => {
                      if (!confirm(t("confirmDeleteStudent", { name: s.name }))) return;
                      const ok = await attempt(() => api("DELETE", `/api/students/${s.id}`));
                      if (ok) render();
                    },
                  },
                  t("deleteStudent")
                )
              )
            )
          )
        )
      )
    : h("p", { class: "help" }, t("none"));
  page(h("h1", {}, t("allStudents")), table);
}

// ---------------------------------------------------------------------------
// Student: my records
// ---------------------------------------------------------------------------

async function myPage() {
  const data = await attempt(() => api("GET", "/api/my/classes"));
  if (!data) return;
  if (!data.classes.length) {
    page(h("h1", {}, t("myRecords")), h("p", { class: "help" }, t("noClasses")));
    return;
  }
  const sections = data.classes.map((c) => {
    const counts = h(
      "div",
      { class: "counts" },
      ATTENDANCE.map((k) => h("span", { class: `count badge-${k}` }, `${t(k)} ${c.attendance_counts[k]}`))
    );
    const attendance = c.attendance.length
      ? h(
          "table",
          { class: "compact" },
          h(
            "tbody",
            {},
            c.attendance.map((a) => h("tr", {}, h("td", {}, a.date), h("td", {}, statusBadge(a.status)), h("td", {}, a.note)))
          )
        )
      : h("p", { class: "help" }, t("none"));
    const homework = c.assignments.length
      ? h(
          "div",
          { class: "list" },
          c.assignments.map((a) => {
            const done = a.status === "submitted" || a.status === "late";
            const msg = messageLine();
            const btn = h(
              "button",
              {
                class: done ? "btn small" : "btn small primary",
                type: "button",
                onclick: async () => {
                  const res = await attempt(
                    () => api("PUT", `/api/my/assignments/${a.id}/submission`, { submitted: !done }),
                    msg
                  );
                  if (res) {
                    await myPage();
                    if (res.status === "late") alert(t("lateNote"));
                  }
                },
              },
              done ? t("undo") : t("iSubmitted")
            );
            return h(
              "div",
              { class: "card list-item" },
              h("strong", {}, a.title),
              h("span", { class: "help" }, a.due_date ? t("due", { date: a.due_date }) : t("noDueDate")),
              a.description ? h("span", { class: "description" }, a.description) : null,
              h("div", { class: "row" }, statusBadge(a.status, "submission"), a.note ? h("span", { class: "hint" }, a.note) : null, h("div", { class: "spacer" }), btn),
              msg.el
            );
          })
        )
      : h("p", { class: "help" }, t("none"));
    return h(
      "section",
      { class: "card" },
      h("h2", {}, c.name),
      h("h3", {}, t("homework")),
      homework,
      h("h3", {}, t("attendance")),
      counts,
      attendance
    );
  });
  page(h("h1", {}, t("myRecords")), ...sections);
}

// ---------------------------------------------------------------------------
// Router
// ---------------------------------------------------------------------------

async function render() {
  const hash = location.hash || "#/";
  if (!me && !sessionChecked) {
    sessionChecked = true;
    me = await api("GET", "/api/me").catch(() => null);
  }
  if (!me) {
    if (hash !== "#/login") {
      location.hash = "#/login";
      return;
    }
    return loginPage();
  }
  let m;
  if (hash === "#/login" || hash === "#/") return go(me.role === "teacher" ? "#/classes" : "#/my");
  if (hash === "#/account") return accountPage();
  if (me.role === "student") return myPage();
  if (hash === "#/classes") return classesPage();
  if (hash === "#/students") return studentsPage();
  if ((m = hash.match(/^#\/class\/(\d+)(?:\/(\w+))?$/))) return classPage(m[1], m[2]);
  if ((m = hash.match(/^#\/assignment\/(\d+)$/))) return assignmentPage(m[1]);
  return go("#/classes");
}

window.addEventListener("hashchange", render);
render();
