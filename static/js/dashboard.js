/* Dashboard: overview, document library & uploads, evaluation. */
(() => {
  "use strict";
  const { icon, esc, safeUrl, initials, $, $$, api, stream, toast, confirmDialog, initTheme, loadHealth } = window.CC;

  const VIEW_TITLES = { overview: "Tổng quan", documents: "Tài liệu", evaluate: "Đánh giá & Phỏng vấn" };
  const TYPE_LABEL = { cv: "CV", jd: "JD" };

  const state = {
    cvs: [],
    jds: [],
    loaded: false,
    libTab: "cv",
    libQuery: "",
    pickQuery: { cv: "", jd: "" },
    selected: { cv: null, jd: null },
    drawer: { type: null, id: null, doc: null, draft: null },
  };

  // ── Utilities ─────────────────────────────────────────────────────────
  function hydrateIcons(root = document) {
    $$("[data-icon]", root).forEach((el) => {
      el.innerHTML = icon(el.dataset.icon, el.dataset.cls || "");
      el.removeAttribute("data-icon");
    });
  }

  const docName = (type, item) => item.name || item.title || "Không có tên";
  const shortId = (id) => String(id).slice(-6);

  // ── Navigation ────────────────────────────────────────────────────────
  function showView(name) {
    if (!VIEW_TITLES[name]) name = "overview";
    $$(".view").forEach((v) => v.classList.toggle("active", v.id === `view-${name}`));
    $$(".nav-item").forEach((n) => n.classList.toggle("active", n.dataset.view === name));
    $("#topbar-title").textContent = VIEW_TITLES[name];
    $("#sidebar").classList.remove("open");
    if (location.hash.slice(1) !== name) history.replaceState(null, "", `#${name}`);
    window.scrollTo({ top: 0 });
  }

  // ── Data ──────────────────────────────────────────────────────────────
  async function loadDocuments() {
    try {
      const [cvs, jds] = await Promise.all([api("/documents/cvs"), api("/documents/jds")]);
      state.cvs = cvs.data;
      state.jds = jds.data;
      state.loaded = true;
      // Drop selections that no longer exist.
      for (const type of ["cv", "jd"]) {
        const list = type === "cv" ? state.cvs : state.jds;
        if (state.selected[type] && !list.some((d) => d.id === state.selected[type].id)) state.selected[type] = null;
      }
    } catch (err) {
      toast("Không tải được danh sách tài liệu", err.message, "error");
    }
    renderAll();
  }

  function renderAll() {
    renderStats();
    renderRecent();
    renderLibrary();
    renderPicker("cv");
    renderPicker("jd");
    renderSelection();
  }

  function renderStats() {
    const { cvs, jds } = state;
    $("#stat-cv").textContent = cvs.length;
    $("#stat-jd").textContent = jds.length;
    $("#stat-pairs").textContent = cvs.length * jds.length;
    $("#nav-doc-count").textContent = cvs.length + jds.length;
    $("#tab-cv-count").textContent = `(${cvs.length})`;
    $("#tab-jd-count").textContent = `(${jds.length})`;
  }

  const avatarHtml = (type, name) =>
    `<div class="avatar ${type === "jd" ? "avatar-jd" : ""}">${type === "jd" ? icon("briefcase", "icon-sm") : esc(initials(name))}</div>`;

  function emptyState(iconName, title, text, action = "") {
    return `<div class="empty"><div class="empty-icon">${icon(iconName)}</div><h4>${esc(title)}</h4><p>${esc(text)}</p>${action}</div>`;
  }

  function skeletonRows(n = 3) {
    return Array.from({ length: n }, () =>
      `<div class="list-item"><div class="skeleton" style="width:34px;height:34px"></div><div class="list-item-main"><div class="skeleton" style="height:12px;width:45%"></div><div class="skeleton" style="height:10px;width:25%;margin-top:6px"></div></div></div>`,
    ).join("");
  }

  function renderRecent() {
    const el = $("#recent-list");
    if (!state.loaded) return (el.innerHTML = skeletonRows());
    const items = [
      ...state.cvs.slice(0, 3).map((d) => ({ ...d, type: "cv" })),
      ...state.jds.slice(0, 3).map((d) => ({ ...d, type: "jd" })),
    ];
    if (!items.length) {
      el.innerHTML = emptyState("file", "Chưa có tài liệu", "Tải CV hoặc JD đầu tiên để bắt đầu.",
        `<button class="btn btn-primary btn-sm" data-goto="documents">${icon("upload", "icon-sm")}Tải lên</button>`);
      return;
    }
    el.innerHTML = items.map((d) => {
      const name = docName(d.type, d);
      return `<div class="list-item selectable" data-open="${d.type}:${esc(d.id)}">
        ${avatarHtml(d.type, name)}
        <div class="list-item-main"><div class="list-item-title truncate">${esc(name)}</div><div class="list-item-sub">${d.type === "cv" ? "Hồ sơ ứng viên" : "Mô tả công việc"}</div></div>
        <span class="badge ${d.type === "cv" ? "badge-primary" : "badge-success"}">${TYPE_LABEL[d.type]}</span>
      </div>`;
    }).join("");
  }

  function renderLibrary() {
    const el = $("#library");
    if (!state.loaded) return (el.innerHTML = skeletonRows(4));
    const type = state.libTab;
    const q = state.libQuery.trim().toLowerCase();
    const items = (type === "cv" ? state.cvs : state.jds).filter((d) => !q || docName(type, d).toLowerCase().includes(q));

    if (!items.length) {
      el.innerHTML = q
        ? emptyState("search", "Không tìm thấy kết quả", `Không có ${TYPE_LABEL[type]} nào khớp với “${state.libQuery}”.`)
        : emptyState(type === "cv" ? "user" : "briefcase", `Chưa có ${TYPE_LABEL[type]} nào`, "Kéo thả file vào khu vực tải lên phía trên để bắt đầu.");
      return;
    }
    el.innerHTML = items.map((d) => {
      const name = docName(type, d);
      return `<div class="list-item">
        ${avatarHtml(type, name)}
        <div class="list-item-main">
          <div class="list-item-title truncate" title="${esc(name)}">${esc(name)}</div>
          <div class="list-item-sub mono">#${esc(shortId(d.id))}</div>
        </div>
        <div class="list-item-actions">
          <button class="btn btn-ghost btn-sm" data-open="${type}:${esc(d.id)}" title="Xem chi tiết">${icon("eye", "icon-sm")}Xem</button>
          <button class="btn btn-ghost btn-icon btn-sm" data-edit="${type}:${esc(d.id)}" title="Chỉnh sửa">${icon("edit", "icon-sm")}</button>
          <button class="btn btn-ghost btn-icon btn-sm" data-delete="${type}:${esc(d.id)}" title="Xóa" style="color:var(--danger)">${icon("trash", "icon-sm")}</button>
        </div>
      </div>`;
    }).join("");
  }

  function renderPicker(type) {
    const el = $(`#pick-${type}`);
    if (!state.loaded) return (el.innerHTML = skeletonRows());
    const q = state.pickQuery[type].trim().toLowerCase();
    const all = type === "cv" ? state.cvs : state.jds;
    const items = all.filter((d) => !q || docName(type, d).toLowerCase().includes(q));
    if (!all.length) {
      el.innerHTML = emptyState(type === "cv" ? "user" : "briefcase", `Chưa có ${TYPE_LABEL[type]}`, "Hãy tải tài liệu lên trước.",
        `<button class="btn btn-secondary btn-sm" data-goto="documents">${icon("upload", "icon-sm")}Tải lên</button>`);
      return;
    }
    if (!items.length) return (el.innerHTML = emptyState("search", "Không tìm thấy", "Thử từ khóa khác."));
    el.innerHTML = items.map((d) => {
      const name = docName(type, d);
      const selected = state.selected[type]?.id === d.id;
      return `<div class="list-item selectable ${selected ? "selected" : ""}" data-pick="${type}:${esc(d.id)}" role="option" aria-selected="${selected}" tabindex="0">
        ${avatarHtml(type, name)}
        <div class="list-item-main"><div class="list-item-title truncate">${esc(name)}</div><div class="list-item-sub mono">#${esc(shortId(d.id))}</div></div>
        <div class="check">${icon("check")}</div>
      </div>`;
    }).join("");
  }

  function renderSelection() {
    for (const type of ["cv", "jd"]) {
      const slot = $(`#slot-${type}`);
      const sel = state.selected[type];
      slot.classList.toggle("empty-slot", !sel);
      slot.querySelector(".truncate").textContent = sel ? sel.name : type === "cv" ? "Chưa chọn CV" : "Chưa chọn JD";
      slot.title = sel ? sel.name : "";
    }
    const ready = state.selected.cv && state.selected.jd;
    $("#btn-evaluate").disabled = !ready;
    $("#btn-interview").disabled = !ready;
  }

  // ── Uploads ───────────────────────────────────────────────────────────
  const TASK_STEPS = {
    PENDING: [8, "Đang chờ trong hàng đợi"],
    STARTED: [20, "Bắt đầu xử lý"],
    EXTRACTING: [40, "Đang đọc nội dung tài liệu"],
    PARSING: [70, "AI đang phân tích thông tin"],
    RETRY: [40, "Đang thử lại"],
  };
  const MAX_SIZE = 10 * 1024 * 1024;
  const ALLOWED = [".pdf", ".docx", ".txt"];

  function addTaskRow(file, type) {
    $("#task-card").classList.remove("hidden");
    const row = document.createElement("div");
    row.className = "task";
    row.innerHTML = `
      <div class="task-icon">${icon(type === "cv" ? "user" : "briefcase")}</div>
      <div class="task-main">
        <div class="row"><span class="task-name truncate">${esc(file.name)}</span><span class="badge">${TYPE_LABEL[type]}</span></div>
        <div class="task-status"><span class="spinner" style="width:12px;height:12px"></span><span class="task-text">Đang tải lên…</span></div>
        <div class="progress"><div class="progress-bar indeterminate"></div></div>
      </div>`;
    $("#task-list").prepend(row);
    return row;
  }

  function setTask(row, { pct, text, status }) {
    const bar = row.querySelector(".progress-bar");
    const st = row.querySelector(".task-status");
    if (status === "success" || status === "error") {
      bar.classList.remove("indeterminate");
      bar.style.width = "100%";
      bar.style.background = status === "success" ? "var(--success)" : "var(--danger)";
      st.innerHTML = `${icon(status === "success" ? "checkCircle" : "alert", "icon-sm")}<span>${esc(text)}</span>`;
      st.style.color = status === "success" ? "var(--success)" : "var(--danger)";
      row.querySelector(".task-icon").style.color = st.style.color;
    } else {
      bar.classList.remove("indeterminate");
      bar.style.width = `${pct}%`;
      row.querySelector(".task-text").textContent = text;
    }
  }

  async function uploadFile(file, type) {
    const ext = `.${file.name.split(".").pop().toLowerCase()}`;
    if (!ALLOWED.includes(ext)) return toast("Định dạng không hỗ trợ", `${file.name}: chỉ chấp nhận PDF, DOCX, TXT`, "error");
    if (file.size > MAX_SIZE) return toast("File quá lớn", `${file.name} vượt quá 10MB`, "error");

    const row = addTaskRow(file, type);
    const form = new FormData();
    form.append("file", file);
    form.append("doc_type", type);
    try {
      const { task_id } = await api("/documents/upload", { method: "POST", form });
      await pollTask(task_id, row, file, type);
    } catch (err) {
      setTask(row, { status: "error", text: err.message });
    }
  }

  async function pollTask(taskId, row, file, type) {
    const started = Date.now();
    for (;;) {
      await new Promise((r) => setTimeout(r, 1500));
      let data;
      try {
        data = await api(`/documents/tasks/${encodeURIComponent(taskId)}`);
      } catch (err) {
        setTask(row, { status: "error", text: `Mất kết nối khi kiểm tra trạng thái: ${err.message}` });
        return;
      }
      if (data.status === "SUCCESS") {
        const secs = data.result?.elapsed_seconds;
        setTask(row, { status: "success", text: `Hoàn tất${secs ? ` trong ${secs}s` : ""}` });
        toast("Xử lý thành công", `${file.name} đã được thêm vào thư viện`, "success");
        state.libTab = type;
        syncLibTabs();
        await loadDocuments();
        return;
      }
      if (data.status === "FAILURE" || data.status === "REVOKED") {
        setTask(row, { status: "error", text: data.error || "Xử lý thất bại" });
        toast("Xử lý thất bại", data.error || file.name, "error");
        return;
      }
      if (Date.now() - started > 11 * 60 * 1000) {
        setTask(row, { status: "error", text: "Quá thời gian chờ. Kiểm tra worker Celery." });
        return;
      }
      const [pct, text] = TASK_STEPS[data.status] || [10, data.status];
      setTask(row, { pct, text });
    }
  }

  function initDropzones() {
    $$(".dropzone").forEach((zone) => {
      const type = zone.dataset.type;
      const input = zone.querySelector("input");
      input.addEventListener("change", () => {
        Array.from(input.files).forEach((f) => uploadFile(f, type));
        input.value = "";
      });
      ["dragenter", "dragover"].forEach((ev) => zone.addEventListener(ev, (e) => { e.preventDefault(); zone.classList.add("dragover"); }));
      ["dragleave", "drop"].forEach((ev) => zone.addEventListener(ev, (e) => { e.preventDefault(); zone.classList.remove("dragover"); }));
      zone.addEventListener("drop", (e) => Array.from(e.dataTransfer.files).forEach((f) => uploadFile(f, type)));
    });
  }

  function syncLibTabs() {
    $$("[data-lib]").forEach((t) => t.classList.toggle("active", t.dataset.lib === state.libTab));
  }

  // ── Delete ────────────────────────────────────────────────────────────
  async function deleteDoc(type, id) {
    const list = type === "cv" ? state.cvs : state.jds;
    const item = list.find((d) => d.id === id);
    const ok = await confirmDialog({
      title: `Xóa ${TYPE_LABEL[type]} này?`,
      message: `“${item ? docName(type, item) : id}” sẽ bị xóa vĩnh viễn và không thể khôi phục.`,
      confirmText: "Xóa",
    });
    if (!ok) return;
    try {
      await api(`/documents/${type}s/${encodeURIComponent(id)}`, { method: "DELETE" });
      toast("Đã xóa", item ? docName(type, item) : "", "success");
      await loadDocuments();
    } catch (err) {
      toast("Không xóa được", err.message, "error");
    }
  }

  // ── Document drawer: viewer ───────────────────────────────────────────
  const CATEGORY = { language: "Ngôn ngữ lập trình", framework: "Framework", tool: "Công cụ", platform: "Nền tảng", database: "Cơ sở dữ liệu", other: "Khác" };
  const CATEGORY_CHIP = { language: "chip-primary", framework: "chip-violet", tool: "chip-info", platform: "chip-success", database: "chip-warning", other: "" };
  const LEVEL = { beginner: "Cơ bản", intermediate: "Trung bình", advanced: "Nâng cao", expert: "Chuyên gia" };
  const DEGREE = { high_school: "THPT", associate: "Cao đẳng", bachelor: "Cử nhân / Kỹ sư", master: "Thạc sĩ", phd: "Tiến sĩ", none: "Không yêu cầu" };

  const section = (title, body) => (body ? `<div class="doc-section"><div class="doc-section-title">${esc(title)}</div>${body}</div>` : "");
  const chips = (items, cls = "") => (items?.length ? `<div class="chips">${items.map((t) => `<span class="chip ${cls}">${esc(t)}</span>`).join("")}</div>` : "");
  const metaItem = (ic, html) => (html ? `<span>${icon(ic)}${html}</span>` : "");
  const period = (a, b) => [a, b].filter(Boolean).map(esc).join(" – ");

  function renderCV(d) {
    const ci = d.candidate_info || {};
    const name = ci.full_name || "Ứng viên";
    const loc = ci.location ? [ci.location.city, ci.location.country].filter(Boolean).join(", ") : "";
    const skills = d.skills || {};

    const groups = {};
    (skills.technical_skills || []).forEach((s) => (groups[s.category || "other"] ||= []).push(s));
    const skillHtml = Object.entries(groups).map(([cat, list]) =>
      `<div class="skill-group"><div class="skill-group-label">${esc(CATEGORY[cat] || cat)}</div><div class="chips">${list.map((s) =>
        `<span class="chip ${CATEGORY_CHIP[cat] || ""}">${esc(s.name)}${s.proficiency ? ` <span class="subtle">· ${esc(LEVEL[s.proficiency] || s.proficiency)}</span>` : ""}</span>`).join("")}</div></div>`).join("")
      + (skills.soft_skills?.length ? `<div class="skill-group"><div class="skill-group-label">Kỹ năng mềm</div>${chips(skills.soft_skills)}</div>` : "");

    const work = (d.work_experience || []).map((w) => {
      const bullets = (w.achievements?.length ? w.achievements : w.responsibilities || []).slice(0, 4);
      return `<div class="tl-item">
        <div class="tl-head"><span class="tl-title">${esc(w.job_title)}</span><span class="tl-period">${period(w.start_date, w.end_date)}</span></div>
        <div class="tl-sub">${esc(w.company)}${w.location ? ` · ${esc(w.location)}` : ""}</div>
        ${bullets.length ? `<ul class="tl-list">${bullets.map((b) => `<li>${esc(b)}</li>`).join("")}</ul>` : ""}
        ${chips((w.technologies_used || []).slice(0, 10))}
      </div>`;
    }).join("");

    const edu = (d.education || []).map((e) =>
      `<div class="tl-item"><div class="tl-head"><span class="tl-title">${esc(e.degree || "Bằng cấp")}</span><span class="tl-period">${period(e.start_date, e.end_date)}</span></div>
       <div class="tl-sub">${esc(e.institution)}${e.major ? ` · ${esc(e.major)}` : ""}</div>${e.gpa ? `<div class="muted" style="font-size:12.5px;margin-top:2px">GPA: ${esc(e.gpa)}</div>` : ""}</div>`).join("");

    const projects = (d.projects || []).map((p) =>
      `<div class="tl-item"><div class="tl-head"><span class="tl-title">${esc(p.name)}</span>${p.role ? `<span class="tl-period">${esc(p.role)}</span>` : ""}</div>
       ${p.description ? `<p class="doc-text" style="margin-top:4px">${esc(p.description)}</p>` : ""}${chips(p.technologies)}</div>`).join("");

    return `
      <div class="doc-profile">
        <div class="avatar avatar-lg">${esc(initials(name))}</div>
        <div style="min-width:0">
          <h2>${esc(name)}</h2>
          ${d.summary?.professional_title ? `<div class="subtitle">${esc(d.summary.professional_title)}</div>` : ""}
          <div class="doc-meta">
            ${metaItem("mail", ci.email ? esc(ci.email) : "")}
            ${metaItem("phone", ci.phone ? esc(ci.phone) : "")}
            ${metaItem("pin", loc ? esc(loc) : "")}
            ${metaItem("link", ci.linkedin_url ? `<a href="${safeUrl(ci.linkedin_url)}" target="_blank" rel="noopener">LinkedIn</a>` : "")}
            ${metaItem("globe", ci.portfolio_url ? `<a href="${safeUrl(ci.portfolio_url)}" target="_blank" rel="noopener">Portfolio</a>` : "")}
          </div>
        </div>
      </div>
      ${section("Tóm tắt", d.summary?.career_summary ? `<p class="doc-text">${esc(d.summary.career_summary)}</p>` : "")}
      ${section("Kỹ năng", skillHtml)}
      ${section("Kinh nghiệm làm việc", work ? `<div class="timeline">${work}</div>` : "")}
      ${section("Học vấn", edu ? `<div class="timeline">${edu}</div>` : "")}
      ${section("Dự án", projects ? `<div class="timeline">${projects}</div>` : "")}
      ${section("Chứng chỉ", chips((d.certifications || []).map((c) => c.name + (c.issuer ? ` · ${c.issuer}` : "")), "chip-warning"))}
      ${section("Ngoại ngữ", chips((d.languages || []).map((l) => l.language + (l.proficiency ? ` · ${l.proficiency}` : ""))))}
    `;
  }

  function renderJD(d) {
    const ji = d.job_info || {};
    const sk = d.skills || {};
    const loc = ji.location ? [ji.location.city, ji.location.country].filter(Boolean).join(", ") : "";
    const req = sk.required_technical_skills || [];
    const skillLine = (s) => s.name + (s.min_years ? ` · ${s.min_years}+ năm` : "");
    const must = req.filter((s) => s.weight === "must_have").map(skillLine);
    const imp = req.filter((s) => s.weight !== "must_have").map(skillLine);
    const nice = (sk.preferred_technical_skills || []).map(skillLine);
    const er = d.education_requirements;
    const sr = d.compensation?.salary_range;
    const salary = sr && (sr.min || sr.max)
      ? `${[sr.min, sr.max].filter(Boolean).map((v) => Number(v).toLocaleString("vi-VN")).join(" – ")} ${sr.currency || ""}` : "";

    const skillGroups = [
      must.length && `<div class="skill-group"><div class="skill-group-label">Bắt buộc</div>${chips(must, "chip-danger")}</div>`,
      imp.length && `<div class="skill-group"><div class="skill-group-label">Quan trọng</div>${chips(imp, "chip-primary")}</div>`,
      nice.length && `<div class="skill-group"><div class="skill-group-label">Ưu tiên (điểm cộng)</div>${chips(nice, "chip-success")}</div>`,
      sk.required_soft_skills?.length && `<div class="skill-group"><div class="skill-group-label">Kỹ năng mềm</div>${chips(sk.required_soft_skills)}</div>`,
    ].filter(Boolean).join("");

    const list = (items) => (items?.length ? `<ul class="tl-list" style="margin-top:0">${items.map((r) => `<li>${esc(r)}</li>`).join("")}</ul>` : "");

    return `
      <div class="doc-profile">
        <div class="avatar avatar-lg avatar-jd">${icon("briefcase", "icon-lg")}</div>
        <div style="min-width:0">
          <h2>${esc(ji.job_title || "Vị trí tuyển dụng")}</h2>
          ${ji.company_name || ji.department ? `<div class="subtitle">${esc([ji.company_name, ji.department].filter(Boolean).join(" · "))}</div>` : ""}
          <div class="doc-meta">
            ${metaItem("pin", loc ? esc(loc) : "")}
            ${metaItem("clock", ji.employment_type ? esc(ji.employment_type) : "")}
            ${metaItem("trending", ji.seniority_level ? esc(ji.seniority_level) : "")}
            ${metaItem("briefcase", d.experience_requirements?.min_years_experience_total ? `${esc(d.experience_requirements.min_years_experience_total)}+ năm kinh nghiệm` : "")}
          </div>
        </div>
      </div>
      ${section("Mô tả vị trí", d.summary?.role_summary ? `<p class="doc-text">${esc(d.summary.role_summary)}</p>` : "")}
      ${section("Yêu cầu kỹ năng", skillGroups)}
      ${section("Trách nhiệm công việc", list(d.responsibilities))}
      ${section("Học vấn", er && (er.min_degree_level || er.preferred_majors?.length) ? `<div class="info-grid">
          <div class="info-cell"><label>Bằng cấp tối thiểu</label><span>${esc(DEGREE[er.min_degree_level] || er.min_degree_level || "—")}</span></div>
          <div class="info-cell"><label>Mức độ</label><span>${er.required ? "Bắt buộc" : "Ưu tiên"}</span></div>
          ${er.preferred_majors?.length ? `<div class="info-cell" style="grid-column:1/-1"><label>Chuyên ngành ưu tiên</label>${chips(er.preferred_majors)}</div>` : ""}
        </div>` : "")}
      ${section("Điều kiện bắt buộc khác", list(d.qualifications?.must_have))}
      ${section("Điều kiện ưu tiên", list(d.qualifications?.nice_to_have))}
      ${section("Lương & phúc lợi", salary || d.compensation?.benefits?.length
        ? `${salary ? `<div style="margin-bottom:10px"><span class="badge badge-success" style="height:26px;font-size:13px">${esc(salary)}</span></div>` : ""}${chips(d.compensation?.benefits)}` : "")}
    `;
  }

  // ── Document drawer: editor ───────────────────────────────────────────
  const HIDDEN_FIELDS = new Set(["_id", "id", "task_id", "original_file_path", "created_at"]);
  const LABELS = {
    candidate_info: "Thông tin ứng viên", full_name: "Họ và tên", email: "Email", phone: "Số điện thoại", location: "Địa điểm",
    city: "Thành phố", country: "Quốc gia", linkedin_url: "LinkedIn", portfolio_url: "Portfolio", summary: "Tóm tắt",
    professional_title: "Chức danh", career_summary: "Tóm tắt sự nghiệp", work_experience: "Kinh nghiệm làm việc",
    company: "Công ty", job_title: "Chức danh", start_date: "Bắt đầu", end_date: "Kết thúc", employment_type: "Hình thức",
    responsibilities: "Trách nhiệm", achievements: "Thành tựu", technologies_used: "Công nghệ", education: "Học vấn",
    institution: "Trường", degree: "Bằng cấp", major: "Chuyên ngành", gpa: "GPA", skills: "Kỹ năng",
    technical_skills: "Kỹ năng kỹ thuật", soft_skills: "Kỹ năng mềm", name: "Tên", category: "Phân loại",
    proficiency: "Mức độ", certifications: "Chứng chỉ", issuer: "Đơn vị cấp", issue_date: "Ngày cấp", expiry_date: "Ngày hết hạn",
    languages: "Ngoại ngữ", language: "Ngôn ngữ", projects: "Dự án", description: "Mô tả", technologies: "Công nghệ",
    role: "Vai trò", url: "Đường dẫn", job_info: "Thông tin công việc", department: "Phòng ban", company_name: "Tên công ty",
    seniority_level: "Cấp bậc", remote_option: "Làm từ xa", role_summary: "Tóm tắt vị trí",
    experience_requirements: "Yêu cầu kinh nghiệm", min_years_experience_total: "Số năm KN tối thiểu",
    min_years_experience_relevant: "Số năm KN liên quan", required_industry_background: "Ngành nghề yêu cầu",
    management_experience_required: "Yêu cầu quản lý", education_requirements: "Yêu cầu học vấn",
    min_degree_level: "Bằng cấp tối thiểu", preferred_majors: "Chuyên ngành ưu tiên", required: "Bắt buộc",
    required_technical_skills: "Kỹ năng bắt buộc / quan trọng", preferred_technical_skills: "Kỹ năng ưu tiên",
    required_soft_skills: "Kỹ năng mềm yêu cầu", min_proficiency: "Mức độ tối thiểu", min_years: "Số năm tối thiểu",
    weight: "Mức độ quan trọng", certifications_required: "Chứng chỉ yêu cầu", languages_required: "Ngoại ngữ yêu cầu",
    qualifications: "Điều kiện khác", must_have: "Bắt buộc", nice_to_have: "Ưu tiên", compensation: "Lương & phúc lợi",
    salary_range: "Khoảng lương", min: "Tối thiểu", max: "Tối đa", currency: "Tiền tệ", benefits: "Phúc lợi",
  };
  const label = (key) => LABELS[key] || String(key).replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase());

  function setByPath(obj, path, value) {
    let target = obj;
    for (let i = 0; i < path.length - 1; i++) target = target[path[i]];
    target[path[path.length - 1]] = value;
  }

  function fieldInput(value, path) {
    const p = esc(JSON.stringify(path));
    if (typeof value === "boolean") {
      return `<select class="select" data-path="${p}" data-kind="bool"><option value="true" ${value ? "selected" : ""}>Có</option><option value="false" ${value ? "" : "selected"}>Không</option></select>`;
    }
    if (typeof value === "number") return `<input class="input" type="number" step="any" data-path="${p}" data-kind="number" value="${esc(value)}">`;
    const kind = value === null ? "nullable" : "string";
    const text = value ?? "";
    return String(text).length > 90
      ? `<textarea class="textarea" rows="3" data-path="${p}" data-kind="${kind}">${esc(text)}</textarea>`
      : `<input class="input" data-path="${p}" data-kind="${kind}" value="${esc(text)}">`;
  }

  function fieldsFor(obj, path) {
    return Object.keys(obj).filter((k) => !HIDDEN_FIELDS.has(k)).map((key) => {
      const value = obj[key];
      const p = [...path, key];
      if (Array.isArray(value)) return `<div class="field"><span class="field-label">${esc(label(key))}</span>${arrayEditor(value, p)}</div>`;
      if (value && typeof value === "object") return `<div class="field"><span class="field-label">${esc(label(key))}</span><div class="form-nested">${fieldsFor(value, p)}</div></div>`;
      return `<label class="field"><span class="field-label">${esc(label(key))}</span>${fieldInput(value, p)}</label>`;
    }).join("");
  }

  function arrayEditor(arr, path) {
    const p = esc(JSON.stringify(path));
    const items = arr.map((item, i) => {
      const ip = [...path, i];
      const body = item && typeof item === "object" ? fieldsFor(item, ip) : fieldInput(item, ip);
      return `<div class="array-item"><div class="array-item-head"><span>#${i + 1}</span>
        <button type="button" class="btn btn-ghost btn-icon btn-sm" data-arr-remove="${p}" data-index="${i}" title="Xóa mục">${icon("trash", "icon-sm")}</button></div>${body}</div>`;
    }).join("");
    return `<div class="stack" style="gap:8px">${items}<button type="button" class="btn btn-secondary btn-sm" data-arr-add="${p}" style="align-self:flex-start">${icon("plus", "icon-sm")}Thêm mục</button></div>`;
  }

  function renderEditor() {
    const draft = state.drawer.draft;
    const sections = Object.keys(draft).filter((k) => !HIDDEN_FIELDS.has(k)).map((key, idx) => {
      const value = draft[key];
      let body;
      if (Array.isArray(value)) body = arrayEditor(value, [key]);
      else if (value && typeof value === "object") body = fieldsFor(value, [key]);
      else body = `<label class="field">${fieldInput(value, [key])}</label>`;
      return `<details class="form-section" ${idx < 2 ? "open" : ""}><summary>${icon("chevronRight", "icon-sm")}${esc(label(key))}</summary><div class="form-section-body">${body}</div></details>`;
    }).join("");
    $("#drawer-body").innerHTML = `<div class="callout callout-info" style="margin-bottom:16px">${icon("info", "icon-sm")}<span>Dữ liệu sẽ được kiểm tra theo schema trước khi lưu.</span></div>${sections}`;
  }

  function onEditorInput(e) {
    const el = e.target.closest("[data-path]");
    if (!el) return;
    const path = JSON.parse(el.dataset.path);
    let v = el.value;
    if (el.dataset.kind === "number") v = v === "" ? null : Number(v);
    else if (el.dataset.kind === "bool") v = v === "true";
    else if (el.dataset.kind === "nullable" && v === "") v = null;
    setByPath(state.drawer.draft, path, v);
  }

  function onEditorClick(e) {
    const add = e.target.closest("[data-arr-add]");
    const remove = e.target.closest("[data-arr-remove]");
    if (!add && !remove) return;
    const open = $$("details.form-section", $("#drawer-body")).map((d) => d.open);
    if (add) {
      const path = JSON.parse(add.dataset.arrAdd);
      const arr = path.reduce((o, k) => o[k], state.drawer.draft);
      const tpl = arr[0];
      arr.push(tpl && typeof tpl === "object" ? Object.fromEntries(Object.keys(tpl).map((k) => [k, Array.isArray(tpl[k]) ? [] : null])) : "");
    } else {
      const path = JSON.parse(remove.dataset.arrRemove);
      path.reduce((o, k) => o[k], state.drawer.draft).splice(Number(remove.dataset.index), 1);
    }
    renderEditor();
    $$("details.form-section", $("#drawer-body")).forEach((d, i) => (d.open = open[i] ?? d.open));
  }

  // ── Drawer control ────────────────────────────────────────────────────
  function setDrawerTab(tab) {
    $$("[data-drawer-tab].tab").forEach((t) => t.classList.toggle("active", t.dataset.drawerTab === tab));
    $("#drawer-footer").classList.toggle("hidden", tab !== "edit");
    const { type, doc } = state.drawer;
    if (!doc) return;
    if (tab === "edit") {
      state.drawer.draft = structuredClone(doc);
      renderEditor();
    } else {
      $("#drawer-body").innerHTML = `<div class="doc-viewer">${type === "cv" ? renderCV(doc) : renderJD(doc)}</div>`;
    }
    $("#drawer-body").scrollTop = 0;
  }

  async function openDrawer(type, id, tab = "view") {
    state.drawer = { type, id, doc: null, draft: null };
    $("#drawer-overlay").classList.add("open");
    $("#drawer").classList.add("open");
    $("#drawer").setAttribute("aria-hidden", "false");
    $("#drawer-footer").classList.add("hidden");
    $("#drawer-body").innerHTML = `<div class="stack"><div class="row" style="gap:14px"><div class="skeleton" style="width:56px;height:56px;border-radius:14px"></div><div style="flex:1"><div class="skeleton" style="height:16px;width:50%"></div><div class="skeleton" style="height:12px;width:30%;margin-top:8px"></div></div></div><div class="skeleton" style="height:120px"></div><div class="skeleton" style="height:180px"></div></div>`;
    try {
      const { data } = await api(`/documents/${type}s/${encodeURIComponent(id)}`);
      state.drawer.doc = data;
      setDrawerTab(tab);
    } catch (err) {
      $("#drawer-body").innerHTML = `<div class="callout callout-danger">${icon("alert", "icon-sm")}<span>${esc(err.message)}</span></div>`;
    }
  }

  function closeDrawer() {
    $("#drawer-overlay").classList.remove("open");
    $("#drawer").classList.remove("open");
    $("#drawer").setAttribute("aria-hidden", "true");
  }

  async function saveDrawer() {
    const { type, id, draft } = state.drawer;
    const btn = $("#drawer-save");
    btn.disabled = true;
    btn.innerHTML = `<span class="spinner"></span>Đang lưu…`;
    try {
      await api(`/documents/${type}s/${encodeURIComponent(id)}`, { method: "PUT", body: draft });
      state.drawer.doc = structuredClone(draft);
      toast("Đã lưu thay đổi", "", "success");
      setDrawerTab("view");
      await loadDocuments();
      const list = type === "cv" ? state.cvs : state.jds;
      if (state.selected[type]?.id === id) {
        const item = list.find((d) => d.id === id);
        if (item) state.selected[type].name = docName(type, item);
        renderSelection();
      }
    } catch (err) {
      toast("Không lưu được", err.message, "error");
    } finally {
      btn.disabled = false;
      btn.innerHTML = `${icon("save")}Lưu thay đổi`;
    }
  }

  // ── Evaluation ────────────────────────────────────────────────────────
  const EVAL_STEPS = [
    { label: "Kiểm tra dữ liệu đầu vào", nodes: ["check_extraction"] },
    { label: "Chấm điểm kỹ năng, kinh nghiệm, học vấn", nodes: ["score_skills", "score_experience", "score_education"] },
    { label: "AI viết nhận xét và gợi ý cải thiện", nodes: ["generate_feedback"] },
    { label: "Tổng hợp báo cáo", nodes: ["aggregate_score", "build_output"] },
  ];

  const scoreColor = (s) => (s >= 80 ? "var(--success)" : s >= 60 ? "var(--primary)" : s >= 40 ? "var(--warning)" : "var(--danger)");

  function renderEvalProgress(active) {
    $("#eval-output").innerHTML = `<div class="card"><div class="card-header"><div><h3>Đang đánh giá…</h3><p>${esc(state.selected.cv.name)} · ${esc(state.selected.jd.name)}</p></div></div>
      <div class="card-body"><div class="progress-steps">${EVAL_STEPS.map((s, i) => {
        const st = i < active ? "done" : i === active ? "active" : "";
        const ic = i < active ? icon("checkCircle") : i === active ? '<span class="spinner"></span>' : icon("circle");
        return `<div class="progress-step ${st}"><span class="state">${ic}</span>${esc(s.label)}</div>`;
      }).join("")}</div></div></div>`;
  }

  function ring(score) {
    const r = 56, c = 2 * Math.PI * r;
    return `<div class="ring"><svg width="132" height="132" viewBox="0 0 132 132">
      <circle class="ring-track" cx="66" cy="66" r="${r}" fill="none" stroke-width="11"/>
      <circle class="ring-value" cx="66" cy="66" r="${r}" fill="none" stroke-width="11" stroke-linecap="round"
        stroke="${scoreColor(score)}" stroke-dasharray="${c}" stroke-dashoffset="${c}" data-offset="${c * (1 - score / 100)}"/>
      </svg><div class="ring-label"><strong>${Math.round(score)}</strong><span>/ 100</span></div></div>`;
  }

  function renderEvalReport(report) {
    const b = report.breakdown || {};
    const bars = [
      ["Kỹ năng", b.skill_score], ["Kinh nghiệm", b.experience_score], ["Học vấn", b.education_score], ["Đánh giá định tính", b.qualitative_score],
    ].map(([name, v = 0]) => `<div class="bar-row"><span class="label">${name}</span><div class="bar"><span style="width:0;background:${scoreColor(v)}" data-width="${v}%"></span></div><span class="value">${Math.round(v)}</span></div>`).join("");

    const mustMissing = new Set(report.missing_must_have_skills || []);
    const otherMissing = (report.missing_skills || []).filter((s) => !mustMissing.has(s));
    const skillBlock = (title, items, cls, ic) => items.length
      ? `<div><div class="section-title">${icon(ic, "icon-sm")}${title} <span class="badge">${items.length}</span></div>${chips(items, cls)}</div>` : "";

    $("#eval-output").innerHTML = `
      <div class="stack">
        <div class="card">
          <div class="score-hero">
            ${ring(report.match_score)}
            <div style="flex:1;min-width:0">
              <div class="row" style="margin-bottom:8px;flex-wrap:wrap">
                <span class="badge" style="background:color-mix(in srgb, ${scoreColor(report.match_score)} 14%, transparent);color:${scoreColor(report.match_score)};height:26px;font-size:13px;text-transform:capitalize">${esc(report.fit_level)}</span>
                <span class="muted" style="font-size:13px">${esc(state.selected.cv.name)} → ${esc(state.selected.jd.name)}</span>
              </div>
              <p class="doc-text" style="font-size:14px">${esc(report.overall_impression)}</p>
              <div class="row" style="margin-top:14px">
                <button class="btn btn-primary btn-sm" data-start-interview>${icon("chat", "icon-sm")}Phỏng vấn thử với cặp này</button>
              </div>
            </div>
          </div>
        </div>

        <div class="grid grid-2">
          <div class="card"><div class="card-header"><h3>Chi tiết điểm số</h3></div><div class="card-body bars">${bars}</div></div>
          <div class="card"><div class="card-header"><h3>Phân tích kỹ năng</h3></div><div class="card-body stack">
            ${skillBlock("Đã đáp ứng", report.matched_skills || [], "chip-success", "checkCircle")}
            ${skillBlock("Thiếu kỹ năng bắt buộc", [...mustMissing], "chip-danger", "warning")}
            ${skillBlock("Còn thiếu", otherMissing, "chip-warning", "alert")}
            ${!(report.matched_skills?.length || report.missing_skills?.length) ? '<p class="muted">JD không liệt kê kỹ năng cụ thể.</p>' : ""}
          </div></div>
        </div>

        <div class="grid grid-2">
          <div class="card"><div class="card-header"><h3>Điểm mạnh</h3></div><div class="card-body">
            ${report.strengths?.length ? `<ul class="bullet-list">${report.strengths.map((s) => `<li><span style="color:var(--warning)">${icon("star", "icon-sm")}</span><span>${esc(s)}</span></li>`).join("")}</ul>` : '<p class="muted">Không có.</p>'}
          </div></div>
          <div class="card"><div class="card-header"><h3>Gợi ý cải thiện</h3></div><div class="card-body stack" style="gap:10px">
            ${report.improvement_suggestions?.length ? report.improvement_suggestions.map((s) => `<div class="suggestion"><div class="suggestion-area">${esc(s.area)}</div><p>${esc(s.suggestion)}</p></div>`).join("") : '<p class="muted">Không có.</p>'}
          </div></div>
        </div>
      </div>`;

    requestAnimationFrame(() => requestAnimationFrame(() => {
      $$(".ring-value[data-offset]").forEach((c) => (c.style.strokeDashoffset = c.dataset.offset));
      $$(".bar > span[data-width]").forEach((s) => (s.style.width = s.dataset.width));
    }));
  }

  async function runEvaluation() {
    const { cv, jd } = state.selected;
    if (!cv || !jd) return;
    const btn = $("#btn-evaluate");
    btn.disabled = true;
    let step = 0;
    renderEvalProgress(step);
    $("#eval-output").scrollIntoView({ behavior: "smooth", block: "start" });

    let report = null;
    let failure = null;
    try {
      await stream("/evaluation/evaluate/stream", { cv_id: cv.id, jd_id: jd.id }, (ev) => {
        if (ev.type === "node_start") {
          const idx = EVAL_STEPS.findIndex((s) => s.nodes.includes(ev.data.node));
          if (idx > step) renderEvalProgress((step = idx));
        } else if (ev.type === "done") report = ev.data.data;
        else if (ev.type === "error") failure = ev.data.message;
      });
    } catch (err) {
      failure = err.message;
    }
    btn.disabled = false;

    if (report) renderEvalReport(report);
    else {
      $("#eval-output").innerHTML = `<div class="callout callout-danger">${icon("alert", "icon-sm")}<div><strong>Đánh giá thất bại.</strong> ${esc(failure || "Không nhận được kết quả.")}</div></div>`;
    }
  }

  function startInterview() {
    const { cv, jd } = state.selected;
    if (!cv || !jd) return;
    const params = new URLSearchParams({ cv: cv.id, jd: jd.id, cvName: cv.name, jdName: jd.name });
    location.href = `/static/interview.html?${params}`;
  }

  // ── Events ────────────────────────────────────────────────────────────
  function bindEvents() {
    document.addEventListener("click", (e) => {
      const t = e.target;
      const nav = t.closest("[data-view]");
      if (nav) return showView(nav.dataset.view);
      const go = t.closest("[data-goto]");
      if (go) return showView(go.dataset.goto);

      const open = t.closest("[data-open]");
      if (open) { const [type, id] = open.dataset.open.split(":"); return openDrawer(type, id); }
      const edit = t.closest("[data-edit]");
      if (edit) { const [type, id] = edit.dataset.edit.split(":"); return openDrawer(type, id, "edit"); }
      const del = t.closest("[data-delete]");
      if (del) { const [type, id] = del.dataset.delete.split(":"); return deleteDoc(type, id); }

      const pick = t.closest("[data-pick]");
      if (pick) {
        const [type, id] = pick.dataset.pick.split(":");
        const item = (type === "cv" ? state.cvs : state.jds).find((d) => d.id === id);
        state.selected[type] = state.selected[type]?.id === id ? null : { id, name: docName(type, item) };
        renderPicker(type);
        renderSelection();
        return;
      }
      if (t.closest("[data-start-interview]")) return startInterview();

      const lib = t.closest("[data-lib]");
      if (lib) { state.libTab = lib.dataset.lib; syncLibTabs(); return renderLibrary(); }
      const dtab = t.closest("[data-drawer-tab]");
      if (dtab && state.drawer.doc) return setDrawerTab(dtab.dataset.drawerTab);
    });

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && $("#drawer").classList.contains("open")) closeDrawer();
      if ((e.key === "Enter" || e.key === " ") && e.target.matches("[data-pick]")) { e.preventDefault(); e.target.click(); }
    });

    $("#lib-search").addEventListener("input", (e) => { state.libQuery = e.target.value; renderLibrary(); });
    $$("[data-pick-search]").forEach((inp) => inp.addEventListener("input", (e) => {
      state.pickQuery[inp.dataset.pickSearch] = e.target.value;
      renderPicker(inp.dataset.pickSearch);
    }));

    $("#btn-refresh").addEventListener("click", loadDocuments);
    $("#btn-evaluate").addEventListener("click", runEvaluation);
    $("#btn-interview").addEventListener("click", startInterview);
    $("#menu-toggle").addEventListener("click", () => $("#sidebar").classList.toggle("open"));

    $("#drawer-close").addEventListener("click", closeDrawer);
    $("#drawer-overlay").addEventListener("click", closeDrawer);
    $("#drawer-save").addEventListener("click", saveDrawer);
    $("#drawer-body").addEventListener("input", onEditorInput);
    $("#drawer-body").addEventListener("change", onEditorInput);
    $("#drawer-body").addEventListener("click", onEditorClick);

    window.addEventListener("hashchange", () => showView(location.hash.slice(1)));
  }

  // ── Init ──────────────────────────────────────────────────────────────
  document.addEventListener("DOMContentLoaded", () => {
    hydrateIcons();
    initTheme();
    bindEvents();
    initDropzones();
    showView(location.hash.slice(1) || "overview");
    renderAll();
    loadDocuments();
    loadHealth($("#health"));
    setInterval(() => loadHealth($("#health")), 30000);
  });
})();
