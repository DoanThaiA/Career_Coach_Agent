/* Interview room: setup, streamed Q&A, progress, final report. */
(() => {
  "use strict";
  const { icon, esc, $, $$, api, stream, toast, initTheme, loadHealth, markdown } = window.CC;

  const STORAGE_PREFIX = "cc-interview:";
  const NODE_STATUS = {
    interview_plan_node: "Đang phân tích CV & JD để lập kế hoạch phỏng vấn…",
    question_generator_node: "Đang soạn câu hỏi…",
    evidence_extractor_node: "Đang phân tích câu trả lời của bạn…",
    scoring_engine_node: "Đang đánh giá câu trả lời…",
    followup_decision_node: "Đang cân nhắc câu hỏi tiếp theo…",
    followup_generator_node: "Đang soạn câu hỏi đào sâu…",
    topic_completion_node: "Chuyển sang chủ đề tiếp theo…",
    report_generator_node: "Đang tổng hợp báo cáo đánh giá…",
  };
  const DECISION = {
    Pass: { label: "Đạt", icon: "checkCircle" },
    Consider: { label: "Cân nhắc", icon: "alert" },
    Fail: { label: "Chưa đạt", icon: "x" },
  };

  const s = {
    threadId: null,
    meta: { cvName: "", jdName: "" },
    transcript: [], // {role: "ai" | "human" | "system", text, topic}
    topics: [], // names indexed by topic_index
    totalTopics: 0,
    topicIndex: 0,
    answers: 0,
    startedAt: null,
    busy: false,
    session: null,
    lastAnswer: null,
  };

  function hydrateIcons(root = document) {
    $$("[data-icon]", root).forEach((el) => {
      el.innerHTML = icon(el.dataset.icon, el.dataset.cls || "");
      el.removeAttribute("data-icon");
    });
  }

  function show(section) {
    ["setup", "room", "report-view"].forEach((id) => $(`#${id}`).classList.toggle("hidden", id !== section));
  }

  function setBadge(text, cls = "") {
    const b = $("#session-badge");
    b.className = `badge ${cls}`;
    b.textContent = text;
  }

  // ── Persistence (the API has no transcript endpoint) ──────────────────
  function persist() {
    if (!s.threadId) return;
    const { meta, transcript, topics, totalTopics, topicIndex, answers, startedAt } = s;
    sessionStorage.setItem(STORAGE_PREFIX + s.threadId, JSON.stringify({ meta, transcript, topics, totalTopics, topicIndex, answers, startedAt }));
  }

  function restore(threadId) {
    try {
      const saved = JSON.parse(sessionStorage.getItem(STORAGE_PREFIX + threadId) || "null");
      if (saved) Object.assign(s, saved);
      return Boolean(saved);
    } catch {
      return false;
    }
  }

  // ── Messages ──────────────────────────────────────────────────────────
  function messageHtml(m) {
    if (m.role === "system") {
      return `<div class="msg msg-system"><div class="msg-bubble">${icon(m.kind === "error" ? "alert" : "info", "icon-sm")}<span>${esc(m.text)}</span></div></div>`;
    }
    const ai = m.role === "ai";
    return `<div class="msg msg-${m.role}">
      <div class="msg-avatar">${ai ? icon("logo", "icon-sm") : "Bạn"}</div>
      <div class="msg-content">
        <div class="msg-meta">${ai ? "Người phỏng vấn" : "Bạn"}${ai && m.topic ? ` · <span>${esc(m.topic)}</span>` : ""}</div>
        <div class="msg-bubble">${esc(m.text)}</div>
      </div>
    </div>`;
  }

  function renderMessages() {
    const box = $("#messages");
    box.innerHTML = s.transcript.length
      ? s.transcript.map(messageHtml).join("")
      : `<div class="empty" style="margin:auto"><div class="empty-icon">${icon("chat")}</div><h4>Buổi phỏng vấn sắp bắt đầu</h4><p>Câu hỏi đầu tiên sẽ xuất hiện tại đây.</p></div>`;
    scrollBottom();
  }

  function addMessage(m) {
    s.transcript.push(m);
    persist();
    renderMessages();
  }

  function scrollBottom() {
    const box = $("#messages");
    box.scrollTop = box.scrollHeight;
  }

  /** Temporary "AI is working" bubble that can receive streamed tokens. */
  function pendingBubble() {
    const box = $("#messages");
    const wrap = document.createElement("div");
    wrap.className = "msg msg-ai";
    wrap.innerHTML = `<div class="msg-avatar">${icon("logo", "icon-sm")}</div>
      <div class="msg-content"><div class="msg-meta"><span class="spinner" style="width:11px;height:11px"></span><span class="status">Đang xử lý…</span></div>
      <div class="msg-bubble"><span class="typing"><span></span><span></span><span></span></span></div></div>`;
    box.querySelector(".empty")?.remove();
    box.appendChild(wrap);
    scrollBottom();
    let text = "";
    return {
      status(label) { wrap.querySelector(".status").textContent = label; },
      token(t) {
        text += t;
        const bubble = wrap.querySelector(".msg-bubble");
        bubble.textContent = text;
        bubble.classList.add("cursor");
        scrollBottom();
      },
      remove() { wrap.remove(); },
    };
  }

  // ── Progress panel ────────────────────────────────────────────────────
  function renderProgress() {
    const total = s.totalTopics;
    const done = s.session?.status === "completed" ? total : s.topicIndex;
    $("#progress-text").textContent = total ? `Chủ đề ${Math.min(s.topicIndex + 1, total)} / ${total}` : "Đang lập kế hoạch…";
    $("#progress-bar").style.width = total ? `${(done / total) * 100}%` : "0";
    $("#topics").innerHTML = Array.from({ length: total }, (_, i) => {
      const cls = i < done ? "done" : i === s.topicIndex ? "current" : "";
      const name = s.topics[i] || `Chủ đề ${i + 1}`;
      return `<div class="topic ${cls}"><span class="topic-idx">${i < done ? icon("check", "icon-sm") : i + 1}</span><span class="truncate" title="${esc(name)}">${esc(name)}</span></div>`;
    }).join("");
    const current = s.topics[s.topicIndex];
    $("#topic-badge").querySelector(".truncate").textContent = current || "—";
    $("#answer-count").textContent = s.answers;
  }

  function tickTimer() {
    if (!s.startedAt) return;
    const secs = Math.floor((Date.now() - s.startedAt) / 1000);
    $("#timer").textContent = `${String(Math.floor(secs / 60)).padStart(2, "0")}:${String(secs % 60).padStart(2, "0")}`;
  }

  // ── Composer ──────────────────────────────────────────────────────────
  function setComposer(enabled) {
    const ta = $("#answer");
    ta.disabled = !enabled;
    $("#send").disabled = !enabled || !ta.value.trim();
    if (enabled) ta.focus();
  }

  function autoGrow() {
    const ta = $("#answer");
    ta.style.height = "auto";
    ta.style.height = `${Math.min(ta.scrollHeight, 180)}px`;
    $("#char-count").textContent = `${ta.value.length} / 5000`;
    $("#send").disabled = ta.disabled || !ta.value.trim();
  }

  // ── Session handling ──────────────────────────────────────────────────
  function applySession(session) {
    s.session = session;
    if (session.thread_id && session.thread_id !== s.threadId) {
      s.threadId = session.thread_id;
      history.replaceState(null, "", `?thread=${encodeURIComponent(s.threadId)}`);
    }

    if (session.status === "interviewing") {
      if (session.total_topics) s.totalTopics = session.total_topics;
      if (typeof session.topic_index === "number") s.topicIndex = session.topic_index;
      if (session.current_topic) s.topics[s.topicIndex] = session.current_topic;
      const last = s.transcript[s.transcript.length - 1];
      if (session.question && !(last?.role === "ai" && last.text === session.question)) {
        addMessage({ role: "ai", text: session.question, topic: session.current_topic });
      }
      setBadge("Đang phỏng vấn", "badge-primary");
      $("#room-subtitle").textContent = [s.meta.cvName, s.meta.jdName].filter(Boolean).join(" · ") || "Đang phỏng vấn";
      renderProgress();
      persist();
      setComposer(true);
    } else if (session.status === "completed") {
      s.topicIndex = s.totalTopics;
      renderProgress();
      persist();
      setComposer(false);
      showReport(session);
    } else {
      setBadge("Lỗi", "badge-danger");
      addMessage({ role: "system", kind: "error", text: session.error || "Phiên phỏng vấn gặp lỗi." });
      setComposer(false);
      $("#btn-new").classList.remove("hidden");
    }
  }

  async function runStream(path, body, { retryAnswer = null } = {}) {
    s.busy = true;
    setComposer(false);
    const bubble = pendingBubble();
    let result = null;
    let failure = null;
    try {
      await stream(path, body, (ev) => {
        if (ev.type === "node_start") bubble.status(NODE_STATUS[ev.data.node] || ev.data.label);
        else if (ev.type === "llm_token") bubble.token(ev.data.token);
        else if (ev.type === "done") result = ev.data;
        else if (ev.type === "error") failure = ev.data.message;
      });
    } catch (err) {
      failure = err.message;
    }
    bubble.remove();
    s.busy = false;

    if (result) return applySession(result);

    addMessage({ role: "system", kind: "error", text: failure || "Không nhận được phản hồi từ máy chủ." });
    if (retryAnswer !== null && s.threadId) {
      s.lastAnswer = retryAnswer;
      showRetry();
    } else if (!s.threadId) {
      $("#btn-new").classList.remove("hidden");
    } else {
      setComposer(true);
    }
  }

  function showRetry() {
    const box = $("#messages");
    const row = document.createElement("div");
    row.className = "msg msg-system";
    row.innerHTML = `<button class="btn btn-secondary btn-sm">${icon("refresh", "icon-sm")}Thử lại</button>`;
    row.querySelector("button").onclick = () => {
      row.remove();
      // The backend resumes from the recorded answer, so this never duplicates it.
      runStream("/interview/answer/stream", { thread_id: s.threadId, answer: s.lastAnswer }, { retryAnswer: s.lastAnswer });
    };
    box.appendChild(row);
    scrollBottom();
  }

  async function sendAnswer() {
    const ta = $("#answer");
    const answer = ta.value.trim();
    if (!answer || s.busy || !s.threadId) return;
    ta.value = "";
    autoGrow();
    s.answers += 1;
    addMessage({ role: "human", text: answer });
    renderProgress();
    await runStream("/interview/answer/stream", { thread_id: s.threadId, answer }, { retryAnswer: answer });
  }

  async function startById(cvId, jdId) {
    s.startedAt = Date.now();
    show("room");
    setBadge("Đang khởi tạo", "badge-info");
    $("#room-subtitle").textContent = [s.meta.cvName, s.meta.jdName].filter(Boolean).join(" · ") || "Đang chuẩn bị…";
    renderMessages();
    renderProgress();
    await runStream("/interview/start_by_id/stream", { cv_id: cvId, jd_id: jdId });
  }

  async function resume(threadId) {
    s.threadId = threadId;
    const hadLocal = restore(threadId);
    show("room");
    renderMessages();
    renderProgress();
    try {
      const session = await api(`/interview/status/${encodeURIComponent(threadId)}`);
      if (!hadLocal) s.startedAt = Date.now();
      applySession(session);
    } catch (err) {
      if (err.status === 404) {
        toast("Phiên phỏng vấn không còn tồn tại", "Máy chủ có thể đã khởi động lại. Hãy bắt đầu phiên mới.", "error");
        sessionStorage.removeItem(STORAGE_PREFIX + threadId);
        history.replaceState(null, "", location.pathname);
        return initSetup();
      }
      addMessage({ role: "system", kind: "error", text: err.message });
    }
  }

  // ── Report ────────────────────────────────────────────────────────────
  function showReport(session) {
    const d = DECISION[session.final_decision] || { label: session.final_decision, icon: "info" };
    setBadge(`Hoàn tất · ${d.label}`, session.final_decision === "Pass" ? "badge-success" : session.final_decision === "Fail" ? "badge-danger" : "badge-warning");
    $("#report-subtitle").textContent = [s.meta.cvName, s.meta.jdName].filter(Boolean).join(" · ") || "Kết quả đánh giá cuối buổi";
    const score = typeof session.overall_score === "number" ? session.overall_score.toFixed(1) : "—";
    $("#report-head").innerHTML = `
      <div class="avatar avatar-lg" style="background:linear-gradient(135deg,#6366f1,#8b5cf6);color:#fff">${icon("award", "icon-lg")}</div>
      <div style="flex:1">
        <div class="muted" style="font-size:12.5px">Kết luận</div>
        <span class="decision decision-${esc(session.final_decision)}">${icon(d.icon, "icon-sm")}${esc(d.label)}</span>
      </div>
      <div style="text-align:right">
        <div class="muted" style="font-size:12.5px">Điểm trung bình</div>
        <div style="font-size:28px;font-weight:700;letter-spacing:-0.02em;line-height:1.2">${esc(score)}<span class="muted" style="font-size:15px;font-weight:500"> / 10</span></div>
      </div>
      <div style="text-align:right;padding-left:18px;border-left:1px solid var(--border)">
        <div class="muted" style="font-size:12.5px">Chủ đề · Câu trả lời</div>
        <div style="font-size:20px;font-weight:600;line-height:1.5">${esc(session.total_topics ?? s.totalTopics)} · ${esc(s.answers)}</div>
      </div>`;
    // Drop the first H1 (duplicated by the page header).
    const md = String(session.report || "").replace(/^#\s+.*\n?/, "");
    $("#report-body").innerHTML = markdown(md) || '<p class="muted">Không có nội dung báo cáo.</p>';
    $("#btn-new").classList.remove("hidden");
    show("report-view");
    window.scrollTo({ top: 0 });
  }

  // ── Setup ─────────────────────────────────────────────────────────────
  async function initSetup() {
    show("setup");
    setBadge("Chưa bắt đầu");
    const cvSel = $("#setup-cv");
    const jdSel = $("#setup-jd");
    try {
      const [cvs, jds] = await Promise.all([api("/documents/cvs"), api("/documents/jds")]);
      const opts = (items, key, empty) =>
        items.length
          ? `<option value="">— Chọn —</option>${items.map((d) => `<option value="${esc(d.id)}">${esc(d[key] || "Không có tên")}</option>`).join("")}`
          : `<option value="">${empty}</option>`;
      cvSel.innerHTML = opts(cvs.data, "name", "Chưa có CV — hãy tải lên trước");
      jdSel.innerHTML = opts(jds.data, "title", "Chưa có JD — hãy tải lên trước");
    } catch (err) {
      toast("Không tải được danh sách tài liệu", err.message, "error");
    }
    const update = () => ($("#setup-start").disabled = !(cvSel.value && jdSel.value));
    cvSel.onchange = jdSel.onchange = update;
    update();
    $("#setup-start").onclick = () => {
      const params = new URLSearchParams({
        cv: cvSel.value, jd: jdSel.value,
        cvName: cvSel.selectedOptions[0].text, jdName: jdSel.selectedOptions[0].text,
      });
      location.search = params.toString();
    };
  }

  // ── Init ──────────────────────────────────────────────────────────────
  document.addEventListener("DOMContentLoaded", () => {
    hydrateIcons();
    initTheme();
    loadHealth($("#health"));

    $("#menu-toggle").addEventListener("click", () => $("#sidebar").classList.toggle("open"));
    $("#answer").addEventListener("input", autoGrow);
    $("#answer").addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
        e.preventDefault();
        sendAnswer();
      }
    });
    $("#send").addEventListener("click", sendAnswer);
    $("#btn-new").addEventListener("click", () => (location.href = "/static/interview.html"));
    $("#btn-transcript").addEventListener("click", () => {
      show("room");
      $("#composer").classList.add("hidden");
      renderMessages();
      const back = document.createElement("div");
      back.className = "msg msg-system";
      back.innerHTML = `<button class="btn btn-primary btn-sm">${icon("award", "icon-sm")}Xem báo cáo</button>`;
      back.querySelector("button").onclick = () => show("report-view");
      $("#messages").appendChild(back);
      scrollBottom();
    });
    $("#btn-print").addEventListener("click", () => window.print());
    window.addEventListener("beforeunload", (e) => {
      if (s.busy) { e.preventDefault(); e.returnValue = ""; }
    });
    setInterval(tickTimer, 1000);

    const params = new URLSearchParams(location.search);
    s.meta = { cvName: params.get("cvName") || "", jdName: params.get("jdName") || "" };
    if (params.get("thread")) resume(params.get("thread"));
    else if (params.get("cv") && params.get("jd")) startById(params.get("cv"), params.get("jd"));
    else initSetup();
  });
})();
