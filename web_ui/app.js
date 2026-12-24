/* SVN Risk Guard — Aegis Studio WebView2 Client */
(() => {
  const TOKEN = window.__AEGIS_TOKEN__ || "";
  const MODE = window.__AEGIS_MODE__ || "control";
  const VERSION = window.__AEGIS_VERSION__ || "4.0.0";

  const ICONS = {
    overview: `<svg class="ic" viewBox="0 0 24 24"><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/></svg>`,
    ai: `<svg class="ic" viewBox="0 0 24 24"><path d="M12 2L14.5 9.5L22 12L14.5 14.5L12 22L9.5 14.5L2 12L9.5 9.5L12 2Z"/></svg>`,
    watch: `<svg class="ic" viewBox="0 0 24 24"><path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/></svg>`,
    svn: `<svg class="ic" viewBox="0 0 24 24"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>`,
    rules: `<svg class="ic" viewBox="0 0 24 24"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg>`,
    notif: `<svg class="ic" viewBox="0 0 24 24"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>`,
    system: `<svg class="ic" viewBox="0 0 24 24"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>`,
    sun: `<svg class="ic" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/></svg>`,
    moon: `<svg class="ic" viewBox="0 0 24 24"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>`,
    refresh: `<svg class="ic" viewBox="0 0 24 24"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>`,
    play: `<svg class="ic" viewBox="0 0 24 24"><polygon points="5 3 19 12 5 21 5 3"/></svg>`,
    eye: `<svg class="ic" viewBox="0 0 24 24"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>`,
    plus: `<svg class="ic" viewBox="0 0 24 24"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>`,
    folder: `<svg class="ic" viewBox="0 0 24 24"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>`,
    external: `<svg class="ic" viewBox="0 0 24 24"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/></svg>`,
    check: `<svg class="ic" viewBox="0 0 24 24"><polyline points="20 6 9 17 4 12"/></svg>`,
    zap: `<svg class="ic" viewBox="0 0 24 24"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>`,
  };

  const NAV_ITEMS = [
    { id: "overview", label: "概览工作台", icon: ICONS.overview },
    { id: "ai", label: "AI 审计引擎", icon: ICONS.ai },
    { id: "watch", label: "提交提醒", icon: ICONS.watch },
    { id: "svn", label: "审计仓库", icon: ICONS.svn },
    { id: "rules", label: "审计规则", icon: ICONS.rules },
    { id: "notif", label: "通知与报告", icon: ICONS.notif },
    { id: "system", label: "系统与运维", icon: ICONS.system },
  ];

  const PROVIDER_PRESETS = [
    { name: "DeepSeek", url: "https://api.deepseek.com" },
    { name: "OpenAI", url: "https://api.openai.com/v1" },
    { name: "OpenRouter", url: "https://openrouter.ai/api/v1" },
    { name: "SiliconFlow", url: "https://api.siliconflow.cn/v1" },
    { name: "Moonshot", url: "https://api.moonshot.cn/v1" },
  ];

  const state = {
    page: "overview",
    dirty: false,
    savedSnapshot: "",
    preferredThinkingLevel: "",
    syncedEffortModel: "",
    syncedEffortBase: "",
    config: null,
    rulesMd: "",
    status: null,
    catalog: { models: [], source: "fallback", is_fresh: false, error: "" },
    effortInfo: { effort_levels: [], default_effort: "", picked_effort: "", source: "fallback", supports_temperature: true },
    watchStates: {},
    repos: [],
    reports: [],
    logs: { lines: [], size_kb: 0 },
    logFilter: "ALL",
    logQuery: "",
    reportFilter: "ALL",
    reportQuery: "",
    selectedWatch: 0,
    recentWatchAuthors: [],
    watchLoading: false,
    showApiKey: false,
    fetchingModels: false,
    testingApi: false,
    apiTestResult: null,
    diagRunning: false,
    diagChecks: null,
    auditRepo: "",
    auditMode: "full_ad",
    cleanReports: false,
    cleanLogs: true,
    showReposPreview: false,
    checkingUpdate: false,
    updateInfo: null,
    updateProgress: null,
  };

  // ==================== Native WebView2 Host Bridge ====================
  const pendingHostCalls = new Map();
  let hostCallSeq = 0;

  if (window.chrome && window.chrome.webview) {
    window.chrome.webview.addEventListener("message", (ev) => {
      const msg = typeof ev.data === "string" ? JSON.parse(ev.data) : ev.data;
      if (msg && msg.id && pendingHostCalls.has(msg.id)) {
        const resolve = pendingHostCalls.get(msg.id);
        pendingHostCalls.delete(msg.id);
        resolve(msg);
      }
    });
  }

  function hostCall(type, payload = {}) {
    if (!(window.chrome && window.chrome.webview)) {
      return Promise.resolve(null);
    }
    const id = "req_" + (++hostCallSeq);
    return new Promise((resolve) => {
      pendingHostCalls.set(id, resolve);
      window.chrome.webview.postMessage({ id, type, ...payload });
    });
  }

  function hostNotify(type) {
    if (window.chrome && window.chrome.webview) {
      window.chrome.webview.postMessage({ type });
    }
  }

  async function pickFolder(title = "选择目录", initialPath = "") {
    if (window.chrome && window.chrome.webview) {
      const res = await hostCall("pick_folder", { title, initialPath });
      return res && res.path ? res.path : null;
    }
    return await openInputModal(title, "请输入本地目录完整路径", initialPath, true);
  }

  async function pickZipFile(title = "选择新版 SVN Risk Guard 发布包 (.zip)") {
    if (window.chrome && window.chrome.webview) {
      const res = await hostCall("pick_file", { title, filter: "SVN Risk Guard 发布包 (*.zip)|*.zip|所有文件 (*.*)|*.*" });
      return res && res.path ? res.path : null;
    }
    return await openInputModal(title, "请输入新版发布包 .zip 的完整路径", "", true);
  }

  // ==================== HTTP API Helper ====================
  async function api(path, options = {}) {
    const headers = { "X-Aegis-Token": TOKEN };
    if (options.body !== undefined) {
      headers["Content-Type"] = "application/json";
    }
    const res = await fetch(path, {
      method: options.method || (options.body !== undefined ? "POST" : "GET"),
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok && !data.error) {
      throw new Error(`HTTP ${res.status}`);
    }
    return { ok: res.ok, status: res.status, data };
  }

  // ==================== Utilities ====================
  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function stableStringify(val) {
    if (val === null || typeof val !== "object") return JSON.stringify(val);
    if (Array.isArray(val)) return "[" + val.map(stableStringify).join(",") + "]";
    const keys = Object.keys(val).sort();
    return "{" + keys.map((k) => JSON.stringify(k) + ":" + stableStringify(val[k])).join(",") + "}";
  }

  function buildStateSnapshot() {
    return stableStringify({
      config: state.config || {},
      rulesMd: String(state.rulesMd || "").replace(/\r\n/g, "\n").trim(),
    });
  }

  function captureSavedSnapshot() {
    state.savedSnapshot = buildStateSnapshot();
    clearDirty();
  }

  function syncDirtyState() {
    const isDirty = Boolean(state.savedSnapshot) && buildStateSnapshot() !== state.savedSnapshot;
    state.dirty = isDirty;
    const btn = document.getElementById("btn-dirty-save");
    if (btn) btn.classList.toggle("hidden", !isDirty);
    return isDirty;
  }

  function markDirty() {
    syncDirtyState();
  }

  function clearDirty() {
    state.dirty = false;
    const btn = document.getElementById("btn-dirty-save");
    if (btn) btn.classList.add("hidden");
  }

  function toast(message, tone = "info", duration = 3400) {
    const stack = document.getElementById("toast-stack");
    const el = document.createElement("div");
    el.className = `toast ${tone}`;
    el.innerHTML = `<span class="toast-dot"></span><span>${esc(message)}</span>`;
    stack.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transform = "translateY(6px)";
      el.style.transition = "all 0.2s ease";
      setTimeout(() => el.remove(), 220);
    }, duration);
  }

  function relTime(ts) {
    if (!ts) return "";
    const diff = Math.max(0, Math.floor(Date.now() / 1000) - ts);
    if (diff < 60) return "刚刚";
    if (diff < 3600) return `${Math.floor(diff / 60)} 分钟前`;
    if (diff < 86400) return `${Math.floor(diff / 3600)} 小时前`;
    const d = new Date(ts * 1000);
    return `${d.getMonth() + 1}/${d.getDate()} ${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
  }

  function sourceLabel(src) {
    return {
      provider: "服务商 /models 接口",
      "provider+models.dev": "服务商 /models + models.dev",
      "models.dev": "models.dev 公开目录",
      fallback: "离线默认",
    }[src] || src || "离线默认";
  }

  function levelBadge(level) {
    const map = {
      HIGH: ["badge-high", "高风险"],
      MEDIUM: ["badge-medium", "中风险"],
      LOW: ["badge-low", "低风险"],
      NONE: ["badge-none", "无风险"],
      INCOMPLETE: ["badge-muted", "未完成"],
    };
    const [cls, txt] = map[level] || ["badge-info", level || "报告"];
    return `<span class="badge ${cls}">${txt}</span>`;
  }

  function watchShortLabel(url) {
    const parts = (url || "").replace(/\/+$/, "").split("/");
    const tail = parts[parts.length - 1] || "";
    const joined = ["trunk", "branches", "tags"].includes(tail)
      ? parts.slice(-2).join("/")
      : tail;
    try { return decodeURIComponent(joined) || url; } catch { return joined || url; }
  }

  function uuidHex() {
    return Array.from(crypto.getRandomValues(new Uint8Array(16)))
      .map((b) => b.toString(16).padStart(2, "0"))
      .join("");
  }

  // ==================== Modal Helpers ====================
  function closeModal() {
    document.getElementById("modal-backdrop").classList.add("hidden");
  }

  function openInputModal(title, desc, initial = "", mono = false, placeholder = "") {
    return new Promise((resolve) => {
      const backdrop = document.getElementById("modal-backdrop");
      const card = document.getElementById("modal-card");
      card.innerHTML = `
        <div class="modal-title">${esc(title)}</div>
        <div class="modal-desc">${esc(desc)}</div>
        <input id="modal-input" class="input ${mono ? "mono" : ""}" value="${esc(initial)}" placeholder="${esc(placeholder)}" />
        <div class="modal-actions">
          <button class="btn btn-secondary" id="modal-cancel">取消</button>
          <button class="btn btn-primary" id="modal-ok">确定</button>
        </div>
      `;
      backdrop.classList.remove("hidden");
      const inp = document.getElementById("modal-input");
      setTimeout(() => { inp.focus(); inp.select(); }, 20);

      const finish = (val) => { closeModal(); resolve(val); };
      document.getElementById("modal-cancel").onclick = () => finish(null);
      document.getElementById("modal-ok").onclick = () => finish(inp.value.trim() || null);
      inp.onkeydown = (e) => {
        if (e.key === "Enter") finish(inp.value.trim() || null);
        if (e.key === "Escape") finish(null);
      };
    });
  }

  function openConfirmModal(title, desc, confirmText = "确认", danger = false) {
    return new Promise((resolve) => {
      const backdrop = document.getElementById("modal-backdrop");
      const card = document.getElementById("modal-card");
      card.innerHTML = `
        <div class="modal-title">${esc(title)}</div>
        <div class="modal-desc">${esc(desc)}</div>
        <div class="modal-actions">
          <button class="btn btn-secondary" id="modal-cancel">取消</button>
          <button class="btn ${danger ? "btn-danger" : "btn-primary"}" id="modal-ok">${esc(confirmText)}</button>
        </div>
      `;
      backdrop.classList.remove("hidden");
      const finish = (v) => { closeModal(); resolve(v); };
      document.getElementById("modal-cancel").onclick = () => finish(false);
      document.getElementById("modal-ok").onclick = () => finish(true);
    });
  }

  // ==================== Theme Toggle ====================
  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("aegis_theme", theme);
    const btn = document.getElementById("btn-theme");
    btn.innerHTML = theme === "dark" ? ICONS.sun : ICONS.moon;
    hostNotify(theme === "dark" ? "theme_dark" : "theme_light");
  }

  // ==================== Service Status & Nav ====================
  function renderServiceCard() {
    const s = state.status;
    const dot = document.getElementById("svc-dot");
    const title = document.getElementById("svc-title");
    const meta = document.getElementById("svc-meta");
    const btnToggle = document.getElementById("btn-svc-toggle");
    const btnRestart = document.getElementById("btn-svc-restart");
    if (!s) return;

    if (s.running) {
      dot.className = "pulse-dot running";
      title.textContent = "守护运行中";
      meta.textContent = `${s.pid ? `PID ${s.pid}` : "托盘常驻"} · ${s.repo_count} 仓库`;
      btnToggle.className = "btn btn-sm btn-danger-soft flex-1";
      btnToggle.textContent = "停止服务";
      btnToggle.disabled = false;
      btnRestart.classList.remove("hidden");
    } else {
      dot.className = "pulse-dot";
      title.textContent = "服务已停止";
      meta.textContent = "点击启动后台实时监控";
      btnToggle.className = "btn btn-sm btn-primary flex-1";
      btnToggle.textContent = "启动服务";
      btnToggle.disabled = false;
      btnRestart.classList.add("hidden");
    }
  }

  function renderNav() {
    const list = document.getElementById("nav-list");
    list.innerHTML = NAV_ITEMS.map((item) => `
      <button class="nav-item ${state.page === item.id ? "active" : ""}" data-page="${item.id}">
        ${item.icon}
        <span>${item.label}</span>
      </button>
    `).join("");

    list.querySelectorAll(".nav-item").forEach((btn) => {
      btn.onclick = () => selectPage(btn.dataset.page);
    });
  }

  function selectPage(pageId) {
    const changed = state.page !== pageId;
    state.page = pageId;
    const navMeta = NAV_ITEMS.find((n) => n.id === pageId);
    document.getElementById("tb-crumb").textContent = navMeta ? navMeta.label : "";
    renderNav();
    renderStage(changed);
    if (pageId === "system") refreshLogs();
    if (pageId === "notif" || pageId === "overview") refreshReports();
  }

  // ==================== Save Config ====================
  async function saveAllConfig(silent = false) {
    const res = await api("/api/config/save", {
      body: { config: state.config, rules_md: state.rulesMd },
    });
    if (!res.ok || !res.data.ok) {
      toast(res.data.error || "保存配置失败", "error", 5000);
      if (typeof res.data.watch_index === "number") {
        state.selectedWatch = res.data.watch_index;
        selectPage("watch");
      }
      return false;
    }
    state.preferredThinkingLevel = state.config.llm_evaluator?.thinking_level || "";
    captureSavedSnapshot();
    if (!silent) toast("配置与规则已保存并热重载", "success");
    return true;
  }

  // ==================== Model Catalog Sync ====================
  let effortSyncSeq = 0;

  async function syncEffortForModel(modelId) {
    const seq = ++effortSyncSeq;
    const llm = state.config.llm_evaluator;
    const targetModel = String(modelId ?? llm.model ?? "").trim();
    const targetBase = String(llm.api_base ?? "").trim();
    const preferredEffort = state.preferredThinkingLevel || llm.thinking_level || "";
    const res = await api("/api/models/effort", {
      body: {
        api_base: targetBase,
        model_id: targetModel,
        current_effort: preferredEffort,
      },
    });
    if (seq !== effortSyncSeq) return false;
    if (res.ok) {
      state.effortInfo = res.data;
      state.syncedEffortModel = targetModel;
      state.syncedEffortBase = targetBase;
      if (res.data.effort_levels.length > 0) {
        llm.thinking_level = res.data.picked_effort;
      } else {
        llm.thinking_level = "";
      }
      return true;
    }
    return false;
  }

  function bindAiEffortButtons() {
    const seg = document.getElementById("ai-effort-seg");
    if (!seg) return;
    const llm = state.config.llm_evaluator;
    seg.querySelectorAll(".seg-btn").forEach((b) => {
      b.onclick = () => {
        if (llm.thinking_level === b.dataset.effort) return;
        llm.thinking_level = b.dataset.effort;
        state.preferredThinkingLevel = llm.thinking_level;
        seg.querySelectorAll(".seg-btn").forEach((btn) => {
          btn.classList.toggle("active", btn === b);
        });
        syncDirtyState();
      };
    });
  }

  function updateAiEffortSection() {
    if (state.page !== "ai") return;
    const llm = state.config.llm_evaluator;
    const ef = state.effortInfo;
    const seg = document.getElementById("ai-effort-seg");
    if (seg) {
      seg.innerHTML = ef.effort_levels && ef.effort_levels.length
        ? ef.effort_levels.map((lvl) => `
            <button class="seg-btn ${llm.thinking_level === lvl ? "active" : ""}" data-effort="${esc(lvl)}">${esc(lvl)}</button>
          `).join("")
        : `<div class="seg-empty">当前模型未声明支持 reasoning_effort（请求时自动省略）</div>`;
      bindAiEffortButtons();
    }
    const srcEl = document.getElementById("ai-effort-source");
    if (srcEl) srcEl.textContent = `来源：${sourceLabel(ef.source)}`;
    const tempHint = document.getElementById("ai-temp-hint");
    if (tempHint) {
      tempHint.textContent = ef.supports_temperature === false
        ? "该模型在能力目录中标记为不支持 temperature，若服务端拒绝将自动忽略。"
        : "代码审计建议 0.0 - 0.2 以保持输出稳定；部分推理模型开启思考时会忽略此参数。";
    }
  }

  function updateAiCatalogMeta() {
    if (state.page !== "ai") return;
    const cat = state.catalog;
    const metaEl = document.getElementById("ai-model-meta");
    if (metaEl) {
      metaEl.textContent = state.fetchingModels
        ? "正在查询可用模型…"
        : `已同步 ${cat.models.length} 个模型 · ${sourceLabel(cat.source)}${cat.is_fresh ? "（缓存）" : ""}`;
    }
    const btn = document.getElementById("ai-refresh-models");
    if (btn) {
      btn.disabled = state.fetchingModels;
      const ic = btn.querySelector("span");
      if (ic) ic.classList.toggle("spin", state.fetchingModels);
    }
  }

  async function refreshModels(forceRefresh = false, silent = false, cacheOnly = false, isBackgroundInit = false) {
    if (state.fetchingModels) return;
    state.fetchingModels = true;
    if (state.page === "ai") updateAiCatalogMeta();

    const llm = state.config.llm_evaluator;
    try {
      const res = await api("/api/models/catalog", {
        body: {
          api_base: llm.api_base,
          api_key: llm.api_key,
          current_model: llm.model,
          force_refresh: forceRefresh,
          cache_only: cacheOnly,
        },
      });
      if (res.ok && res.data.catalog) {
        state.catalog = res.data.catalog;
        const wasDirty = state.dirty;
        await syncEffortForModel(llm.model);
        if (isBackgroundInit && !wasDirty) {
          if (llm.thinking_level) state.preferredThinkingLevel = llm.thinking_level;
          captureSavedSnapshot();
        } else {
          syncDirtyState();
        }
        if (!silent) {
          if (state.catalog.source !== "fallback") {
            toast(`已同步 ${state.catalog.models.length} 个模型（${sourceLabel(state.catalog.source)}）`, "success");
          } else {
            toast("在线同步失败，已回退本地默认模型列表", "warning");
          }
        }
      }
    } finally {
      state.fetchingModels = false;
      if (state.page === "ai") {
        updateAiCatalogMeta();
        updateAiEffortSection();
      } else if (MODE === "wizard") {
        renderStage();
      }
    }
  }

  async function refreshLogs() {
    const res = await api("/api/logs");
    if (res.ok) {
      state.logs = res.data;
      if (state.page === "system") renderLogLinesOnly();
    }
  }

  async function refreshReports() {
    const res = await api("/api/reports");
    if (res.ok) {
      state.reports = res.data.reports || [];
      if (state.page === "overview" || state.page === "notif") renderStage();
    }
  }

  function buildWatchSyncBadge(active) {
    if (!active) return `<span class="badge badge-muted">等待首次同步</span>`;
    const st = state.watchStates[active.id] || {};
    const boundPath = active.path || st.path || "";
    if (st.error) {
      return `<span class="badge badge-medium">上次连接失败 · 将自动重试</span>`;
    }
    if (boundPath && typeof st.local === "number" && typeof st.revision === "number") {
      if (st.local >= st.revision) {
        const tip = st.local > st.revision
          ? `工作副本 BASE r${st.local}，已同步至该项目最新提交 r${st.revision}`
          : `本地工作副本已与远端最新提交 r${st.revision} 保持一致`;
        return `<span class="badge badge-none mono" title="${esc(tip)}">已同步 · 本地 r${st.revision} / 远端 r${st.revision}</span>`;
      }
      const tip = `本地工作副本 BASE r${st.local}，远端有未拉取的新提交至 r${st.revision}`;
      return `<span class="badge badge-medium mono" title="${esc(tip)}">有未拉取 · 本地 r${st.local} / 远端 r${st.revision}</span>`;
    }
    if (typeof st.revision === "number") {
      return `<span class="badge badge-info mono">远端已检查至 r${st.revision}</span>`;
    }
    return `<span class="badge badge-muted">等待首次同步</span>`;
  }

  function updateWatchSyncBadgeLive() {
    if (state.page !== "watch") return;
    const el = document.getElementById("w-sync-badge");
    if (!el) return;
    const rules = state.config?.commit_watches || [];
    const active = rules[state.selectedWatch] || null;
    el.innerHTML = buildWatchSyncBadge(active);
  }

  async function pollStatus() {
    try {
      const res = await api("/api/status");
      if (res.ok) {
        state.status = res.data.status;
        state.watchStates = res.data.watch_states || {};
        state.repos = res.data.repos || [];
        renderServiceCard();
        renderNav();
        updateWatchSyncBadgeLive();
      }
    } catch {}
  }

  // ==================== Stage Render Router ====================
  function renderStage(animate = false) {
    if (MODE === "wizard") {
      renderWizard();
      return;
    }
    const stage = document.getElementById("stage");
    const prevScroll = animate ? 0 : stage.scrollTop;
    const renderers = {
      overview: renderOverview,
      ai: renderAI,
      watch: renderWatch,
      svn: renderSvn,
      rules: renderRules,
      notif: renderNotif,
      system: renderSystem,
    };
    const fn = renderers[state.page] || renderOverview;
    stage.innerHTML = `<div class="page-wrap${animate ? " page-enter" : ""}">${fn()}</div>`;
    stage.scrollTop = prevScroll;
    bindPageEvents();
  }

  // ==================== Page 1: Overview ====================
  function renderOverview() {
    const s = state.status || {};
    const llm = state.config.llm_evaluator || {};
    const watches = state.config.commit_watches || [];
    const enabledWatches = watches.filter((w) => w.enabled).length;
    const highCount = state.reports.filter((r) => r.level === "HIGH").length;
    const defaultRepo = state.auditRepo || (state.repos[0]?.path || "");

    return `
      <div class="page-header">
        <div>
          <h1 class="page-title">概览工作台</h1>
          <div class="page-sub">实时掌握 SVN 代码监控状态、AI 引擎配置与最近风险审计记录</div>
        </div>
        <button class="btn btn-secondary" id="ov-run-diag">
          ${ICONS.check}<span>运行安装自检</span>
        </button>
      </div>

      <div class="kpi-grid">
        <div class="kpi-card" data-jump="svn">
          <div class="kpi-label"><span>监控仓库</span>${ICONS.svn}</div>
          <div class="kpi-val">${s.repo_count ?? state.repos.length}</div>
          <div class="kpi-foot">每 ${state.config.svn.poll_interval_seconds}s 服务端轮询</div>
        </div>
        <div class="kpi-card" data-jump="watch">
          <div class="kpi-label"><span>提交提醒</span>${ICONS.watch}</div>
          <div class="kpi-val">${enabledWatches} <span style="font-size:13px;color:var(--text-3);font-weight:500">/ ${watches.length}</span></div>
          <div class="kpi-foot">${enabledWatches ? "只读监听远端新提交" : "点击添加关注仓库"}</div>
        </div>
        <div class="kpi-card" data-jump="ai">
          <div class="kpi-label"><span>AI 推理模型</span>${ICONS.ai}</div>
          <div class="kpi-val sm mono">${esc(llm.model || "未配置")}</div>
          <div class="kpi-foot">${llm.enabled && llm.api_key ? `effort: ${llm.thinking_level || "default"}` : "AI 审计未启用"}</div>
        </div>
        <div class="kpi-card" data-jump="notif">
          <div class="kpi-label"><span>历史报告</span>${ICONS.notif}</div>
          <div class="kpi-val">${state.reports.length}</div>
          <div class="kpi-foot">${highCount ? `${highCount} 份高风险预警` : "近期无高风险项"}</div>
        </div>
      </div>

      <!-- Quick Manual Audit Card -->
      <div class="card">
        <div class="card-hd">
          <div>
            <div class="card-title">${ICONS.zap}<span>快速主动代码审查</span></div>
            <div class="card-sub">手动对本地工作副本发起全项目广告专项审计或增量改动检查</div>
          </div>
        </div>
        <div class="grid-2" style="margin-bottom:12px;">
          <div class="field" style="margin:0">
            <div class="field-label">目标工作副本</div>
            <div class="input-row">
              <select class="select mono" id="ov-audit-repo">
                ${state.repos.map((r) => `<option value="${esc(r.path)}" ${r.path === defaultRepo ? "selected" : ""}>${esc(r.name)}</option>`).join("")}
                ${!state.repos.length || (defaultRepo && !state.repos.some((r) => r.path === defaultRepo))
                  ? `<option value="${esc(defaultRepo)}" selected>${esc(defaultRepo || "请选择本地目录…")}</option>` : ""}
              </select>
              <button class="btn btn-secondary" id="ov-pick-repo" title="浏览其他本地目录">${ICONS.folder}</button>
            </div>
          </div>
          <div class="field" style="margin:0">
            <div class="field-label">审查模式</div>
            <div class="segmented" id="ov-audit-mode">
              <button class="seg-btn ${state.auditMode === "full_ad" ? "active" : ""}" data-val="full_ad">全项目广告专项</button>
              <button class="seg-btn ${state.auditMode === "diff" ? "active" : ""}" data-val="diff">本地最新改动</button>
            </div>
          </div>
        </div>
        <div style="display:flex;justify-content:flex-end;">
          <button class="btn btn-primary" id="ov-start-audit">${ICONS.play}<span>立即启动审查</span></button>
        </div>
      </div>

      <!-- Recent Audit Reports -->
      <div class="card">
        <div class="card-hd">
          <div>
            <div class="card-title">${ICONS.notif}<span>最近审计报告</span></div>
            <div class="card-sub">点击任意记录立即在浏览器中打开高清 HTML 报告</div>
          </div>
          <button class="btn btn-sm btn-ghost" id="ov-open-reports-dir">${ICONS.external}<span>打开目录</span></button>
        </div>
        ${state.reports.length ? `
          <div class="report-list">
            ${state.reports.slice(0, 6).map((r) => `
              <div class="report-row" data-open-report="${esc(r.path)}">
                ${levelBadge(r.level)}
                <div class="report-main">
                  <div class="report-repo">${esc(r.repo)}</div>
                  <div class="report-meta mono">${r.revision ? `r${r.revision}` : "主动审查"} · ${r.size_kb} KB · ${relTime(r.mtime)}</div>
                </div>
                <span style="color:var(--text-3);">${ICONS.external}</span>
              </div>
            `).join("")}
          </div>
        ` : `<div class="empty-state"><h3>暂无审计报告</h3><p>检测到风险提交或手动执行代码审查后，报告将显示在这里。</p></div>`}
      </div>
    `;
  }

  // ==================== Page 2: AI Engine ====================
  function renderAI() {
    const llm = state.config.llm_evaluator;
    const cat = state.catalog;
    const ef = state.effortInfo;
    const curBase = (llm.api_base || "https://api.deepseek.com").replace(/\/+$/, "");

    return `
      <div class="page-header">
        <div>
          <h1 class="page-title">AI 审计引擎</h1>
          <div class="page-sub">兼容 DeepSeek 与标准 OpenAI 接口，自动发现服务商可用模型及 Reasoning Effort 能力</div>
        </div>
      </div>

      <div class="card">
        <div class="setting-row">
          <div>
            <div class="setting-title">启用 AI 自动风险审计</div>
            <div class="setting-desc">提交进入队列后自动发送代码 Diff 至模型推演并判定风险等级</div>
          </div>
          <label class="switch">
            <input type="checkbox" id="ai-enabled" ${llm.enabled ? "checked" : ""} />
            <span class="switch-track"></span>
          </label>
        </div>
      </div>

      <div class="card">
        <div class="card-hd">
          <div>
            <div class="card-title">服务商与凭证</div>
            <div class="card-sub">支持快捷切换主流服务商或自定义兼容网关地址</div>
          </div>
        </div>

        <div class="field">
          <div class="field-label">常用服务商预设</div>
          <div class="chip-row" id="ai-presets">
            ${PROVIDER_PRESETS.map((p) => `
              <button class="chip clickable ${curBase.toLowerCase() === p.url.toLowerCase() ? "selected" : ""}" data-preset="${esc(p.url)}">
                ${esc(p.name)}
              </button>
            `).join("")}
          </div>
        </div>

        <div class="grid-2">
          <div class="field">
            <div class="field-label">API Base URL</div>
            <input id="ai-base" class="input mono" value="${esc(llm.api_base || "")}" placeholder="https://api.deepseek.com" />
          </div>
          <div class="field">
            <div class="field-label">API Key</div>
            <div class="input-row">
              <input id="ai-key" type="${state.showApiKey ? "text" : "password"}" class="input mono" value="${esc(llm.api_key || "")}" placeholder="sk-..." />
              <button class="btn btn-secondary" id="ai-toggle-key" title="显示 / 隐藏">${ICONS.eye}</button>
            </div>
          </div>
        </div>

        <div class="field" style="margin-top:4px;">
          <div class="field-label">
            <span>推理模型</span>
            <span id="ai-model-meta" style="font-size:11.5px;font-weight:500;color:var(--text-3);">
              ${state.fetchingModels ? "正在查询可用模型…" : `已同步 ${cat.models.length} 个模型 · ${sourceLabel(cat.source)}${cat.is_fresh ? "（缓存）" : ""}`}
            </span>
          </div>
          <div class="input-row">
            <div class="combo-wrap">
              <input id="ai-model" class="input mono" value="${esc(llm.model || "")}" placeholder="输入或选择模型 ID，如 deepseek-flash" autocomplete="off" />
              <div class="combo-menu hidden" id="ai-model-menu" tabindex="-1"></div>
            </div>
            <button class="btn btn-secondary" id="ai-refresh-models" ${state.fetchingModels ? "disabled" : ""}>
              <span class="${state.fetchingModels ? "spin" : ""}" style="display:inline-flex">${ICONS.refresh}</span>
              <span>同步模型</span>
            </button>
          </div>
        </div>

        <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding-top:12px;border-top:1px solid var(--border);">
          <div style="font-size:12.5px;color:${
            !state.apiTestResult ? "var(--text-3)" : state.apiTestResult.success ? "var(--accent-text)" : "var(--rose-text)"
          };">
            ${
              state.testingApi
                ? "正在发送探针请求校验连通性…"
                : state.apiTestResult
                  ? (state.apiTestResult.success
                      ? `● 连通正常 · ${state.apiTestResult.latency_ms} ms · ${esc(state.apiTestResult.model)}`
                      : `● 连接失败 (${state.apiTestResult.latency_ms} ms)：${esc(String(state.apiTestResult.error || "").slice(0, 72))}`)
                  : "点击右侧按钮测试当前密钥、模型与思考强度的实际连通性"
            }
          </div>
          <button class="btn btn-accent-soft" id="ai-test-btn" ${state.testingApi ? "disabled" : ""}>
            ${ICONS.zap}<span>${state.testingApi ? "测试中…" : "测试连通性"}</span>
          </button>
        </div>
      </div>

      <div class="card">
        <div class="card-hd">
          <div>
            <div class="card-title">推理深度与上下文</div>
            <div class="card-sub">选项根据所选模型能力动态调整，请求不被服务端支持时自动降级兼容</div>
          </div>
        </div>

        <div class="field">
          <div class="field-label">
            <span>思考强度（Reasoning Effort）</span>
            <span id="ai-effort-source" style="font-size:11.5px;font-weight:500;color:var(--text-3);">来源：${sourceLabel(ef.source)}</span>
          </div>
          <div class="segmented" id="ai-effort-seg">
            ${ef.effort_levels && ef.effort_levels.length
              ? ef.effort_levels.map((lvl) => `
                  <button class="seg-btn ${llm.thinking_level === lvl ? "active" : ""}" data-effort="${esc(lvl)}">${esc(lvl)}</button>
                `).join("")
              : `<div class="seg-empty">当前模型未声明支持 reasoning_effort（请求时自动省略）</div>`}
          </div>
        </div>

        <div class="grid-2">
          <div class="field">
            <div class="field-label">采样温度 Temperature（0.0 - 2.0）</div>
            <input id="ai-temp" type="number" step="0.1" min="0" max="2" class="input mono" value="${esc(llm.temperature ?? 0.1)}" />
            <div class="field-hint" id="ai-temp-hint">
              ${ef.supports_temperature === false
                ? "该模型在能力目录中标记为不支持 temperature，若服务端拒绝将自动忽略。"
                : "代码审计建议 0.0 - 0.2 以保持输出稳定；部分推理模型开启思考时会忽略此参数。"}
            </div>
          </div>
          <div class="field">
            <div class="field-label">请求超时（秒）</div>
            <input id="ai-timeout" type="number" min="10" max="600" class="input mono" value="${esc(llm.request_timeout ?? 120)}" />
            <div class="field-hint">深度推演（high / max）通常耗时 15 - 60 秒，建议保留 ≥ 90 秒。</div>
          </div>
        </div>

        <div class="setting-row" style="margin-top:8px;padding-top:14px;border-top:1px solid var(--border);">
          <div>
            <div class="setting-title">主动审查提取广告核心代码切片</div>
            <div class="setting-desc">手动发起全项目审计时自动提取高信噪比广告与计费上下文</div>
          </div>
          <label class="switch">
            <input type="checkbox" id="ai-full-ctx" ${llm.full_context_audit ? "checked" : ""} />
            <span class="switch-track"></span>
          </label>
        </div>
      </div>
    `;
  }

  // ==================== Page 3: Commit Watch ====================
  function renderWatch() {
    const rules = state.config.commit_watches || [];
    const enabledCount = rules.filter((r) => r.enabled).length;
    if (state.selectedWatch >= rules.length) state.selectedWatch = Math.max(0, rules.length - 1);
    const active = rules[state.selectedWatch] || null;
    const st = active ? (state.watchStates[active.id] || {}) : {};
    const boundPath = active ? (active.path || st.path || "") : "";
    const syncBadge = buildWatchSyncBadge(active);

    return `
      <div class="page-header">
        <div>
          <h1 class="page-title">提交提醒</h1>
          <div class="page-sub">只读订阅远端 SVN 提交日志，绑定工作副本后仅提醒本地尚未更新的提交</div>
        </div>
        ${rules.length ? `<span class="badge ${enabledCount ? "badge-none" : "badge-muted"}">已启用 ${enabledCount} / ${rules.length} 个订阅</span>` : ""}
      </div>

      <div class="watch-grid">
        <div class="watch-list-card">
          <button class="btn btn-primary btn-block" id="w-add-folder">${ICONS.plus}<span>选择工作副本</span></button>
          <button class="btn btn-secondary btn-sm btn-block" id="w-add-url">粘贴 SVN 地址</button>
          <div class="watch-items">
            ${rules.length ? rules.map((r, idx) => `
              <button class="watch-item ${idx === state.selectedWatch ? "active" : ""}" data-widx="${idx}">
                <span class="watch-dot ${r.enabled ? "on" : ""}"></span>
                <span class="watch-name">${esc(watchShortLabel(r.url))}</span>
              </button>
            `).join("") : `<div class="empty-state" style="padding:28px 8px;"><p>尚未添加订阅仓库</p></div>`}
          </div>
          ${active ? `<button class="btn btn-danger-soft btn-sm btn-block" id="w-remove">移除所选仓库</button>` : ""}
        </div>

        <div class="card" style="margin:0;min-height:440px;">
          ${active ? `
            <div class="card-hd">
              <div>
                <div class="card-title">${esc(watchShortLabel(active.url))}</div>
                <div class="card-sub" id="w-sync-badge" style="margin-top:4px;">${syncBadge}</div>
              </div>
              <div style="display:flex;align-items:center;gap:9px;">
                <span style="font-size:12px;color:var(--text-2);">${active.enabled ? "已启用" : "已暂停"}</span>
                <label class="switch">
                  <input type="checkbox" id="w-enabled" ${active.enabled ? "checked" : ""} />
                  <span class="switch-track"></span>
                </label>
              </div>
            </div>

            <div class="field">
              <div class="field-label">远端 SVN 地址</div>
              <input class="input mono" value="${esc(active.url)}" readonly />
              <div class="field-hint">
                ${boundPath ? `已绑定本地工作副本：${esc(boundPath)}` : "当前仅监听远端地址 · 点击左侧「选择工作副本」可自动绑定同一地址并追踪本地版本"}
              </div>
            </div>

            <div class="field">
              <div class="field-label">提醒过滤方式</div>
              <div class="segmented" id="w-mode">
                <button class="seg-btn ${active.mode === "include" ? "active" : ""}" data-val="include">只提醒这些人</button>
                <button class="seg-btn ${active.mode === "exclude" ? "active" : ""}" data-val="exclude">排除这些人</button>
              </div>
            </div>

            <div class="field">
              <div class="field-label">
                <span>目标提交者（忽略大小写）</span>
                <span style="font-size:11.5px;font-weight:500;color:var(--text-3);">
                  ${active.authors.length ? `${active.mode === "include" ? "关注" : "排除"} ${active.authors.length} 人` : "请至少添加 1 位成员"}
                </span>
              </div>
              <div class="input-row" style="margin-bottom:8px;">
                <input id="w-author-input" class="input mono" placeholder="输入 SVN 用户名后按回车添加（支持逗号分隔）" />
                <button class="btn btn-secondary" id="w-author-add">添加</button>
              </div>
              <div class="chip-row" id="w-author-chips">
                ${active.authors.map((a) => `
                  <span class="chip selected mono">${esc(a)}<button class="chip-x" data-del-author="${esc(a)}">×</button></span>
                `).join("")}
              </div>
            </div>

            <div class="field" style="padding-top:12px;border-top:1px solid var(--border);">
              <div class="field-label">
                <span>近期提交者快捷点选</span>
                <button class="btn btn-sm btn-accent-soft" id="w-load-recent" ${state.watchLoading ? "disabled" : ""}>
                  <span class="${state.watchLoading ? "spin" : ""}" style="display:inline-flex">${ICONS.refresh}</span>
                  <span>${state.watchLoading ? "读取中…" : "读取近期提交者"}</span>
                </button>
              </div>
              <div class="chip-row" style="margin-top:8px;">
                ${state.recentWatchAuthors.length
                  ? state.recentWatchAuthors.map((name) => {
                      const chosen = active.authors.some((a) => a.toLowerCase() === name.toLowerCase());
                      return `<button class="chip clickable mono ${chosen ? "selected" : ""}" data-toggle-recent="${esc(name)}">${chosen ? "✓ " : "+ "}${esc(name)}</button>`;
                    }).join("")
                  : `<span style="font-size:12px;color:var(--text-3);">点击右上角按钮从远端日志提取近期活跃成员，一键加入或移出名单。</span>`}
              </div>
            </div>
          ` : `
            <div class="empty-state" style="padding:110px 24px;">
              <h3>选择一个想关注的 SVN 仓库</h3>
              <p>从左侧添加本地工作副本或远端分支地址，桌面常驻卡片会在有未拉取新提交时提醒你。</p>
            </div>
          `}
        </div>
      </div>
    `;
  }

  // ==================== Page 4: SVN Repositories ====================
  function renderSvn() {
    const svn = state.config.svn;
    const af = state.config.author_filter || { enabled: false, target_authors: [] };

    return `
      <div class="page-header">
        <div>
          <h1 class="page-title">审计仓库</h1>
          <div class="page-sub">管理递归扫描根目录、显式工作副本、排除规则与 AI 审计提交者过滤</div>
        </div>
        <button class="btn btn-secondary" id="svn-toggle-preview">
          ${ICONS.folder}<span>已发现 ${state.repos.length} 个工作副本</span>
        </button>
      </div>

      ${state.showReposPreview ? `
        <div class="card">
          <div class="card-hd">
            <div class="card-title">当前活跃工作副本清单 (${state.repos.length})</div>
            <button class="btn btn-sm btn-ghost" id="svn-close-preview">收起</button>
          </div>
          <div class="path-list" style="max-height:190px;overflow-y:auto;">
            ${state.repos.map((r) => `
              <div class="path-item mono">
                <span class="path-text">${esc(r.path)}</span>
                <span class="badge badge-muted">r${r.revision ?? "-"}</span>
              </div>
            `).join("") || `<div class="field-hint">暂无已记录工作副本</div>`}
          </div>
        </div>
      ` : ""}

      <div class="card">
        <div class="card-hd">
          <div>
            <div class="card-title">递归扫描根目录</div>
            <div class="card-sub">自动发现目录下的所有 .svn 工作副本</div>
          </div>
          <button class="btn btn-sm btn-accent-soft" id="svn-add-root">${ICONS.plus}<span>浏览添加</span></button>
        </div>
        <div class="path-list">
          ${svn.scan_root_dirs.length
            ? svn.scan_root_dirs.map((p, i) => `
                <div class="path-item mono">
                  <span class="path-text">${esc(p)}</span>
                  <button class="chip-x" data-del-root="${i}">×</button>
                </div>
              `).join("")
            : `<div class="field-hint">尚未配置递归根目录</div>`}
        </div>
      </div>

      <div class="card">
        <div class="card-hd">
          <div>
            <div class="card-title">显式工作副本目录</div>
            <div class="card-sub">单独指定需要纳入审计的工作副本根目录（可选）</div>
          </div>
          <button class="btn btn-sm btn-accent-soft" id="svn-add-explicit">${ICONS.plus}<span>浏览添加</span></button>
        </div>
        <div class="path-list">
          ${svn.explicit_working_copy_paths.length
            ? svn.explicit_working_copy_paths.map((p, i) => `
                <div class="path-item mono">
                  <span class="path-text">${esc(p)}</span>
                  <button class="chip-x" data-del-explicit="${i}">×</button>
                </div>
              `).join("")
            : `<div class="field-hint">未单独指定显式工作副本</div>`}
        </div>
      </div>

      <div class="card">
        <div class="card-hd">
          <div>
            <div class="card-title">排除路径模式</div>
            <div class="card-sub">支持通配符（如 *build*）与正则表达式，匹配目录将跳过扫描</div>
          </div>
        </div>
        <div class="input-row" style="margin-bottom:10px;">
          <input id="svn-exc-input" class="input mono" placeholder="输入排除模式后按回车，如 *Demo*" />
          <button class="btn btn-secondary" id="svn-exc-add">添加</button>
        </div>
        <div class="chip-row">
          ${svn.exclude_patterns.map((pat, i) => `
            <span class="chip mono">${esc(pat)}<button class="chip-x" data-del-exc="${i}">×</button></span>
          `).join("")}
        </div>
      </div>

      <div class="card">
        <div class="card-hd"><div class="card-title">轮询与客户端参数</div></div>
        <div class="grid-3">
          <div class="field">
            <div class="field-label">轮询间隔（秒）</div>
            <input id="svn-interval" type="number" min="3" class="input mono" value="${esc(svn.poll_interval_seconds)}" />
          </div>
          <div class="field">
            <div class="field-label">最大扫描深度</div>
            <input id="svn-depth" type="number" min="1" max="10" class="input mono" value="${esc(svn.scan_max_depth)}" />
          </div>
          <div class="field">
            <div class="field-label">SVN 可执行程序</div>
            <input id="svn-bin" class="input mono" value="${esc(svn.svn_binary || "svn")}" />
          </div>
        </div>
      </div>

      <div class="card">
        <div class="setting-row" style="margin-bottom:12px;">
          <div>
            <div class="setting-title">仅审计指定作者的提交</div>
            <div class="setting-desc">开启后仅对以下名单成员的代码提交执行 AI 审计，不影响「提交提醒」</div>
          </div>
          <label class="switch">
            <input type="checkbox" id="af-enabled" ${af.enabled ? "checked" : ""} />
            <span class="switch-track"></span>
          </label>
        </div>
        <div class="input-row" style="margin-bottom:10px;">
          <input id="af-input" class="input mono" placeholder="输入 SVN 用户名后按回车添加" />
          <button class="btn btn-secondary" id="af-add">添加</button>
          <button class="btn btn-accent-soft" id="af-detect">自动探测作者</button>
        </div>
        <div class="chip-row">
          ${(af.target_authors || []).map((a) => `
            <span class="chip selected mono">${esc(a)}<button class="chip-x" data-del-af="${esc(a)}">×</button></span>
          `).join("") || `<span class="field-hint">当前名单为空</span>`}
        </div>
      </div>
    `;
  }

  // ==================== Page 5: Audit Rules ====================
  function renderRules() {
    const patterns = state.config.rules.sensitive_path_patterns || [];
    const lines = (state.rulesMd || "").split(/\r?\n/).length;

    return `
      <div class="page-header">
        <div>
          <h1 class="page-title">审计规则</h1>
          <div class="page-sub">编辑 AI 自然语言业务规范（ai_rules.md）与敏感文件路径正则</div>
        </div>
        <button class="btn btn-secondary" id="rules-restore">恢复默认规则</button>
      </div>

      <div class="card">
        <div class="card-hd">
          <div>
            <div class="card-title">自然语言审计规范 · ai_rules.md</div>
            <div class="card-sub">每次 AI 代码审计均会加载以下规则作为核心判定标准</div>
          </div>
          <span class="badge badge-muted mono">${lines} 行</span>
        </div>
        <textarea id="rules-editor" class="textarea mono" style="min-height:310px;">${esc(state.rulesMd)}</textarea>
      </div>

      <div class="card">
        <div class="card-hd">
          <div>
            <div class="card-title">敏感路径正则</div>
            <div class="card-sub">命中以下正则的变更文件会在评估阶段自动标注为敏感路径变更</div>
          </div>
        </div>
        <div class="input-row" style="margin-bottom:10px;">
          <input id="rules-pat-input" class="input mono" placeholder="例如 .*ad.* 或 .*AndroidManifest\\.xml" />
          <button class="btn btn-secondary" id="rules-pat-add">添加</button>
        </div>
        <div class="chip-row">
          ${patterns.map((p, i) => `
            <span class="chip mono">${esc(p)}<button class="chip-x" data-del-pat="${i}">×</button></span>
          `).join("")}
        </div>
      </div>
    `;
  }

  // ==================== Page 6: Notifications & Reports ====================
  function renderNotif() {
    const n = state.config.notifications;
    const rep = state.config.reports;
    const filtered = state.reports.filter((r) => {
      if (state.reportFilter !== "ALL" && r.level !== state.reportFilter) return false;
      if (state.reportQuery && !r.filename.toLowerCase().includes(state.reportQuery.toLowerCase())) return false;
      return true;
    });

    return `
      <div class="page-header">
        <div>
          <h1 class="page-title">通知与报告</h1>
          <div class="page-sub">管理 Windows 桌面通知行为、报告输出目录与历史 HTML 审计档案</div>
        </div>
      </div>

      <div class="card">
        <div class="card-hd"><div class="card-title">桌面提醒偏好</div></div>
        <div class="setting-row">
          <div>
            <div class="setting-title">启用桌面通知与提交提醒卡片</div>
            <div class="setting-desc">通过 SVN Risk Guard 官方标识发送系统通知并展示右下角常驻提交卡片</div>
          </div>
          <label class="switch"><input type="checkbox" id="n-toast" ${n.toast_enabled ? "checked" : ""} /><span class="switch-track"></span></label>
        </div>
        <div class="setting-row">
          <div>
            <div class="setting-title">通知提示音</div>
            <div class="setting-desc">弹出高风险预警或首次新提交卡片时播放系统提示音</div>
          </div>
          <label class="switch"><input type="checkbox" id="n-sound" ${n.play_sound ? "checked" : ""} /><span class="switch-track"></span></label>
        </div>
        <div class="setting-row">
          <div>
            <div class="setting-title">自动打开高风险 HTML 报告</div>
            <div class="setting-desc">及时发现 HIGH 风险或手动审查完成后自动使用默认浏览器打开报告</div>
          </div>
          <label class="switch"><input type="checkbox" id="n-auto-open" ${n.auto_open_report_browser ? "checked" : ""} /><span class="switch-track"></span></label>
        </div>
        <div class="setting-row">
          <div>
            <div class="setting-title">仅高风险时推送 AI 预警</div>
            <div class="setting-desc">中低风险自动审计仅保留本地报告不打扰桌面，不影响「提交提醒」</div>
          </div>
          <label class="switch"><input type="checkbox" id="n-only-high" ${n.only_high_risk ? "checked" : ""} /><span class="switch-track"></span></label>
        </div>
      </div>

      <div class="card">
        <div class="card-hd">
          <div>
            <div class="card-title">HTML 历史审计报告</div>
            <div class="card-sub">配置输出路径并快速检索、打开过往审计报告</div>
          </div>
          <button class="btn btn-sm btn-accent-soft" id="n-open-dir">${ICONS.external}<span>打开目录</span></button>
        </div>

        <div class="input-row" style="margin-bottom:14px;">
          <input id="n-rep-dir" class="input mono" value="${esc(rep.output_dir || "reports")}" />
          <button class="btn btn-secondary" id="n-browse-dir">${ICONS.folder}<span>浏览</span></button>
        </div>

        <div class="input-row" style="margin-bottom:12px;">
          <input id="n-rep-search" class="input" placeholder="按仓库名或版本号搜索报告…" value="${esc(state.reportQuery)}" />
          <div class="chip-row" style="flex-wrap:nowrap;">
            ${["ALL", "HIGH", "MEDIUM", "NONE"].map((lv) => `
              <button class="chip clickable ${state.reportFilter === lv ? "selected" : ""}" data-rf="${lv}">${lv === "ALL" ? "全部" : lv}</button>
            `).join("")}
          </div>
        </div>

        <div class="report-list" style="max-height:300px;overflow-y:auto;">
          ${filtered.length ? filtered.map((r) => `
            <div class="report-row" data-open-report="${esc(r.path)}">
              ${levelBadge(r.level)}
              <div class="report-main">
                <div class="report-repo">${esc(r.repo)}</div>
                <div class="report-meta mono">${r.revision ? `r${r.revision}` : "主动审查"} · ${r.size_kb} KB · ${relTime(r.mtime)}</div>
              </div>
              <span style="color:var(--text-3);">${ICONS.external}</span>
            </div>
          `).join("") : `<div class="empty-state" style="padding:26px;"><p>未找到匹配的报告文件</p></div>`}
        </div>
      </div>
    `;
  }

  // ==================== Page 7: System & Ops ====================
  function renderSystem() {
    const s = state.status || {};
    const upd = state.config.updates || { github_repo: "", auto_check: true, download_proxy: "" };
    const uinfo = state.updateInfo;
    const uprog = state.updateProgress;
    const dlActive = uprog && (uprog.active || uprog.phase === "downloading" || uprog.phase === "verifying" || uprog.phase === "applying");

    return `
      <div class="page-header">
        <div>
          <h1 class="page-title">系统与运维</h1>
          <div class="page-sub">管理 Windows 集成项、GitHub 在线自动升级、环境自检与实时运行日志</div>
        </div>
      </div>

      <div class="card">
        <div class="card-hd">
          <div>
            <div class="card-title">版本与在线自动升级</div>
            <div class="card-sub">当前版本 v${esc(VERSION)} · 托管至 GitHub Releases 即可免费在线检查、SHA-256 校验并零碎片升级</div>
          </div>
          <div style="display:flex;gap:8px;">
            <button class="btn btn-secondary" id="sys-upgrade-zip" ${dlActive ? "disabled" : ""}>导入本地 ZIP</button>
            <button class="btn btn-primary" id="sys-check-update" ${state.checkingUpdate || dlActive ? "disabled" : ""}>
              <span class="${state.checkingUpdate ? "spin" : ""}" style="display:inline-flex">${ICONS.refresh}</span>
              <span>${state.checkingUpdate ? "检查中…" : "检查更新"}</span>
            </button>
          </div>
        </div>

        <div class="grid-2" style="margin-bottom:10px;">
          <div class="field" style="margin:0;">
            <div class="field-label">GitHub 仓库（owner/repo 或完整 URL）</div>
            <input id="upd-repo" class="input mono" value="${esc(upd.github_repo || "")}" placeholder="例如 yourname/svn-risk-guard" />
          </div>
          <div class="field" style="margin:0;">
            <div class="field-label">下载加速前缀（可选，留空直连 GitHub）</div>
            <input id="upd-proxy" class="input mono" value="${esc(upd.download_proxy || "")}" placeholder="例如 https://ghfast.top/" />
          </div>
        </div>

        <div class="setting-row" style="padding-bottom:0;">
          <div>
            <div class="setting-title">启动控制中心时自动检查 GitHub 新版本</div>
            <div class="setting-desc">检测到新版后在顶栏显示提醒胶囊，点击即可一键下载并升级</div>
          </div>
          <label class="switch"><input type="checkbox" id="upd-auto" ${upd.auto_check !== false ? "checked" : ""} /><span class="switch-track"></span></label>
        </div>

        ${uinfo && uinfo.ok && uinfo.has_update ? `
          <div class="update-banner">
            <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;">
              <div>
                <div style="font-weight:700;color:var(--accent-text);font-size:13.5px;">
                  发现新版本 v${esc(uinfo.latest_version)}
                  <span style="font-weight:500;color:var(--text-2);font-size:12px;margin-left:6px;">
                    (${uinfo.zip_size ? `${(uinfo.zip_size / 1024).toFixed(0)} KB` : "Windows ZIP"}${uinfo.sha256_url ? " · 含 SHA-256 校验" : ""})
                  </span>
                </div>
                <div style="font-size:12px;color:var(--text-2);margin-top:2px;">升级将保留所有配置与报告，自动清理过期文件并重启</div>
              </div>
              <button class="btn btn-primary" id="sys-download-update" ${dlActive ? "disabled" : ""}>
                ${ICONS.zap}<span>${dlActive ? "升级进行中…" : "立即下载并升级"}</span>
              </button>
            </div>
            ${uinfo.release_notes ? `<div class="update-notes">${esc(uinfo.release_notes)}</div>` : ""}
            ${uprog && uprog.phase !== "idle" ? `
              <div style="margin-top:10px;font-size:12px;color:${uprog.phase === "error" ? "var(--rose-text)" : "var(--text-1)"};">
                ${esc(uprog.message || "")}${uprog.phase === "downloading" && uprog.total_bytes ? ` (${uprog.percent}%)` : ""}
              </div>
              ${uprog.phase !== "error" ? `<div class="prog-track"><div class="prog-fill" style="width:${uprog.percent || 0}%"></div></div>` : ""}
            ` : ""}
          </div>
        ` : uinfo && uinfo.ok && !uinfo.has_update ? `
          <div class="field-hint" style="margin-top:10px;color:var(--accent-text);">
            ● 当前已是最新版本 v${esc(VERSION)}（GitHub 最新 Release：v${esc(uinfo.latest_version || VERSION)}）。
          </div>
        ` : uinfo && !uinfo.ok ? `
          <div class="field-hint" style="margin-top:10px;color:var(--amber-text);">
            ${esc(uinfo.error || "检查更新失败")}
          </div>
        ` : `<div class="field-hint" style="margin-top:10px;">填写公开 GitHub 仓库后点击「检查更新」，或直接将新版 .zip 拖拽到安装目录中的「一键升级.bat」。</div>`}
      </div>

      <div class="card">
        <div class="card-hd"><div class="card-title">Windows 系统集成</div></div>
        <div class="sys-grid">
          <div class="sys-tile">
            <div class="sys-tile-head">
              <div>
                <div class="setting-title">开机自动启动</div>
                <div class="setting-desc">随 Windows 登录静默运行守护服务</div>
              </div>
              <span class="badge ${s.autostart ? "badge-none" : "badge-muted"}">${s.autostart ? "已开启" : "未开启"}</span>
            </div>
            <div style="display:flex;justify-content:flex-end;">
              <label class="switch"><input type="checkbox" id="sys-autostart" ${s.autostart ? "checked" : ""} /><span class="switch-track"></span></label>
            </div>
          </div>

          <div class="sys-tile">
            <div class="sys-tile-head">
              <div>
                <div class="setting-title">桌面快捷方式</div>
                <div class="setting-desc">在桌面创建带新图标的快速入口</div>
              </div>
              <span class="badge ${s.desktop_shortcut ? "badge-none" : "badge-muted"}">${s.desktop_shortcut ? "已创建" : "未创建"}</span>
            </div>
            <div style="display:flex;justify-content:flex-end;gap:6px;">
              <button class="btn btn-sm btn-secondary" data-sys-act="desktop_add">创建</button>
              <button class="btn btn-sm btn-ghost" data-sys-act="desktop_remove">移除</button>
            </div>
          </div>

          <div class="sys-tile">
            <div class="sys-tile-head">
              <div>
                <div class="setting-title">开始菜单与通知标识</div>
                <div class="setting-desc">注册 AUMID 与报告点击唤起协议</div>
              </div>
              <span class="badge ${s.start_menu_shortcut ? "badge-none" : "badge-muted"}">${s.start_menu_shortcut ? "已注册" : "未注册"}</span>
            </div>
            <div style="display:flex;justify-content:flex-end;gap:6px;">
              <button class="btn btn-sm btn-secondary" data-sys-act="startmenu_add">注册</button>
              <button class="btn btn-sm btn-ghost" data-sys-act="startmenu_remove">移除</button>
            </div>
          </div>

          <div class="sys-tile">
            <div class="sys-tile-head">
              <div>
                <div class="setting-title">TortoiseSVN 提交后 Hook</div>
                <div class="setting-desc">TortoiseSVN 提交成功后即时入队审计</div>
              </div>
              <span class="badge ${s.tortoisesvn_hook ? "badge-none" : "badge-muted"}">${s.tortoisesvn_hook ? "已注册" : "未注册"}</span>
            </div>
            <div style="display:flex;justify-content:flex-end;gap:6px;">
              <button class="btn btn-sm btn-secondary" data-sys-act="hook_install">安装</button>
              <button class="btn btn-sm btn-ghost" data-sys-act="hook_uninstall">卸载</button>
            </div>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-hd">
          <div>
            <div class="card-title">环境健康自检</div>
            <div class="card-sub">验证版本一致性、SVN CLI、本地端到端提交入队与后台进程状态</div>
          </div>
          <button class="btn btn-sm btn-accent-soft" id="sys-run-diag" ${state.diagRunning ? "disabled" : ""}>
            <span class="${state.diagRunning ? "spin" : ""}" style="display:inline-flex">${ICONS.refresh}</span>
            <span>${state.diagRunning ? "自检中…" : "立即自检"}</span>
          </button>
        </div>
        ${state.diagChecks ? `
          <div class="diag-list">
            ${state.diagChecks.map((c) => {
              const cls = c.status === "PASS" ? "badge-pass" : c.status === "FAIL" ? "badge-high" : c.status === "WARN" ? "badge-medium" : "badge-skip";
              return `<div class="diag-row"><span class="badge ${cls}">${c.status}</span><span class="diag-name">${esc(c.name)}</span><span class="diag-detail">${esc(c.detail)}</span></div>`;
            }).join("")}
          </div>
        ` : `<div class="field-hint">点击「立即自检」运行完整本地端到端验证并生成 diagnostics-report.md。</div>`}
      </div>

      <div class="card">
        <div class="card-hd">
          <div>
            <div class="card-title">运行日志 · svn_monitor.log</div>
            <div class="card-sub">共 ${state.logs.size_kb || 0} KB · 展示最近 320 行</div>
          </div>
          <div style="display:flex;gap:6px;">
            <button class="btn btn-sm btn-secondary" id="log-refresh">${ICONS.refresh}<span>刷新</span></button>
            <button class="btn btn-sm btn-ghost" id="log-open">${ICONS.external}<span>外部打开</span></button>
          </div>
        </div>
        <div class="input-row" style="margin-bottom:10px;">
          <input id="log-search" class="input" placeholder="过滤日志关键字（如 Revision、Audit、Hook）…" value="${esc(state.logQuery)}" />
          <div class="chip-row" style="flex-wrap:nowrap;">
            ${["ALL", "INFO", "WARNING", "ERROR"].map((lv) => `
              <button class="chip clickable ${state.logFilter === lv ? "selected" : ""}" data-lf="${lv}">${lv === "ALL" ? "全部" : lv}</button>
            `).join("")}
          </div>
        </div>
        <div class="log-box" id="log-box"></div>
      </div>

      <div class="card danger">
        <div class="card-hd">
          <div>
            <div class="card-title">彻底卸载与清理</div>
            <div class="card-sub">强制终止守护进程并清除全部注册表项（AUMID、URI 协议、Hook）及快捷方式</div>
          </div>
        </div>
        <div class="setting-row">
          <div class="setting-title">同时清空历史 HTML 报告目录</div>
          <label class="switch"><input type="checkbox" id="un-reports" ${state.cleanReports ? "checked" : ""} /><span class="switch-track"></span></label>
        </div>
        <div class="setting-row" style="margin-bottom:14px;">
          <div class="setting-title">同时清理运行日志与状态缓存</div>
          <label class="switch"><input type="checkbox" id="un-logs" ${state.cleanLogs ? "checked" : ""} /><span class="switch-track"></span></label>
        </div>
        <button class="btn btn-danger" id="sys-uninstall">执行彻底卸载</button>
      </div>
    `;
  }

  function renderLogLinesOnly() {
    const box = document.getElementById("log-box");
    if (!box) return;
    const q = state.logQuery.toLowerCase();
    const lines = (state.logs.lines || []).filter((line) => {
      if (state.logFilter !== "ALL" && !line.includes(`[${state.logFilter}]`)) return false;
      if (q && !line.toLowerCase().includes(q)) return false;
      return true;
    });
    box.innerHTML = lines.length
      ? lines.map((line) => {
          const cls = line.includes("[ERROR]") ? "err" : line.includes("[WARNING]") ? "warn" : "info";
          return `<div class="log-line ${cls}">${esc(line)}</div>`;
        }).join("")
      : `<div class="log-line">暂无匹配的日志记录</div>`;
    box.scrollTop = box.scrollHeight;
  }

  // ==================== Page Event Binding ====================
  function bindPageEvents() {
    const stage = document.getElementById("stage");

    // Overview
    if (state.page === "overview") {
      stage.querySelectorAll("[data-jump]").forEach((el) => {
        el.onclick = () => selectPage(el.dataset.jump);
      });
      const selRepo = document.getElementById("ov-audit-repo");
      if (selRepo) {
        state.auditRepo = selRepo.value;
        selRepo.onchange = () => { state.auditRepo = selRepo.value; };
      }
      document.getElementById("ov-pick-repo").onclick = async () => {
        const picked = await pickFolder("选择要审查的本地 SVN 项目目录", state.auditRepo);
        if (picked) {
          state.auditRepo = picked;
          renderStage();
        }
      };
      stage.querySelectorAll("#ov-audit-mode .seg-btn").forEach((b) => {
        b.onclick = () => { state.auditMode = b.dataset.val; renderStage(); };
      });
      document.getElementById("ov-start-audit").onclick = async () => {
        if (!state.auditRepo) { toast("请先选择要审查的项目目录", "warning"); return; }
        await saveAllConfig(true);
        const res = await api("/api/audit/run", {
          body: { repo_path: state.auditRepo, audit_mode: state.auditMode },
        });
        if (res.ok && res.data.ok) toast("已启动主动代码审查，进度窗口将显示在右下角", "success");
        else toast(res.data.error || "启动审查失败", "error");
      };
      document.getElementById("ov-open-reports-dir").onclick = () => api("/api/reports/open", { body: {} });
      document.getElementById("ov-run-diag").onclick = () => {
        selectPage("system");
        runDiagnostics();
      };
    }

    // AI Engine
    if (state.page === "ai") {
      const llm = state.config.llm_evaluator;
      document.getElementById("ai-enabled").onchange = (e) => { llm.enabled = e.target.checked; markDirty(); };
      document.getElementById("ai-full-ctx").onchange = (e) => { llm.full_context_audit = e.target.checked; markDirty(); };

      const keyEl = document.getElementById("ai-key");
      document.getElementById("ai-toggle-key").onclick = () => {
        state.showApiKey = !state.showApiKey;
        keyEl.type = state.showApiKey ? "text" : "password";
      };
      keyEl.oninput = () => { llm.api_key = keyEl.value.trim(); markDirty(); };

      const syncPresetHighlight = () => {
        const curBase = (llm.api_base || "https://api.deepseek.com").replace(/\/+$/, "").toLowerCase();
        stage.querySelectorAll("[data-preset]").forEach((btn) => {
          btn.classList.toggle("selected", btn.dataset.preset.toLowerCase() === curBase);
        });
      };

      const baseEl = document.getElementById("ai-base");
      baseEl.oninput = () => { llm.api_base = baseEl.value.trim(); syncPresetHighlight(); markDirty(); };
      baseEl.onchange = () => refreshModels(false, true, false);

      stage.querySelectorAll("[data-preset]").forEach((btn) => {
        btn.onclick = async () => {
          if ((llm.api_base || "").trim() === btn.dataset.preset) return;
          llm.api_base = btn.dataset.preset;
          baseEl.value = llm.api_base;
          syncPresetHighlight();
          markDirty();
          await refreshModels(false, true, false);
        };
      });

      const modelInput = document.getElementById("ai-model");
      const menu = document.getElementById("ai-model-menu");
      const comboWrap = modelInput.closest(".combo-wrap");
      const hideModelMenu = () => menu.classList.add("hidden");
      let skipNextBlur = false;

      const syncModelEffortIfNeeded = async () => {
        const curModel = (llm.model || "").trim();
        const curBase = (llm.api_base || "").trim();
        if (curModel === state.syncedEffortModel && curBase === state.syncedEffortBase) {
          return;
        }
        const ok = await syncEffortForModel(curModel);
        if (ok) {
          syncDirtyState();
          updateAiEffortSection();
        }
      };

      const showModelMenu = (query = "") => {
        const q = query.trim().toLowerCase();
        const items = state.catalog.models.filter((m) =>
          !q || m.id.toLowerCase().includes(q) || (m.name || "").toLowerCase().includes(q)
        );
        if (!items.length) { hideModelMenu(); return; }
        menu.innerHTML = items.slice(0, 60).map((m) => `
          <div class="combo-option ${m.id === llm.model ? "selected" : ""}" data-mid="${esc(m.id)}">
            <span class="mono">${esc(m.id)}</span>
            <span class="combo-opt-sub">${esc(m.effort_levels.length ? m.effort_levels.join("/") : (m.name || ""))}</span>
          </div>
        `).join("");
        menu.classList.remove("hidden");
        menu.querySelectorAll(".combo-option").forEach((opt) => {
          opt.onmousedown = async (ev) => {
            ev.preventDefault();
            const picked = opt.dataset.mid;
            hideModelMenu();
            modelInput.value = picked;
            const changed = llm.model !== picked;
            llm.model = picked;
            syncDirtyState();
            if (document.activeElement === modelInput) {
              skipNextBlur = true;
              modelInput.blur();
            } else if (document.activeElement === menu) {
              menu.blur();
            }
            if (changed || picked !== state.syncedEffortModel || (llm.api_base || "").trim() !== state.syncedEffortBase) {
              await syncModelEffortIfNeeded();
            }
          };
        });
      };

      modelInput.onfocus = () => {
        skipNextBlur = false;
        showModelMenu("");
      };
      modelInput.onclick = () => {
        if (menu.classList.contains("hidden")) showModelMenu("");
      };
      modelInput.onkeydown = async (e) => {
        if (e.key === "Escape") {
          hideModelMenu();
          skipNextBlur = false;
          modelInput.blur();
        } else if (e.key === "Enter") {
          hideModelMenu();
          await syncModelEffortIfNeeded();
        }
      };
      modelInput.oninput = () => {
        llm.model = modelInput.value.trim();
        syncDirtyState();
        showModelMenu(modelInput.value);
      };
      modelInput.onblur = async (ev) => {
        if (skipNextBlur) {
          skipNextBlur = false;
          return;
        }
        if (ev.relatedTarget && comboWrap && comboWrap.contains(ev.relatedTarget)) {
          return;
        }
        hideModelMenu();
        await syncModelEffortIfNeeded();
      };
      menu.onblur = async (ev) => {
        if (ev.relatedTarget && comboWrap && comboWrap.contains(ev.relatedTarget)) {
          return;
        }
        hideModelMenu();
        await syncModelEffortIfNeeded();
      };

      document.getElementById("ai-refresh-models").onclick = () => refreshModels(true, false, false);
      document.getElementById("ai-test-btn").onclick = async () => {
        if (!llm.api_key) { toast("请先填入 API Key", "warning"); return; }
        state.testingApi = true;
        renderStage();
        const res = await api("/api/ai/test", {
          body: {
            api_key: llm.api_key,
            api_base: llm.api_base,
            model: llm.model,
            thinking_level: llm.thinking_level || "",
          },
        });
        state.testingApi = false;
        state.apiTestResult = res.data;
        toast(res.data.success ? `连通成功 (${res.data.latency_ms} ms)` : "API 连通测试失败", res.data.success ? "success" : "error");
        renderStage();
      };

      bindAiEffortButtons();

      const tempEl = document.getElementById("ai-temp");
      tempEl.oninput = (e) => {
        const v = parseFloat(e.target.value);
        if (Number.isFinite(v)) {
          llm.temperature = Math.max(0, Math.min(2, v));
          syncDirtyState();
        }
      };
      tempEl.onchange = (e) => {
        const v = parseFloat(e.target.value);
        llm.temperature = Number.isFinite(v) ? Math.max(0, Math.min(2, v)) : 0.1;
        e.target.value = String(llm.temperature);
        syncDirtyState();
      };
      const timeoutEl = document.getElementById("ai-timeout");
      timeoutEl.oninput = (e) => {
        const v = parseInt(e.target.value, 10);
        if (Number.isFinite(v) && v >= 10) {
          llm.request_timeout = v;
          syncDirtyState();
        }
      };
      timeoutEl.onchange = (e) => {
        const v = parseInt(e.target.value, 10);
        llm.request_timeout = Number.isFinite(v) ? Math.max(10, v) : 120;
        e.target.value = String(llm.request_timeout);
        syncDirtyState();
      };
    }

    // Commit Watch
    if (state.page === "watch") {
      const rules = state.config.commit_watches || (state.config.commit_watches = []);
      const active = rules[state.selectedWatch];

      stage.querySelectorAll("[data-widx]").forEach((btn) => {
        btn.onclick = () => {
          state.selectedWatch = parseInt(btn.dataset.widx, 10);
          state.recentWatchAuthors = [];
          renderStage();
        };
      });

      const addWatchRule = (url, path = null) => {
        const clean = url.replace(/\/+$/, "");
        const dup = rules.findIndex((r) => r.url.replace(/\/+$/, "").toLowerCase() === clean.toLowerCase());
        if (dup >= 0) {
          if (path && path !== rules[dup].path) {
            rules[dup].path = path;
            rules[dup].id = uuidHex();
            markDirty();
          }
          state.selectedWatch = dup;
          state.recentWatchAuthors = [];
          renderStage();
          return;
        }
        rules.push({ id: uuidHex(), url: clean, path, enabled: true, mode: "include", authors: [] });
        state.selectedWatch = rules.length - 1;
        state.recentWatchAuthors = [];
        markDirty();
        renderNav();
        renderStage();
        loadRecentWatchAuthors();
      };

      document.getElementById("w-add-folder").onclick = async () => {
        const folder = await pickFolder("选择 SVN 工作副本或子目录");
        if (!folder) return;
        const res = await api("/api/watch/lookup-folder", { body: { path: folder } });
        if (res.ok && res.data.ok) {
          addWatchRule(res.data.url, res.data.path);
          toast(`已添加工作副本：${res.data.label}`, "success");
        } else {
          toast(res.data.error || "无法读取 SVN 信息", "error");
        }
      };

      document.getElementById("w-add-url").onclick = async () => {
        const url = await openInputModal("添加远端 SVN 监听地址", "输入 SVN 项目或分支 URL（请勿包含明文密码）", "", true, "https://svn.example.com/repo/trunk");
        if (!url) return;
        const res = await api("/api/watch/validate-url", { body: { url } });
        if (res.ok && res.data.ok) {
          addWatchRule(res.data.url, null);
        } else {
          toast(res.data.error || "无效的 SVN 地址", "error");
        }
      };

      if (active) {
        document.getElementById("w-remove").onclick = () => {
          rules.splice(state.selectedWatch, 1);
          state.selectedWatch = Math.max(0, state.selectedWatch - 1);
          state.recentWatchAuthors = [];
          markDirty();
          renderNav();
          renderStage();
        };
        document.getElementById("w-enabled").onchange = (e) => {
          if (active.enabled !== e.target.checked) active.id = uuidHex();
          active.enabled = e.target.checked;
          markDirty();
          renderNav();
          renderStage();
        };
        stage.querySelectorAll("#w-mode .seg-btn").forEach((b) => {
          b.onclick = () => { active.mode = b.dataset.val; markDirty(); renderStage(); };
        });

        const addAuthorsFromInput = () => {
          const inp = document.getElementById("w-author-input");
          const parts = inp.value.split(/[,，;；\s]+/).map((s) => s.trim()).filter(Boolean);
          for (const p of parts) {
            if (!active.authors.some((a) => a.toLowerCase() === p.toLowerCase())) {
              active.authors.push(p);
            }
          }
          inp.value = "";
          markDirty();
          renderStage();
        };
        document.getElementById("w-author-add").onclick = addAuthorsFromInput;
        document.getElementById("w-author-input").onkeydown = (e) => {
          if (e.key === "Enter") { e.preventDefault(); addAuthorsFromInput(); }
        };
        stage.querySelectorAll("[data-del-author]").forEach((btn) => {
          btn.onclick = () => {
            const target = btn.dataset.delAuthor.toLowerCase();
            active.authors = active.authors.filter((a) => a.toLowerCase() !== target);
            markDirty();
            renderStage();
          };
        });
        document.getElementById("w-load-recent").onclick = loadRecentWatchAuthors;
        stage.querySelectorAll("[data-toggle-recent]").forEach((btn) => {
          btn.onclick = () => {
            const name = btn.dataset.toggleRecent;
            const exists = active.authors.some((a) => a.toLowerCase() === name.toLowerCase());
            active.authors = exists
              ? active.authors.filter((a) => a.toLowerCase() !== name.toLowerCase())
              : [...active.authors, name];
            markDirty();
            renderStage();
          };
        });
      }
    }

    // SVN Repositories
    if (state.page === "svn") {
      const svn = state.config.svn;
      const af = state.config.author_filter || (state.config.author_filter = { enabled: false, target_authors: [] });

      document.getElementById("svn-toggle-preview").onclick = () => { state.showReposPreview = !state.showReposPreview; renderStage(); };
      const closePrev = document.getElementById("svn-close-preview");
      if (closePrev) closePrev.onclick = () => { state.showReposPreview = false; renderStage(); };

      document.getElementById("svn-add-root").onclick = async () => {
        const d = await pickFolder("选择递归扫描根目录");
        if (d && !svn.scan_root_dirs.includes(d)) { svn.scan_root_dirs.push(d); markDirty(); renderStage(); }
      };
      document.getElementById("svn-add-explicit").onclick = async () => {
        const d = await pickFolder("选择单独指定的 SVN 工作副本目录");
        if (d && !svn.explicit_working_copy_paths.includes(d)) { svn.explicit_working_copy_paths.push(d); markDirty(); renderStage(); }
      };
      stage.querySelectorAll("[data-del-root]").forEach((b) => {
        b.onclick = () => { svn.scan_root_dirs.splice(Number(b.dataset.delRoot), 1); markDirty(); renderStage(); };
      });
      stage.querySelectorAll("[data-del-explicit]").forEach((b) => {
        b.onclick = () => { svn.explicit_working_copy_paths.splice(Number(b.dataset.delExplicit), 1); markDirty(); renderStage(); };
      });
      stage.querySelectorAll("[data-del-exc]").forEach((b) => {
        b.onclick = () => { svn.exclude_patterns.splice(Number(b.dataset.delExc), 1); markDirty(); renderStage(); };
      });

      const addExc = () => {
        const inp = document.getElementById("svn-exc-input");
        const v = inp.value.trim();
        if (v && !svn.exclude_patterns.includes(v)) { svn.exclude_patterns.push(v); markDirty(); renderStage(); }
      };
      document.getElementById("svn-exc-add").onclick = addExc;
      document.getElementById("svn-exc-input").onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); addExc(); } };

      document.getElementById("svn-interval").onchange = (e) => { svn.poll_interval_seconds = Math.max(3, parseInt(e.target.value, 10) || 10); markDirty(); };
      document.getElementById("svn-depth").onchange = (e) => { svn.scan_max_depth = Math.max(1, parseInt(e.target.value, 10) || 3); markDirty(); };
      document.getElementById("svn-bin").onchange = (e) => { svn.svn_binary = e.target.value.trim() || "svn"; markDirty(); };

      document.getElementById("af-enabled").onchange = (e) => { af.enabled = e.target.checked; markDirty(); };
      const addAf = () => {
        const inp = document.getElementById("af-input");
        const parts = inp.value.split(/[,，;；\s]+/).map((s) => s.trim()).filter(Boolean);
        for (const p of parts) {
          if (!af.target_authors.some((a) => a.toLowerCase() === p.toLowerCase())) af.target_authors.push(p);
        }
        markDirty();
        renderStage();
      };
      document.getElementById("af-add").onclick = addAf;
      document.getElementById("af-input").onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); addAf(); } };
      stage.querySelectorAll("[data-del-af]").forEach((b) => {
        b.onclick = () => {
          af.target_authors = af.target_authors.filter((a) => a.toLowerCase() !== b.dataset.delAf.toLowerCase());
          markDirty();
          renderStage();
        };
      });
      document.getElementById("af-detect").onclick = async () => {
        toast("正在读取本地仓库活跃提交者…", "info");
        const res = await api("/api/svn/detect-authors", { body: { config: state.config } });
        if (res.ok && res.data.authors?.length) {
          af.target_authors = res.data.authors;
          af.enabled = true;
          markDirty();
          toast(`已探测到 ${res.data.authors.length} 位活跃作者`, "success");
          renderStage();
        } else {
          toast("未检测到近期提交记录", "warning");
        }
      };
    }

    // Rules
    if (state.page === "rules") {
      const ed = document.getElementById("rules-editor");
      ed.oninput = () => { state.rulesMd = ed.value; markDirty(); };
      document.getElementById("rules-restore").onclick = async () => {
        if (!await openConfirmModal("恢复默认审计规则", "确定要将 ai_rules.md 恢复为官方默认内容吗？未保存的自定义规则将被覆盖。", "恢复默认")) return;
        const res = await api("/api/rules/default", { body: {} });
        if (res.ok) { state.rulesMd = res.data.rules_md; markDirty(); toast("已恢复默认规则，请点击保存生效", "info"); renderStage(); }
      };
      const addPat = () => {
        const inp = document.getElementById("rules-pat-input");
        const v = inp.value.trim();
        if (v && !state.config.rules.sensitive_path_patterns.includes(v)) {
          state.config.rules.sensitive_path_patterns.push(v);
          markDirty();
          renderStage();
        }
      };
      document.getElementById("rules-pat-add").onclick = addPat;
      document.getElementById("rules-pat-input").onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); addPat(); } };
      stage.querySelectorAll("[data-del-pat]").forEach((b) => {
        b.onclick = () => { state.config.rules.sensitive_path_patterns.splice(Number(b.dataset.delPat), 1); markDirty(); renderStage(); };
      });
    }

    // Notifications & Reports
    if (state.page === "notif") {
      const n = state.config.notifications;
      document.getElementById("n-toast").onchange = (e) => { n.toast_enabled = e.target.checked; markDirty(); };
      document.getElementById("n-sound").onchange = (e) => { n.play_sound = e.target.checked; markDirty(); };
      document.getElementById("n-auto-open").onchange = (e) => { n.auto_open_report_browser = e.target.checked; markDirty(); };
      document.getElementById("n-only-high").onchange = (e) => { n.only_high_risk = e.target.checked; markDirty(); };

      const dirInp = document.getElementById("n-rep-dir");
      dirInp.onchange = () => { state.config.reports.output_dir = dirInp.value.trim() || "reports"; markDirty(); };
      document.getElementById("n-browse-dir").onclick = async () => {
        const d = await pickFolder("选择 HTML 报告输出目录");
        if (d) { state.config.reports.output_dir = d; markDirty(); renderStage(); }
      };
      document.getElementById("n-open-dir").onclick = () => api("/api/reports/open", { body: {} });

      const searchInp = document.getElementById("n-rep-search");
      searchInp.oninput = () => { state.reportQuery = searchInp.value; renderStage(); const s = document.getElementById("n-rep-search"); s.focus(); s.setSelectionRange(s.value.length, s.value.length); };
      stage.querySelectorAll("[data-rf]").forEach((b) => {
        b.onclick = () => { state.reportFilter = b.dataset.rf; renderStage(); };
      });
    }

    // System & Ops
    if (state.page === "system") {
      renderLogLinesOnly();
      document.getElementById("sys-autostart").onchange = async (e) => {
        const act = e.target.checked ? "autostart_on" : "autostart_off";
        const res = await api("/api/system/integration", { body: { action: act } });
        if (res.ok) { state.status = res.data.status; toast(e.target.checked ? "已开启开机自启" : "已关闭开机自启", "success"); renderStage(); }
      };
      stage.querySelectorAll("[data-sys-act]").forEach((b) => {
        b.onclick = async () => {
          const res = await api("/api/system/integration", { body: { action: b.dataset.sysAct } });
          if (res.ok) {
            state.status = res.data.status;
            toast(res.data.ok ? "系统集成项已更新" : "操作未完全成功，请检查权限", res.data.ok ? "success" : "warning");
            renderStage();
          }
        };
      });
      const upd = state.config.updates || (state.config.updates = { github_repo: "", auto_check: true, download_proxy: "" });
      document.getElementById("upd-repo").oninput = (e) => { upd.github_repo = e.target.value.trim(); markDirty(); };
      document.getElementById("upd-proxy").oninput = (e) => { upd.download_proxy = e.target.value.trim(); markDirty(); };
      document.getElementById("upd-auto").onchange = (e) => { upd.auto_check = e.target.checked; markDirty(); };
      document.getElementById("sys-check-update").onclick = () => checkUpdateFromGitHub(false);
      const dlBtn = document.getElementById("sys-download-update");
      if (dlBtn) dlBtn.onclick = startOnlineUpdate;

      document.getElementById("sys-upgrade-zip").onclick = async () => {
        const zpath = await pickZipFile("选择新版 SVN Risk Guard 发布包 (.zip)");
        if (!zpath) return;
        const insp = await api("/api/system/upgrade-inspect", { body: { zip_path: zpath } });
        if (!insp.ok || !insp.data.ok) {
          toast(insp.data.error || "无效的升级包", "error", 5000);
          return;
        }
        const newVer = insp.data.version;
        const ok = await openConfirmModal(
          `确认升级至 v${newVer}？`,
          `当前版本：v${VERSION} → 目标版本：v${newVer}（共 ${insp.data.file_count} 个受管程序文件）。\n本机配置、API Key、自定义规则与历史报告将完整保留，旧版过期文件会被自动清理，升级完成后自动重启。`,
          "立即升级并重启"
        );
        if (!ok) return;
        const applyRes = await api("/api/system/upgrade-apply", { body: { zip_path: zpath } });
        if (applyRes.ok && applyRes.data.ok) {
          toast(`正在升级至 v${newVer}，应用即将自动重启…`, "success", 4000);
          setTimeout(() => hostNotify("win_close"), 600);
        } else {
          toast(applyRes.data.error || "启动升级失败", "error");
        }
      };
      document.getElementById("sys-run-diag").onclick = runDiagnostics;
      document.getElementById("log-refresh").onclick = async () => { await refreshLogs(); toast("日志已刷新", "info", 1800); };
      document.getElementById("log-open").onclick = () => api("/api/logs/open", { body: {} });
      const ls = document.getElementById("log-search");
      ls.oninput = () => { state.logQuery = ls.value; renderLogLinesOnly(); };
      stage.querySelectorAll("[data-lf]").forEach((b) => {
        b.onclick = () => { state.logFilter = b.dataset.lf; renderStage(); };
      });

      document.getElementById("un-reports").onchange = (e) => { state.cleanReports = e.target.checked; };
      document.getElementById("un-logs").onchange = (e) => { state.cleanLogs = e.target.checked; };
      document.getElementById("sys-uninstall").onclick = async () => {
        const ok = await openConfirmModal(
          "确认彻底卸载 SVN Risk Guard？",
          "将强制终止后台守护进程，并清除所有注册表项（AUMID、URI 协议、开机自启、TortoiseSVN Hook）及快捷方式。",
          "确认卸载",
          true
        );
        if (!ok) return;
        await api("/api/system/uninstall", {
          body: { clean_reports: state.cleanReports, clean_logs: state.cleanLogs },
        });
        toast("已彻底卸载，窗口即将关闭", "success");
        setTimeout(() => hostNotify("win_close"), 900);
      };
    }

    // Shared: open report click
    stage.querySelectorAll("[data-open-report]").forEach((row) => {
      row.onclick = () => api("/api/reports/open", { body: { path: row.dataset.openReport } });
    });
  }

  async function loadRecentWatchAuthors() {
    const active = (state.config.commit_watches || [])[state.selectedWatch];
    if (!active || state.watchLoading) return;
    state.watchLoading = true;
    if (state.page === "watch") renderStage();
    try {
      const res = await api("/api/watch/recent-authors", { body: { url: active.url } });
      if (res.ok && res.data.authors) {
        state.recentWatchAuthors = res.data.authors;
        toast(res.data.authors.length ? `已读取 ${res.data.authors.length} 位近期提交者` : "暂无提交记录", "info");
      } else {
        toast("读取提交者失败，请检查 SVN 凭据", "warning");
      }
    } finally {
      state.watchLoading = false;
      if (state.page === "watch") renderStage();
    }
  }

  function syncTitlebarUpdateButtons() {
    const pill = document.getElementById("btn-update-pill");
    const checkBtn = document.getElementById("btn-tb-check-update");
    const checkIc = document.getElementById("tb-check-ic");
    const checkText = document.getElementById("tb-check-text");
    if (!pill || !checkBtn) return;

    if (MODE === "wizard") {
      pill.classList.add("hidden");
      checkBtn.classList.add("hidden");
      return;
    }

    const hasUpdate = Boolean(state.updateInfo && state.updateInfo.ok && state.updateInfo.has_update);
    if (hasUpdate) {
      document.getElementById("tb-update-text").textContent = `发现新版本 v${state.updateInfo.latest_version} · 立即更新`;
      pill.classList.remove("hidden");
      checkBtn.classList.add("hidden");
    } else {
      pill.classList.add("hidden");
      checkBtn.classList.remove("hidden");
      checkBtn.disabled = state.checkingUpdate;
      if (checkIc) checkIc.classList.toggle("spin", state.checkingUpdate);
      if (checkText) checkText.textContent = state.checkingUpdate ? "检查中…" : "检查更新";
    }
  }

  async function checkUpdateFromGitHub(silent = false) {
    const upd = state.config?.updates || {};
    const repo = (upd.github_repo || "").trim();
    if (!repo) {
      if (!silent) {
        selectPage("system");
        toast("请先填写 GitHub 仓库（如 owner/repo）", "warning");
      }
      return;
    }
    if (state.checkingUpdate) return;
    state.checkingUpdate = true;
    syncTitlebarUpdateButtons();
    if (state.page === "system") renderStage();
    try {
      const res = await api("/api/update/check", { body: { github_repo: repo } });
      state.updateInfo = res.data;
      if (res.data.ok && res.data.has_update) {
        if (!silent) {
          selectPage("system");
          toast(`发现新版本 v${res.data.latest_version}，可一键在线升级`, "success");
        }
      } else if (!silent) {
        toast(res.data.ok ? `当前已是最新版本 v${VERSION}` : (res.data.error || "检查更新失败"), res.data.ok ? "info" : "warning");
      }
    } finally {
      state.checkingUpdate = false;
      syncTitlebarUpdateButtons();
      if (state.page === "system") renderStage();
    }
  }

  async function startOnlineUpdate() {
    const info = state.updateInfo;
    if (!info || !info.zip_url) return;
    const ok = await openConfirmModal(
      `下载并升级至 v${info.latest_version}？`,
      `将从 GitHub 下载安装包并自动完成 SHA-256 完整性校验。\n本机配置、API Key、自定义规则与历史报告将完整保留，完成后自动重启。`,
      "立即下载并升级"
    );
    if (!ok) return;
    const upd = state.config.updates || {};
    const res = await api("/api/update/start", {
      body: {
        zip_url: info.zip_url,
        sha256_url: info.sha256_url || "",
        version: info.latest_version,
        download_proxy: upd.download_proxy || "",
      },
    });
    if (!res.ok || !res.data.ok) {
      toast(res.data.error || "启动下载失败", "error");
      return;
    }
    state.updateProgress = res.data.progress;
    renderStage();
    const poll = setInterval(async () => {
      const p = await api("/api/update/progress");
      if (!p.ok) return;
      state.updateProgress = p.data;
      if (state.page === "system") renderStage();
      if (p.data.phase === "ready") {
        clearInterval(poll);
        toast(`v${info.latest_version} 已就绪，应用即将重启…`, "success", 4000);
        setTimeout(() => hostNotify("win_close"), 700);
      } else if (p.data.phase === "error") {
        clearInterval(poll);
        toast(p.data.error || "更新失败", "error", 5000);
      }
    }, 350);
  }

  async function runDiagnostics() {
    if (state.diagRunning) return;
    state.diagRunning = true;
    renderStage();
    try {
      const res = await api("/api/system/diagnostics", { body: { check_svn: false, check_ai: false } });
      if (res.ok) {
        state.diagChecks = res.data.checks || [];
        const fails = state.diagChecks.filter((c) => c.status === "FAIL").length;
        toast(fails ? `自检完成：发现 ${fails} 项异常` : "安装自检全部通过", fails ? "warning" : "success");
      }
    } finally {
      state.diagRunning = false;
      renderStage();
    }
  }

  // ==================== Wizard Mode ====================
  function renderWizard() {
    document.getElementById("control-workspace").classList.add("hidden");
    const wiz = document.getElementById("wizard-workspace");
    wiz.classList.remove("hidden");
    document.getElementById("tb-crumb").textContent = "快速安装向导";

    const llm = state.config.llm_evaluator;
    const svn = state.config.svn;
    const ef = state.effortInfo;
    const defaultDir = (svn.scan_root_dirs && svn.scan_root_dirs[0]) || "";

    wiz.innerHTML = `
      <div class="wizard-inner">
        <div class="page-header">
          <div>
            <h1 class="page-title">欢迎使用 SVN Risk Guard</h1>
            <div class="page-sub">只需一步，配置本地 SVN 监控目录、AI 审计模型与 Windows 系统集成</div>
          </div>
        </div>

        <div class="card">
          <div class="card-hd"><div class="card-title">1. AI 审计模型（可留空，稍后配置）</div></div>
          <div class="field">
            <div class="field-label">API Key（DeepSeek / OpenAI 兼容）</div>
            <input id="wz-key" type="password" class="input mono" value="${esc(llm.api_key || "")}" placeholder="sk-..." />
          </div>
          <div class="grid-2">
            <div class="field">
              <div class="field-label">推理模型</div>
              <div class="input-row">
                <select id="wz-model" class="select mono">
                  ${state.catalog.models.map((m) => `<option value="${esc(m.id)}" ${m.id === llm.model ? "selected" : ""}>${esc(m.id)}</option>`).join("")}
                </select>
                <button class="btn btn-secondary" id="wz-refresh" title="同步模型">${ICONS.refresh}</button>
              </div>
            </div>
            <div class="field">
              <div class="field-label">思考强度</div>
              <div class="segmented" id="wz-effort">
                ${(ef.effort_levels || []).map((lvl) => `<button class="seg-btn ${llm.thinking_level === lvl ? "active" : ""}" data-effort="${esc(lvl)}">${esc(lvl)}</button>`).join("") || `<div class="seg-empty">default</div>`}
              </div>
            </div>
          </div>
        </div>

        <div class="card">
          <div class="card-hd"><div class="card-title">2. SVN 代码监控根目录</div></div>
          <div class="input-row">
            <input id="wz-dir" class="input mono" value="${esc(defaultDir)}" placeholder="例如 C:\\AndroidProjects\\AndroidStudioProjects" />
            <button class="btn btn-secondary" id="wz-pick">${ICONS.folder}<span>浏览</span></button>
          </div>
        </div>

        <div class="card">
          <div class="card-hd"><div class="card-title">3. Windows 系统集成</div></div>
          <div class="grid-2">
            <div class="setting-row"><span class="setting-title">开机自动启动</span><label class="switch"><input type="checkbox" id="wz-auto" checked /><span class="switch-track"></span></label></div>
            <div class="setting-row"><span class="setting-title">创建桌面快捷方式</span><label class="switch"><input type="checkbox" id="wz-desk" checked /><span class="switch-track"></span></label></div>
            <div class="setting-row"><span class="setting-title">注册开始菜单与通知标识</span><label class="switch"><input type="checkbox" id="wz-menu" checked /><span class="switch-track"></span></label></div>
            <div class="setting-row"><span class="setting-title">注册 TortoiseSVN Hook</span><label class="switch"><input type="checkbox" id="wz-hook" checked /><span class="switch-track"></span></label></div>
          </div>
        </div>

        <div style="display:flex;justify-content:flex-end;gap:10px;">
          <button class="btn btn-secondary" id="wz-cancel">取消</button>
          <button class="btn btn-primary" id="wz-submit">${ICONS.check}<span>完成配置并启动守护服务</span></button>
        </div>
      </div>
    `;

    document.getElementById("wz-key").oninput = (e) => { llm.api_key = e.target.value.trim(); };
    document.getElementById("wz-model").onchange = async (e) => { llm.model = e.target.value; await syncEffortForModel(llm.model); renderWizard(); };
    document.getElementById("wz-refresh").onclick = () => refreshModels(true, false, false);
    wiz.querySelectorAll("#wz-effort .seg-btn").forEach((b) => { b.onclick = () => { llm.thinking_level = b.dataset.effort; renderWizard(); }; });
    document.getElementById("wz-pick").onclick = async () => {
      const d = await pickFolder("选择代码监控根目录", document.getElementById("wz-dir").value);
      if (d) document.getElementById("wz-dir").value = d;
    };
    document.getElementById("wz-cancel").onclick = () => hostNotify("win_close");
    document.getElementById("wz-submit").onclick = async () => {
      const scanDir = document.getElementById("wz-dir").value.trim();
      if (!scanDir) { toast("请选择 SVN 代码监控目录", "warning"); return; }
      const res = await api("/api/wizard/install", {
        body: {
          api_key: llm.api_key,
          model: llm.model,
          thinking_level: llm.thinking_level,
          scan_dir: scanDir,
          poll_interval: 10,
          options: {
            autostart: document.getElementById("wz-auto").checked,
            desktop: document.getElementById("wz-desk").checked,
            startmenu: document.getElementById("wz-menu").checked,
            hook: document.getElementById("wz-hook").checked,
          },
        },
      });
      if (res.ok && res.data.ok) {
        toast("安装配置完成，守护服务已启动！", "success");
        setTimeout(() => hostNotify("win_close"), 1200);
      } else {
        toast(res.data.error || "配置失败", "error");
      }
    };
  }

  // ==================== Global Chrome Bindings & Boot ====================
  function bindShellChrome() {
    document.getElementById("tb-version").textContent = `v${VERSION}`;

    // Theme
    const savedTheme = localStorage.getItem("aegis_theme") || "dark";
    applyTheme(savedTheme);
    document.getElementById("btn-theme").onclick = () => {
      const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
      applyTheme(next);
    };

    // Frameless window drag + window buttons
    const drag = document.getElementById("drag-region");
    drag.addEventListener("mousedown", (e) => {
      if (e.button === 0 && e.detail === 1) hostNotify("win_drag");
    });
    drag.addEventListener("dblclick", () => hostNotify("win_max"));

    document.getElementById("win-min").onclick = () => hostNotify("win_min");
    document.getElementById("win-max").onclick = () => hostNotify("win_max");
    document.getElementById("win-close").onclick = () => hostNotify("win_close");

    // Save actions
    document.getElementById("btn-save-main").onclick = () => saveAllConfig(false);
    document.getElementById("btn-dirty-save").onclick = () => saveAllConfig(false);
    document.getElementById("btn-update-pill").onclick = () => selectPage("system");
    document.getElementById("btn-tb-check-update").onclick = () => checkUpdateFromGitHub(false);
    syncTitlebarUpdateButtons();
    window.addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
        e.preventDefault();
        if (MODE !== "wizard") saveAllConfig(false);
      }
    });

    // Service controls
    document.getElementById("btn-svc-toggle").onclick = async () => {
      const running = state.status?.running;
      document.getElementById("btn-svc-toggle").disabled = true;
      if (!running) await saveAllConfig(true);
      const res = await api(running ? "/api/service/stop" : "/api/service/start", { body: {} });
      if (res.ok) {
        state.status = res.data.status;
        renderServiceCard();
        toast(running ? "后台守护服务已停止" : "后台守护服务已启动", running ? "info" : "success");
      }
    };
    document.getElementById("btn-svc-restart").onclick = async () => {
      document.getElementById("btn-svc-restart").disabled = true;
      await saveAllConfig(true);
      const res = await api("/api/service/restart", { body: {} });
      document.getElementById("btn-svc-restart").disabled = false;
      if (res.ok) {
        state.status = res.data.status;
        renderServiceCard();
        toast("服务已重启并加载最新配置", "success");
      }
    };
  }

  async function boot() {
    bindShellChrome();
    const res = await api("/api/bootstrap");
    if (!res.ok) {
      toast("初始化失败，请重试", "error");
      return;
    }
    const d = res.data;
    state.config = d.config;
    state.rulesMd = d.rules_md || "";
    state.status = d.status;
    state.catalog = d.catalog || state.catalog;
    state.watchStates = d.watch_states || {};
    state.repos = d.repos || [];
    state.reports = d.reports || [];

    state.preferredThinkingLevel = state.config.llm_evaluator?.thinking_level || "";
    await syncEffortForModel(state.config.llm_evaluator?.model);
    if (state.config.llm_evaluator?.thinking_level) {
      state.preferredThinkingLevel = state.config.llm_evaluator.thinking_level;
    }
    captureSavedSnapshot();
    renderServiceCard();
    renderNav();
    renderStage(true);

    if (!state.catalog.is_fresh && state.config.llm_evaluator?.api_key) {
      refreshModels(false, true, false, true);
    }

    if (MODE !== "wizard") {
      setInterval(pollStatus, 4000);
      if (state.config?.updates?.auto_check !== false && state.config?.updates?.github_repo) {
        setTimeout(() => checkUpdateFromGitHub(true), 1200);
      }
    }
  }

  boot();
})();
