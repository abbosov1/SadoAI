/**
 * SadoAI Studio v4.0 — Executive Liquid Glass Client
 * Combines 1–5.mp4 Dashboard & Motion Design + 6.mp4 iOS/Glisse Optical Liquid Glass,
 * Google OAuth 2.0, Real-Time SQLite Telemetry (Charts + Lists), User Management, and Full Site CMS.
 */

const state = {
  user: null,
  siteConfig: {},
  voices: [],
  adminUsers: [],
  lastOverview: null,

  selectedLang: "auto",
  genderFilter: "all",
  langFilter: "all",
  searchFilter: "",
  userFilter: "all",
  userSearch: "",

  activeView: "studio",
  activeAdminSubtab: "adm-analytics",
  studioInitialSampleApplied: false,
  googleGsiInitializedFor: "",

  cloneBlob: null,
  admBlob: null,
  dsBlob: null,

  trainPollTimer: null,
  isSynthesizing: false,
  isCloning: false,

  audioCtx: null,
  analyser: null,
  audioSourceConnected: false,
};

const LANG_FLAGS = {
  uz: "🇺🇿 O'zbekcha",
  ru: "🇷🇺 Русский",
  en: "🇬🇧 English",
};

const el = (id) => document.getElementById(id);

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function initialsOf(nameOrEmail) {
  const s = (nameOrEmail || "SA").trim();
  const parts = s.split(/\s+/).filter(Boolean);
  if (parts.length >= 2) {
    return (parts[0][0] + parts[1][0]).toUpperCase();
  }
  return s.slice(0, 2).toUpperCase();
}

function formatTs(unixSec) {
  if (!unixSec) return "Hali kirmagan";
  try {
    return new Date(unixSec * 1000).toLocaleString("uz-UZ", {
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch (_) {
    return "—";
  }
}

function relativeTime(unixSec) {
  if (!unixSec) return "—";
  const diff = Math.max(0, Math.floor(Date.now() / 1000) - unixSec);
  if (diff < 60) return "hozirgina";
  if (diff < 3600) return `${Math.floor(diff / 60)} daq. oldin`;
  if (diff < 86400) return `${Math.floor(diff / 3600)} soat oldin`;
  return `${Math.floor(diff / 86400)} kun oldin`;
}

function showToast(msg, type = "ok") {
  const container = el("toastContainer");
  if (!container) return;
  const t = document.createElement("div");
  t.className = `toast ${type === "error" ? "error" : ""}`;
  t.textContent = msg;
  container.appendChild(t);
  setTimeout(() => {
    t.style.opacity = "0";
    t.style.transform = "translateY(8px)";
    t.style.transition = "opacity 0.24s ease, transform 0.24s ease";
    setTimeout(() => t.remove(), 260);
  }, 3600);
}

const TOKEN_KEY = "sadoai_token";

function getStoredToken() {
  try {
    return localStorage.getItem(TOKEN_KEY) || "";
  } catch (_) {
    return "";
  }
}

function setStoredToken(tok) {
  try {
    if (tok) localStorage.setItem(TOKEN_KEY, tok);
    else localStorage.removeItem(TOKEN_KEY);
  } catch (_) {}
}

function withAuthUrl(url) {
  const tok = getStoredToken();
  if (!tok || !url || !url.startsWith("/api/outputs/")) return url;
  const sep = url.includes("?") ? "&" : "?";
  return `${url}${sep}token=${encodeURIComponent(tok)}`;
}

// ==================== SPA URL ROUTING HELPERS ====================
const ADMIN_SUBTAB_SLUGS = {
  "adm-analytics": "/admin",
  "adm-team": "/admin/users",
  "adm-cms": "/admin/cms",
  "adm-voices": "/admin/voices",
  "adm-training": "/admin/training",
};

const SLUG_TO_ADMIN_SUBTAB = {
  "": "adm-analytics",
  analytics: "adm-analytics",
  users: "adm-team",
  team: "adm-team",
  cms: "adm-cms",
  settings: "adm-cms",
  voices: "adm-voices",
  training: "adm-training",
  models: "adm-training",
};

function parseRouteFromPath(pathname) {
  const clean = (pathname || "/").replace(/\/+$/, "") || "/";
  if (clean === "/login") return { authMode: "login", view: "studio", subtab: null };
  if (clean === "/register") return { authMode: "register", view: "studio", subtab: null };
  if (clean === "/" || clean === "/studio") return { authMode: null, view: "studio", subtab: null };
  if (clean === "/voices") return { authMode: null, view: "voices", subtab: null };
  if (clean === "/clone") return { authMode: null, view: "clone", subtab: null };
  if (clean === "/history") return { authMode: null, view: "history", subtab: null };
  if (clean === "/admin" || clean.startsWith("/admin/")) {
    const slug = clean.slice("/admin".length).replace(/^\/+/, "").split("/")[0] || "";
    return {
      authMode: null,
      view: "admin",
      subtab: SLUG_TO_ADMIN_SUBTAB[slug] || "adm-analytics",
    };
  }
  return { authMode: null, view: "studio", subtab: null };
}

function buildPathForView(viewName, subtabName = null) {
  if (viewName === "admin") {
    const sub = subtabName || state.activeAdminSubtab || "adm-analytics";
    return ADMIN_SUBTAB_SLUGS[sub] || "/admin";
  }
  if (["studio", "voices", "clone", "history"].includes(viewName)) {
    return `/${viewName}`;
  }
  return "/studio";
}

function syncBrowserUrl(targetPath, replace = false) {
  if (!targetPath || window.location.pathname === targetPath) return;
  if (replace) {
    window.history.replaceState({ path: targetPath }, "", targetPath);
  } else {
    window.history.pushState({ path: targetPath }, "", targetPath);
  }
}

async function apiFetch(url, options = {}) {
  const tok = getStoredToken();
  const headers = { ...(options.headers || {}) };
  if (tok && !headers.Authorization) {
    headers.Authorization = `Bearer ${tok}`;
  }
  const opts = { credentials: "same-origin", ...options, headers };
  const res = await fetch(url, opts);
  if (res.status === 401 && !url.startsWith("/api/auth/")) {
    handleUnauthorized();
    const err = new Error("Sessiya muddati tugadi. Qayta tizimga kiring.");
    err.status = 401;
    throw err;
  }
  return res;
}

// ==================== MODAL HELPER ====================
function openGlassModal(title, htmlContent) {
  el("glassModalTitle").textContent = title;
  el("glassModalBody").innerHTML = htmlContent;
  el("glassModalBackdrop").classList.remove("hidden");
}

function closeGlassModal() {
  el("glassModalBackdrop").classList.add("hidden");
  el("glassModalBody").innerHTML = "";
}

function setupModalListeners() {
  el("glassModalCloseBtn").addEventListener("click", closeGlassModal);
  el("glassModalBackdrop").addEventListener("click", (e) => {
    if (e.target === el("glassModalBackdrop")) closeGlassModal();
  });
}

// ==================== 60FPS ELASTIC LIQUID DROPLET PILLS ====================
function easeOutBackSoft(t) {
  const c1 = 1.15;
  const c3 = c1 + 1;
  return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
}

function easeOutCubic(t) {
  return 1 - Math.pow(1 - t, 3);
}

function positionLiquidPill(track, targetBtn, immediate = false) {
  if (!track || !targetBtn) return;
  const indicator = track.querySelector(".liquid-pill-indicator");
  if (!indicator) return;

  const pad = 5;
  const trackWidth = Math.max(track.scrollWidth || 0, track.clientWidth || 0);
  if (trackWidth <= pad * 2) return;

  const innerW = trackWidth - pad * 2;
  indicator.style.width = `${innerW}px`;
  indicator.style.right = "auto";

  const btnLeft = targetBtn.offsetLeft - pad;
  const btnRight = btnLeft + targetBtn.offsetWidth;

  if (!immediate && track.scrollWidth > track.clientWidth + 4) {
    const desiredScroll = targetBtn.offsetLeft - (track.clientWidth - targetBtn.offsetWidth) / 2;
    track.scrollTo({ left: Math.max(0, desiredScroll), behavior: "smooth" });
  }

  const targetL = Math.max(0, btnLeft);
  const targetR = Math.max(0, innerW - btnRight);

  if (indicator._rafId) {
    cancelAnimationFrame(indicator._rafId);
    indicator._rafId = null;
  }

  if (immediate || !indicator.dataset.initialized) {
    indicator.style.clipPath = `inset(0px ${targetR.toFixed(1)}px 0px ${targetL.toFixed(1)}px round 999px)`;
    indicator.dataset.left = String(targetL);
    indicator.dataset.right = String(targetR);
    indicator.dataset.initialized = "1";
    return;
  }

  const startL = parseFloat(indicator.dataset.left || String(targetL));
  const startR = parseFloat(indicator.dataset.right || String(targetR));
  const movingRight = targetL > startL;

  const leadDur = 235;
  const trailDur = 400;
  const startTs = performance.now();

  const tick = (now) => {
    const elapsed = now - startTs;
    const leadP = Math.min(1, elapsed / leadDur);
    const trailP = Math.min(1, elapsed / trailDur);

    const leadEase = easeOutCubic(leadP);
    const trailEase = Math.min(1.03, easeOutBackSoft(trailP));

    const lProgress = movingRight ? trailEase : leadEase;
    const rProgress = movingRight ? leadEase : trailEase;

    const curL = Math.max(0, startL + (targetL - startL) * lProgress);
    const curR = Math.max(0, startR + (targetR - startR) * rProgress);

    indicator.style.clipPath = `inset(0px ${curR.toFixed(1)}px 0px ${curL.toFixed(1)}px round 999px)`;
    indicator.dataset.left = String(curL);
    indicator.dataset.right = String(curR);

    if (trailP < 1) {
      indicator._rafId = requestAnimationFrame(tick);
    } else {
      indicator.style.clipPath = `inset(0px ${targetR.toFixed(1)}px 0px ${targetL.toFixed(1)}px round 999px)`;
      indicator.dataset.left = String(targetL);
      indicator.dataset.right = String(targetR);
      indicator._rafId = null;
    }
  };

  indicator._rafId = requestAnimationFrame(tick);
}

function refreshAllPills(immediate = false) {
  document.querySelectorAll("[data-pill-group]").forEach((track) => {
    const active = track.querySelector(".pill-tab.active") || track.querySelector(".pill-tab:not(.hidden)");
    if (active && track.offsetParent !== null) {
      positionLiquidPill(track, active, immediate);
    }
  });
  updateSidebarPill(state.activeView);
}

function initPillGroups() {
  document.querySelectorAll("[data-pill-group]").forEach((track) => {
    const active = track.querySelector(".pill-tab.active");
    if (active) positionLiquidPill(track, active, true);
  });
  window.addEventListener("resize", () => refreshAllPills(true));
}

// ==================== GLISSE SLIDERS, SPECULAR SHEEN & PAGE ANIMATIONS ====================
function updateSliderFill(slider) {
  const min = parseFloat(slider.min || "0");
  const max = parseFloat(slider.max || "100");
  const val = parseFloat(slider.value || "0");
  const pct = max > min ? ((val - min) / (max - min)) * 100 : 0;
  slider.style.setProperty("--slider-pct", `${pct.toFixed(1)}%`);
}

function initLensSliders() {
  document.querySelectorAll(".lens-control").forEach((slider) => {
    updateSliderFill(slider);
    const lift = () => slider.classList.add("is-lifting");
    const drop = () => slider.classList.remove("is-lifting");
    slider.addEventListener("input", () => updateSliderFill(slider));
    slider.addEventListener("pointerdown", lift);
    slider.addEventListener("touchstart", lift, { passive: true });
    window.addEventListener("pointerup", drop);
    window.addEventListener("touchend", drop);
  });
}

function initSpecularTracking() {
  let pending = false;
  let targetPanel = null;
  let px = 0;
  let py = 0;

  document.addEventListener(
    "pointermove",
    (e) => {
      const panel = e.target.closest(".specular-rim");
      if (!panel) return;
      targetPanel = panel;
      px = e.clientX;
      py = e.clientY;
      if (pending) return;
      pending = true;
      requestAnimationFrame(() => {
        if (targetPanel) {
          const rect = targetPanel.getBoundingClientRect();
          targetPanel.style.setProperty("--mx", `${(px - rect.left).toFixed(0)}px`);
          targetPanel.style.setProperty("--my", `${(py - rect.top).toFixed(0)}px`);
        }
        pending = false;
      });
    },
    { passive: true }
  );
}

function animateCounterFromZero(node, targetVal, suffix = "", duration = 620) {
  if (!node) return;
  const end = Number(targetVal) || 0;
  node.textContent = `0${suffix}`;
  if (end === 0) return;
  const t0 = performance.now();
  const step = (now) => {
    const p = Math.min(1, (now - t0) / duration);
    const cur = Math.round(end * easeOutCubic(p));
    node.textContent = `${cur}${suffix}`;
    if (p < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

function triggerPageCascade(containerEl, cls = "page-animating") {
  if (!containerEl) return;
  containerEl.classList.remove(cls);
  void containerEl.offsetWidth;
  containerEl.classList.add(cls);
}

// ==================== DYNAMIC SITE CONFIG (CMS) ====================
async function loadSiteConfig() {
  try {
    const res = await fetch("/api/site-config");
    if (!res.ok) return;
    const data = await res.json();
    if (data.config) {
      applySiteConfig(data.config);
    }
  } catch (_) {}
}

function applySiteConfig(cfg) {
  state.siteConfig = cfg || {};
  const siteName = cfg.site_name || "SadoAI";
  const tagline = cfg.site_tagline || "";

  document.title = `${siteName}${tagline ? ` — ${tagline}` : ""}`;
  if (el("cmsBrandName")) el("cmsBrandName").textContent = siteName;
  if (el("cmsBrandTagline")) el("cmsBrandTagline").textContent = tagline;
  if (el("cmsAuthTitle")) el("cmsAuthTitle").textContent = cfg.auth_title || siteName;
  if (el("cmsAuthSub")) el("cmsAuthSub").textContent = cfg.auth_subtitle || "";
  if (el("cmsStudioTitle")) el("cmsStudioTitle").textContent = cfg.studio_title || "Neyron Nutq Studiyasi";
  if (el("cmsStudioSub")) el("cmsStudioSub").textContent = cfg.studio_subtitle || "";
  if (el("cmsCloneTitle")) el("cmsCloneTitle").textContent = cfg.clone_title || "Zero-Shot Ovoz Klonlash";
  if (el("cmsCloneSub")) el("cmsCloneSub").textContent = cfg.clone_subtitle || "";

  const banner = el("announcementBanner");
  if (banner) {
    const btxt = (cfg.announcement_banner || "").trim();
    el("announcementText").textContent = btxt;
    banner.classList.toggle("hidden", !btxt);
  }

  const stArea = el("studioText");
  if (stArea) {
    stArea.placeholder = cfg.studio_placeholder || "";
    if (!state.studioInitialSampleApplied && !stArea.value.trim() && cfg.sample_uz) {
      stArea.value = cfg.sample_uz;
      state.studioInitialSampleApplied = true;
      updateCharAndNormalizer();
    }
  }

  // Registration toggle
  const regBtn = el("authRegisterTabBtn");
  if (regBtn) {
    regBtn.classList.toggle("hidden", cfg.allow_registration === false);
  }

  // User cloning toggle
  const isUser = state.user?.role === "user";
  el("cloneSaveToBank").disabled = isUser;
  if (isUser) el("cloneSaveToBank").checked = false;
  const hideClone = isUser && cfg.allow_user_cloning === false;
  el("navCloneItem")?.classList.toggle("hidden", hideClone);
  el("topCloneTabBtn")?.classList.toggle("hidden", hideClone);
  el("mobCloneTabBtn")?.classList.toggle("hidden", hideClone);

  // Default speed & NFE
  if (cfg.default_speed && !state.studioSpeedTouched) {
    el("studioSpeed").value = String(cfg.default_speed);
    el("speedVal").textContent = `${Number(cfg.default_speed).toFixed(2)}x`;
    updateSliderFill(el("studioSpeed"));
  }
  if (cfg.default_nfe_step && !state.studioNfeTouched) {
    el("studioNfe").value = String(cfg.default_nfe_step);
    el("nfeVal").textContent = `${cfg.default_nfe_step} qadam`;
    updateSliderFill(el("studioNfe"));
  }

  // Google OAuth section visibility & GIS initialization
  const googleEnabled = cfg.google_oauth_enabled !== false;
  el("googleAuthSection")?.classList.toggle("hidden", !googleEnabled);
  el("googleAuthWrap")?.classList.toggle("hidden", !googleEnabled);
  if (googleEnabled && cfg.google_client_id) {
    tryInitGoogleGsi(cfg.google_client_id);
  }
}

// ==================== GOOGLE OAUTH 2.0 ====================
function tryInitGoogleGsi(clientId) {
  if (!clientId || state.googleGsiInitializedFor === clientId) return;
  const attempt = () => {
    if (!window.google?.accounts?.id) return false;
    window.google.accounts.id.initialize({
      client_id: clientId,
      callback: handleGoogleGsiCredential,
      ux_mode: "popup",
    });
    const container = el("googleGsiButtonContainer");
    if (container) {
      container.innerHTML = "";
      const btnW = Math.min(340, Math.max(220, (container.parentElement?.clientWidth || 300) - 4));
      window.google.accounts.id.renderButton(container, {
        theme: "filled_black",
        size: "large",
        shape: "pill",
        width: btnW,
        text: "continue_with",
      });
      el("googleLoginBtn")?.classList.add("hidden");
    }
    state.googleGsiInitializedFor = clientId;
    return true;
  };
  if (!attempt()) {
    setTimeout(attempt, 900);
  }
}

async function handleGoogleGsiCredential(response) {
  if (!response?.credential) return;
  await runAuthVerification(
    "/api/auth/google/token",
    { credential: response.credential },
    "Google hisobi tekshirilmoqda..."
  );
}

function handleGoogleFallbackClick() {
  const clientId = (state.siteConfig.google_client_id || "").trim();
  if (!clientId) {
    const callbackUri = `${window.location.origin}/api/auth/google/callback`;
    openGlassModal(
      "Google OAuth 2.0 ni ulash",
      `
      <p class="card-hint">Google rasmiy kirish oynasi ishlashi uchun <strong>Google Cloud Console</strong> dan olingan Client ID ni kiriting:</p>
      <div class="glass-inner oauth-callback-hint">
        1. Superadmin sifatida kiring → <strong>Admin Markazi → Sayt Boshqaruvi (CMS)</strong><br/>
        2. <code>Google Client ID</code> maydoniga <code>...apps.googleusercontent.com</code> ID ni joylang.<br/>
        3. Redirect URI sifatida quyidagini qo'shing:<br/>
        <code>${escapeHtml(callbackUri)}</code>
      </div>
      <button type="button" class="liquid-primary-btn mt-8" onclick="document.getElementById('glassModalBackdrop').classList.add('hidden')">Tushunarli</button>
      `
    );
    return;
  }
  if (window.google?.accounts?.id) {
    window.google.accounts.id.prompt();
  } else {
    window.location.href = "/api/auth/google/start";
  }
}

// ==================== AUTH STAGE & SESSION ====================
function activateAuthMode(mode, updateUrl = true) {
  const resolved = mode === "register" && state.siteConfig.allow_registration !== false ? "register" : "login";
  const tabsTrack = el("authTabs");
  if (tabsTrack) {
    const btn = tabsTrack.querySelector(`.pill-tab[data-auth-mode="${resolved}"]`);
    tabsTrack.querySelectorAll(".pill-tab").forEach((b) => b.classList.toggle("active", b === btn));
    if (btn) positionLiquidPill(tabsTrack, btn);
  }
  el("loginForm").classList.toggle("hidden", resolved !== "login");
  el("registerForm").classList.toggle("hidden", resolved === "login");
  if (updateUrl) {
    syncBrowserUrl(resolved === "register" ? "/register" : "/login");
  }
}

function setupAuthListeners() {
  const tabsTrack = el("authTabs");
  if (tabsTrack) {
    tabsTrack.querySelectorAll(".pill-tab").forEach((btn) => {
      btn.addEventListener("click", () => {
        activateAuthMode(btn.dataset.authMode, true);
      });
    });
  }

  el("loginForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const email = el("loginEmail").value.trim();
    const password = el("loginPassword").value;
    if (!email || !password) return;
    await runAuthVerification("/api/auth/login", { email, password }, "Kirilmoqda...");
  });

  el("registerForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const full_name = el("regName").value.trim();
    const email = el("regEmail").value.trim();
    const password = el("regPassword").value;
    if (!full_name || !email || password.length < 6) {
      showToast("Ism, email va kamida 6 belgili parol kiriting", "error");
      return;
    }
    await runAuthVerification(
      "/api/auth/register",
      { full_name, email, password },
      "Hisob yaratilmoqda..."
    );
  });

  el("googleLoginBtn").addEventListener("click", handleGoogleFallbackClick);

  el("logoutBtn").addEventListener("click", async () => {
    try {
      await fetch("/api/auth/logout", { method: "POST", credentials: "same-origin" });
    } catch (_) {}
    setStoredToken("");
    stopPlayer();
    state.user = null;
    if (state.trainPollTimer) {
      clearInterval(state.trainPollTimer);
      state.trainPollTimer = null;
    }
    closeMobileDrawer();
    el("appShell").classList.add("hidden");
    el("mobileBottomNav")?.classList.add("hidden");
    el("authStage").classList.remove("hidden");
    el("authVerifyOverlay").classList.add("hidden");
    activateAuthMode("login", true);
    setTimeout(() => refreshAllPills(true), 40);
    showToast("Tizimdan chiqildi");
  });
}

async function runAuthVerification(endpoint, payload, pendingText) {
  const overlay = el("authVerifyOverlay");
  const orb = el("authVerifyOrb");
  const spinner = orb.querySelector(".spinner-ring");
  const check = orb.querySelector(".verify-check");
  const label = el("authVerifyLabel");
  const chips = el("authVerifiedChips");

  orb.classList.remove("verified");
  spinner.classList.remove("hidden");
  check.classList.add("hidden");
  chips?.classList.add("hidden");
  label.textContent = pendingText;
  overlay.classList.remove("hidden");

  try {
    const res = await fetch(endpoint, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || "Kirish rad etildi");
    }
    if (data.token) {
      setStoredToken(data.token);
    }

    orb.classList.add("verified");
    spinner.classList.add("hidden");
    check.classList.remove("hidden");
    chips?.classList.remove("hidden");
    label.textContent = `Xush kelibsiz, ${data.user.full_name || data.user.email}!`;

    await new Promise((r) => setTimeout(r, 780));
    const intended = state.intendedRoute || { view: "studio", subtab: null };
    state.intendedRoute = null;
    await enterWorkspace(data.user, intended);
  } catch (err) {
    overlay.classList.add("hidden");
    showToast(err.message, "error");
  }
}

function handleUnauthorized() {
  setStoredToken("");
  if (!state.user) return;
  state.user = null;
  closeMobileDrawer();
  el("appShell").classList.add("hidden");
  el("mobileBottomNav")?.classList.add("hidden");
  el("authStage").classList.remove("hidden");
  el("authVerifyOverlay").classList.add("hidden");
  activateAuthMode("login", true);
  setTimeout(() => refreshAllPills(true), 40);
}

function applyUserIdentity(user) {
  state.user = user;
  const role = user.role || "user";
  const isAdmin = role === "admin" || role === "superadmin";

  const av = el("userAvatarInitials");
  if (user.avatar_url) {
    av.innerHTML = `<img src="${escapeHtml(user.avatar_url)}" alt="" />`;
  } else {
    av.textContent = initialsOf(user.full_name || user.email);
  }
  el("userDisplayName").textContent = user.full_name || user.email;

  const badge = el("userRoleBadge");
  badge.className = `role-badge ${role}`;
  badge.textContent = role === "superadmin" ? "SUPERADMIN" : role === "admin" ? "ADMIN" : "USER";

  el("topbarRoleChip").textContent =
    role === "superadmin" ? "👑 SUPERADMIN" : role === "admin" ? "🛡️ ADMIN" : "👤 USER";

  document.querySelectorAll(".admin-only").forEach((node) => {
    node.classList.toggle("hidden", !isAdmin);
  });

  applySiteConfig(state.siteConfig);
}

async function enterWorkspace(user, initialRoute = null) {
  applyUserIdentity(user);
  el("authStage").classList.add("hidden");
  el("authVerifyOverlay").classList.add("hidden");
  el("appShell").classList.remove("hidden");
  el("mobileBottomNav")?.classList.remove("hidden");

  await Promise.all([loadHealth(), loadVoices(), loadHistory()]);
  const isAdmin = user.role === "admin" || user.role === "superadmin";
  if (isAdmin) {
    loadAdminData();
  }

  let targetView = initialRoute?.view || "studio";
  if (targetView === "admin" && !isAdmin) {
    targetView = "studio";
  }
  if (targetView === "admin" && initialRoute?.subtab) {
    activateAdminSubtab(initialRoute.subtab, false);
  }
  const replaceInitial = window.location.pathname === "/" || window.location.pathname === "/login" || window.location.pathname === "/register";
  switchView(targetView, { updateUrl: true, replaceUrl: replaceInitial, subtab: initialRoute?.subtab });
  setTimeout(() => refreshAllPills(true), 60);
}

async function checkInitialSession() {
  // Capture token fragment from Google OAuth callback if present
  if (window.location.hash.startsWith("#tok=")) {
    const oauthTok = decodeURIComponent(window.location.hash.slice(5));
    if (oauthTok) setStoredToken(oauthTok);
    window.history.replaceState({}, "", window.location.pathname + window.location.search);
  }

  const requestedRoute = parseRouteFromPath(window.location.pathname);

  const params = new URLSearchParams(window.location.search);
  if (params.get("oauth_error")) {
    showToast("Google OAuth xatosi: " + params.get("oauth_error"), "error");
    window.history.replaceState({}, "", window.location.pathname);
  } else if (params.get("oauth_success")) {
    window.history.replaceState({}, "", window.location.pathname);
  }

  await Promise.all([loadSiteConfig(), loadHealth()]);

  try {
    const tok = getStoredToken();
    const hdrs = tok ? { Authorization: `Bearer ${tok}` } : {};
    const res = await fetch("/api/auth/me", { credentials: "same-origin", headers: hdrs });
    if (res.ok) {
      const data = await res.json();
      if (data.user) {
        await enterWorkspace(data.user, requestedRoute);
        return;
      }
    }
  } catch (_) {}

  // Unauthenticated: remember deep-link if user navigated to e.g. /admin or /voices
  if (!requestedRoute.authMode && window.location.pathname !== "/") {
    state.intendedRoute = requestedRoute;
  }
  el("authStage").classList.remove("hidden");
  el("appShell").classList.add("hidden");
  const authMode = requestedRoute.authMode || "login";
  activateAuthMode(authMode, false);
  syncBrowserUrl(authMode === "register" ? "/register" : "/login", true);
  setTimeout(() => refreshAllPills(true), 60);
}

// ==================== SIDEBAR, HAMBURGER DRAWER & MOBILE NAV ====================
function openMobileDrawer() {
  const shell = el("appShell");
  if (!shell) return;
  shell.classList.add("drawer-open");
  el("hamburgerBtn")?.setAttribute("aria-expanded", "true");
  document.body.style.overflow = "hidden";
  setTimeout(() => updateSidebarPill(state.activeView), 60);
}

function closeMobileDrawer() {
  const shell = el("appShell");
  if (!shell) return;
  shell.classList.remove("drawer-open");
  el("hamburgerBtn")?.setAttribute("aria-expanded", "false");
  document.body.style.overflow = "";
}

function toggleMobileDrawer() {
  const shell = el("appShell");
  if (!shell) return;
  if (shell.classList.contains("drawer-open")) {
    closeMobileDrawer();
  } else {
    openMobileDrawer();
  }
}

function updateSidebarPill(viewName) {
  const pill = el("sidebarActivePill");
  const activeBtn = document.querySelector(`.nav-item[data-view="${viewName}"]`);
  if (!pill || !activeBtn || activeBtn.offsetParent === null) return;
  pill.style.height = `${activeBtn.offsetHeight}px`;
  pill.style.transform = `translate3d(0px, ${activeBtn.offsetTop}px, 0px)`;
}

function setupNavigation() {
  const toggleBtn = el("sidebarToggleBtn");
  const toggleIcon = el("sidebarToggleIcon");
  const shell = el("appShell");

  toggleBtn.addEventListener("click", () => {
    const collapsed = shell.classList.toggle("sidebar-collapsed");
    toggleIcon.textContent = collapsed ? "›" : "‹";
    setTimeout(() => updateSidebarPill(state.activeView), 220);
  });

  // Mobile / Tablet Hamburger Drawer controls
  el("hamburgerBtn")?.addEventListener("click", toggleMobileDrawer);
  el("drawerBackdrop")?.addEventListener("click", closeMobileDrawer);
  el("sidebarMobileCloseBtn")?.addEventListener("click", closeMobileDrawer);

  window.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      closeMobileDrawer();
      closeGlassModal();
    }
  });

  window.addEventListener("resize", () => {
    if (window.innerWidth > 1024) {
      closeMobileDrawer();
    }
  });

  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => {
      closeMobileDrawer();
      switchView(btn.dataset.view);
    });
  });

  document.querySelectorAll("#mobileBottomNav .mnav-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      closeMobileDrawer();
      switchView(btn.dataset.view);
    });
  });

  const topTrack = el("topbarRoutePills");
  if (topTrack) {
    topTrack.querySelectorAll(".pill-tab").forEach((btn) => {
      btn.addEventListener("click", () => switchView(btn.dataset.view));
    });
  }

  const admTrack = el("adminSubTabs");
  if (admTrack) {
    admTrack.querySelectorAll(".pill-tab").forEach((btn) => {
      btn.addEventListener("click", () => {
        activateAdminSubtab(btn.dataset.subtab, true);
      });
    });
  }

  // Browser Back / Forward History Navigation
  window.addEventListener("popstate", () => {
    const route = parseRouteFromPath(window.location.pathname);
    if (!state.user) {
      activateAuthMode(route.authMode || "login", false);
      return;
    }
    if (route.view === "admin" && route.subtab) {
      activateAdminSubtab(route.subtab, false);
    }
    switchView(route.view, { updateUrl: false, subtab: route.subtab });
  });
}

function activateAdminSubtab(targetSub, updateUrl = true) {
  const admTrack = el("adminSubTabs");
  state.activeAdminSubtab = targetSub;
  if (admTrack) {
    const activeBtn = admTrack.querySelector(`.pill-tab[data-subtab="${targetSub}"]`);
    admTrack.querySelectorAll(".pill-tab").forEach((b) => b.classList.toggle("active", b === activeBtn));
    if (activeBtn) positionLiquidPill(admTrack, activeBtn);
  }
  document.querySelectorAll(".admin-subtab").forEach((tab) => {
    const isMatch = tab.id === `subtab-${targetSub}`;
    tab.classList.toggle("active", isMatch);
    if (isMatch) triggerPageCascade(tab, "subtab-animating");
  });

  if (updateUrl && state.activeView === "admin") {
    syncBrowserUrl(buildPathForView("admin", targetSub));
  }
  requestAnimationFrame(() => refreshAllPills(true));
  if (targetSub === "adm-analytics" && state.lastOverview) {
    renderAdminAnalytics(state.lastOverview);
  } else if (targetSub === "adm-cms") {
    loadAdminSiteConfigForm();
  }
}

function switchView(viewName, opts = {}) {
  const { updateUrl = true, replaceUrl = false, subtab = null } = opts;
  if (viewName === "admin") {
    const role = state.user?.role;
    if (role !== "admin" && role !== "superadmin") {
      showToast("Admin markazi faqat administratorlar uchun!", "error");
      if (updateUrl) syncBrowserUrl("/studio", true);
      return;
    }
  }

  state.activeView = viewName;
  if (updateUrl) {
    syncBrowserUrl(buildPathForView(viewName, subtab || state.activeAdminSubtab), replaceUrl);
  }
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === viewName);
  });
  document.querySelectorAll("#mobileBottomNav .mnav-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === viewName);
  });

  let activeSection = null;
  document.querySelectorAll(".view").forEach((sec) => {
    const isTarget = sec.id === `view-${viewName}`;
    sec.classList.toggle("active", isTarget);
    if (isTarget) activeSection = sec;
  });

  if (activeSection) {
    triggerPageCascade(activeSection, "page-animating");
  }

  const topTrack = el("topbarRoutePills");
  if (topTrack) {
    const activeTop = topTrack.querySelector(`.pill-tab[data-view="${viewName}"]`);
    topTrack.querySelectorAll(".pill-tab").forEach((b) => {
      b.classList.toggle("active", b.dataset.view === viewName);
    });
    if (activeTop) positionLiquidPill(topTrack, activeTop);
  }
  updateSidebarPill(viewName);

  const titles = {
    studio: state.siteConfig.studio_title || "Neyron Nutq Studiyasi",
    voices: "Ovozlar Banki",
    clone: state.siteConfig.clone_title || "Zero-Shot Ovoz Klonlash",
    history: "Tarix va Yaratilgan Fayllar",
    admin: "SadoAI Boshqaruv Markazi",
  };
  el("topbarTitle").textContent = titles[viewName] || "SadoAI";
  requestAnimationFrame(() => refreshAllPills(true));

  if (viewName === "voices") renderVoiceGallery();
  if (viewName === "history") loadHistory();
  if (viewName === "admin") loadAdminData();
}

// ==================== SYSTEM HEALTH ====================
async function loadHealth() {
  try {
    const res = await fetch("/api/health");
    const data = await res.json();

    const gpuShort = data.gpu_name
      ? data.gpu_name.replace("NVIDIA GeForce ", "")
      : data.device?.toUpperCase() || "CPU";

    if (el("authHardwareText")) {
      el("authHardwareText").textContent = data.cuda_available
        ? `GPU Onlayn · ${gpuShort}`
        : `CPU Rejimi (${data.cpu_count || 1} yadro)`;
    }
    if (el("statusDeviceText")) {
      el("statusDeviceText").textContent = data.cuda_available ? `GPU: ${gpuShort}` : "CPU rejimi";
    }
    if (el("topbarDeviceChip")) {
      el("topbarDeviceChip").textContent = data.cuda_available ? gpuShort : "CPU";
    }
    if (el("topbarEngineBadge")) {
      el("topbarEngineBadge").textContent = data.active_model || "";
    }
    if (el("statusModelName")) {
      el("statusModelName").textContent = data.active_model || "auto-trilingual";
    }
    if (el("statusRamText") && data.ram) {
      el("statusRamText").textContent = `RAM: ${data.ram.used_gb} / ${data.ram.total_gb} GB`;
    }
    if (el("modelDot")) {
      el("modelDot").className = `status-dot ${data.model_status === "error" ? "error" : "ready"}`;
    }
  } catch (_) {}
}

// ==================== VOICES & STUDIO ====================
async function loadVoices() {
  try {
    const res = await fetch("/api/voices");
    const data = await res.json();
    state.voices = data.voices || [];

    if (el("navVoiceCount")) {
      animateCounterFromZero(el("navVoiceCount"), state.voices.length, "", 420);
    }
    populateStudioVoiceSelect();
    renderVoiceGallery();
    renderAdminVoicesList();
  } catch (_) {
    showToast("Ovozlarni yuklashda xatolik", "error");
  }
}

function populateStudioVoiceSelect() {
  const select = el("studioVoiceSelect");
  if (!select) return;
  const prev = select.value;

  const grouped = { uz: [], ru: [], en: [] };
  state.voices.forEach((v) => {
    const bucket = grouped[v.native_lang] ? v.native_lang : "uz";
    grouped[bucket].push(v);
  });

  select.innerHTML = "";
  const groupLabels = {
    uz: "🇺🇿 O'zbekcha diktorlar",
    ru: "🇷🇺 Ruscha diktorlar",
    en: "🇬🇧 Inglizcha diktorlar",
  };

  Object.entries(grouped).forEach(([lang, items]) => {
    if (!items.length) return;
    const og = document.createElement("optgroup");
    og.label = groupLabels[lang];
    items.forEach((v) => {
      const opt = document.createElement("option");
      opt.value = v.id;
      opt.textContent = `${v.gender === "female" ? "👩" : "👨"} ${v.name}`;
      og.appendChild(opt);
    });
    select.appendChild(og);
  });

  if (prev && state.voices.some((v) => v.id === prev)) {
    select.value = prev;
  }
  updateSelectedVoiceCard();
}

function updateSelectedVoiceCard() {
  const id = el("studioVoiceSelect")?.value;
  const v = state.voices.find((item) => item.id === id);
  if (!v) return;

  const avatar = el("selectedVoiceAvatar");
  avatar.className = `voice-avatar ${v.gender === "female" ? "female" : "male"}`;
  avatar.textContent = v.gender === "female" ? "👩" : "👨";
  el("selectedVoiceName").textContent = v.name;
  el("selectedVoiceMeta").textContent = `${(v.native_lang || "uz").toUpperCase()} · ${
    v.gender === "female" ? "Ayol ovozi" : "Erkak ovozi"
  }${v.duration ? ` · ${v.duration.toFixed(1)}s` : ""}`;
}

function setupStudioListeners() {
  el("studioVoiceSelect").addEventListener("change", updateSelectedVoiceCard);

  el("previewSelectedVoiceBtn").addEventListener("click", () => {
    const v = state.voices.find((item) => item.id === el("studioVoiceSelect").value);
    if (v?.sample_url) {
      playInDock(v.sample_url, v.name, `Namuna · ${(v.native_lang || "").toUpperCase()}`);
    } else {
      showToast("Bu ovozda audio namuna topilmadi", "error");
    }
  });

  document.querySelectorAll(".sample-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      const lg = chip.dataset.sampleLang;
      const map = {
        uz: state.siteConfig.sample_uz,
        ru: state.siteConfig.sample_ru,
        en: state.siteConfig.sample_en,
      };
      if (map[lg]) {
        el("studioText").value = map[lg];
        updateCharAndNormalizer();
      }
    });
  });

  const langTrack = el("studioLangPills");
  langTrack.querySelectorAll(".pill-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      langTrack.querySelectorAll(".pill-tab").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      positionLiquidPill(langTrack, btn);
      state.selectedLang = btn.dataset.lang;
      updateCharAndNormalizer();
    });
  });

  let normDebounce = null;
  el("studioText").addEventListener("input", () => {
    clearTimeout(normDebounce);
    normDebounce = setTimeout(updateCharAndNormalizer, 240);
  });

  el("toggleNormalizerBtn").addEventListener("click", () => {
    el("normalizerDrawer").classList.toggle("hidden");
    updateCharAndNormalizer();
  });

  el("studioSpeed").addEventListener("input", (e) => {
    state.studioSpeedTouched = true;
    el("speedVal").textContent = `${Number(e.target.value).toFixed(2)}x`;
  });
  el("studioNfe").addEventListener("input", (e) => {
    state.studioNfeTouched = true;
    el("nfeVal").textContent = `${e.target.value} qadam`;
  });

  el("generateBtn").addEventListener("click", runSynthesis);
}

async function updateCharAndNormalizer() {
  const txt = el("studioText").value;
  el("charCounter").textContent = `${txt.length} belgi`;
  if (!txt.trim()) {
    el("detectedLangBadge").textContent = "Aniqlangan: —";
    el("normalizedPreview").textContent = "—";
    return;
  }
  try {
    const res = await fetch("/api/normalize", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: txt, lang: state.selectedLang }),
    });
    const data = await res.json();
    el("detectedLangBadge").textContent = `Aniqlangan: ${(data.detected_lang || "uz").toUpperCase()}`;
    el("normalizedPreview").textContent = data.normalized || txt;
  } catch (_) {}
}

async function runSynthesis() {
  if (state.isSynthesizing) return;
  const text = el("studioText").value.trim();
  const voice_id = el("studioVoiceSelect").value;
  if (!text) {
    showToast("Avval matn kiriting!", "error");
    return;
  }
  if (!voice_id) {
    showToast("Avval diktor ovozini tanlang!", "error");
    return;
  }

  state.isSynthesizing = true;
  const btn = el("generateBtn");
  btn.disabled = true;
  el("generateBtnText").textContent = "⏳ Sintez qilinmoqda...";
  el("studioProgress").classList.remove("hidden");
  el("studioProgressText").textContent = "Matn normallashtirilmoqda va neyron model ishga tushmoqda...";

  try {
    const res = await apiFetch("/api/synthesize", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        text,
        voice_id,
        lang: state.selectedLang,
        speed: parseFloat(el("studioSpeed").value),
        nfe_step: parseInt(el("studioNfe").value, 10),
        seed: parseInt(el("studioSeed").value || "42", 10),
        engine: el("studioEngineSelect")?.value || "omnivoice",
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Sintez boshlanmadi");

    const result = await pollJob(data.job_id, (job) => {
      const stage = job.stage || (job.status === "queued" ? "Navbatda kutilmoqda..." : "Neyron model nutq yaratmoqda...");
      el("studioProgressText").textContent = `${stage} (${job.elapsed_sec || 0}s)`;
    });

    const v = state.voices.find((x) => x.id === voice_id);
    const dur = result.duration_sec ?? 0;
    const rtf = dur > 0 && result.elapsed_sec ? (result.elapsed_sec / dur).toFixed(2) : "—";
    playInDock(
      result.audio_url,
      `${v?.name || voice_id} (${(result.detected_lang || "").toUpperCase()})`,
      `${dur}s · RTF ${rtf}`
    );
    showToast(`Tayyor! (${dur}s audio yaratildi)`);
    loadHistory();
  } catch (err) {
    if (err.status !== 401) showToast(err.message, "error");
  } finally {
    state.isSynthesizing = false;
    btn.disabled = false;
    el("generateBtnText").textContent = "✨ Ovozni Yaratish (Sintez)";
    el("studioProgress").classList.add("hidden");
  }
}

// ==================== VOICE GALLERY ====================
function setupVoiceGalleryListeners() {
  el("voiceSearchInput").addEventListener("input", (e) => {
    state.searchFilter = e.target.value.toLowerCase().trim();
    renderVoiceGallery();
  });

  const gTrack = el("voiceGenderFilter");
  gTrack.querySelectorAll(".pill-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      gTrack.querySelectorAll(".pill-tab").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      positionLiquidPill(gTrack, btn);
      state.genderFilter = btn.dataset.gender;
      renderVoiceGallery();
    });
  });

  const lTrack = el("voiceLangFilter");
  lTrack.querySelectorAll(".pill-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      lTrack.querySelectorAll(".pill-tab").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      positionLiquidPill(lTrack, btn);
      state.langFilter = btn.dataset.lang;
      renderVoiceGallery();
    });
  });
}

function renderVoiceGallery() {
  const grid = el("voiceGalleryGrid");
  if (!grid) return;

  const filtered = state.voices.filter((v) => {
    if (state.genderFilter !== "all" && v.gender !== state.genderFilter) return false;
    if (state.langFilter !== "all" && v.native_lang !== state.langFilter) return false;
    if (state.searchFilter) {
      const hay = `${v.name} ${v.description || ""} ${v.native_lang}`.toLowerCase();
      if (!hay.includes(state.searchFilter)) return false;
    }
    return true;
  });

  if (!filtered.length) {
    grid.innerHTML = `<div class="glass-panel" style="grid-column:1/-1;text-align:center;color:var(--text-muted)">Mos ovoz topilmadi.</div>`;
    return;
  }

  grid.innerHTML = filtered
    .map(
      (v, idx) => `
      <div class="glass-panel specular-rim voice-card" style="animation: cardCascade 0.42s var(--ease-spring) ${(idx % 8) * 35}ms backwards">
        <div class="voice-card-head">
          <div class="voice-avatar ${v.gender === "female" ? "female" : "male"}">
            ${v.gender === "female" ? "👩" : "👨"}
          </div>
          <div class="voice-info">
            <div class="voice-name">${escapeHtml(v.name)}</div>
            <div class="voice-sub">${LANG_FLAGS[v.native_lang] || escapeHtml(v.native_lang)} · ${
        v.gender === "female" ? "Ayol" : "Erkak"
      }</div>
          </div>
        </div>
        <div class="voice-tags">
          ${(v.tags || []).slice(0, 3).map((t) => `<span class="tag-chip">${escapeHtml(t)}</span>`).join("")}
          ${v.duration ? `<span class="tag-chip">${v.duration.toFixed(1)}s</span>` : ""}
        </div>
        <div class="voice-quote">"${escapeHtml(v.ref_text || v.description || "")}"</div>
        <div class="voice-card-actions">
          <button class="glass-btn sm lens-press" onclick="previewVoice('${escapeHtml(v.id)}')">▶ Namuna</button>
          <button class="glass-btn sm lens-press" onclick="useVoiceInStudio('${escapeHtml(v.id)}')">✨ Tanlash</button>
        </div>
      </div>`
    )
    .join("");
}

window.previewVoice = function (voiceId) {
  const v = state.voices.find((x) => x.id === voiceId);
  if (v?.sample_url) {
    playInDock(v.sample_url, v.name, "Ovoz namunasi");
  } else {
    showToast("Audio namuna mavjud emas", "error");
  }
};

window.useVoiceInStudio = function (voiceId) {
  el("studioVoiceSelect").value = voiceId;
  updateSelectedVoiceCard();
  switchView("studio");
  showToast("Diktor studiyada tanlandi");
};

// ==================== MIC RECORDER HELPER ====================
function createMicRecorder({ canvasId, statusId, timerId, startBtnId, stopBtnId, previewWrapId, previewAudioId, onRecorded }) {
  let mediaRecorder = null;
  let chunks = [];
  let stream = null;
  let animId = null;
  let timerInt = null;
  let startTime = 0;

  const startBtn = el(startBtnId);
  const stopBtn = el(stopBtnId);
  const statusEl = el(statusId);
  const timerEl = el(timerId);
  const canvas = el(canvasId);

  startBtn.addEventListener("click", async () => {
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const ctx = new (window.AudioContext || window.webkitAudioContext)();
      const src = ctx.createMediaStreamSource(stream);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 64;
      src.connect(analyser);

      const dataArr = new Uint8Array(analyser.frequencyBinCount);
      const c2d = canvas.getContext("2d");

      const draw = () => {
        animId = requestAnimationFrame(draw);
        analyser.getByteFrequencyData(dataArr);
        c2d.clearRect(0, 0, canvas.width, canvas.height);
        const bw = canvas.width / dataArr.length;
        for (let i = 0; i < dataArr.length; i++) {
          const h = (dataArr[i] / 255) * (canvas.height - 4);
          const grad = c2d.createLinearGradient(0, canvas.height - h, 0, canvas.height);
          grad.addColorStop(0, "#c8f542");
          grad.addColorStop(1, "#f59e0b");
          c2d.fillStyle = grad;
          c2d.fillRect(i * bw + 1, canvas.height - h, Math.max(2, bw - 3), h);
        }
      };
      draw();

      chunks = [];
      mediaRecorder = new MediaRecorder(stream);
      mediaRecorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunks.push(ev.data);
      };
      mediaRecorder.onstop = () => {
        cancelAnimationFrame(animId);
        clearInterval(timerInt);
        stream.getTracks().forEach((t) => t.stop());
        ctx.close();

        const blob = new Blob(chunks, { type: "audio/webm" });
        el(previewAudioId).src = URL.createObjectURL(blob);
        el(previewWrapId).classList.remove("hidden");
        onRecorded(blob);

        statusEl.textContent = "Saqlandi";
        statusEl.classList.remove("recording");
        startBtn.classList.remove("hidden");
        stopBtn.classList.add("hidden");
      };

      mediaRecorder.start();
      startTime = Date.now();
      statusEl.textContent = "Yozilmoqda...";
      statusEl.classList.add("recording");
      startBtn.classList.add("hidden");
      stopBtn.classList.remove("hidden");

      timerInt = setInterval(() => {
        const sec = Math.floor((Date.now() - startTime) / 1000);
        const mm = String(Math.floor(sec / 60)).padStart(2, "0");
        const ss = String(sec % 60).padStart(2, "0");
        timerEl.textContent = `${mm}:${ss}`;
      }, 250);
    } catch (err) {
      showToast("Mikrofonga ruxsat berilmadi: " + err.message, "error");
    }
  });

  stopBtn.addEventListener("click", () => {
    if (mediaRecorder && mediaRecorder.state !== "inactive") {
      mediaRecorder.stop();
    }
  });
}

// ==================== ZERO-SHOT CLONE ====================
function setupCloneListeners() {
  createMicRecorder({
    canvasId: "cloneMicCanvas",
    statusId: "cloneRecStatus",
    timerId: "cloneRecTimer",
    startBtnId: "cloneRecStartBtn",
    stopBtnId: "cloneRecStopBtn",
    previewWrapId: "cloneAudioPreviewWrap",
    previewAudioId: "clonePreviewAudio",
    onRecorded: (blob) => {
      el("cloneConsent").checked = false;
      state.cloneBlob = blob;
    },
  });

  el("cloneFileInput").addEventListener("change", (e) => {
    const f = e.target.files?.[0];
    if (!f) return;
    el("cloneConsent").checked = false;
    state.cloneBlob = f;
    el("clonePreviewAudio").src = URL.createObjectURL(f);
    el("cloneAudioPreviewWrap").classList.remove("hidden");
  });

  el("cloneSaveToBank").addEventListener("change", (e) => {
    el("cloneSaveFields").classList.toggle("hidden", !e.target.checked);
  });

  el("cloneSpeed").addEventListener("input", (e) => {
    el("cloneSpeedVal").textContent = `${Number(e.target.value).toFixed(2)}x`;
  });
  el("cloneNfe").addEventListener("input", (e) => {
    el("cloneNfeVal").textContent = e.target.value;
  });

  el("cloneRunBtn").addEventListener("click", runClone);
}

async function runClone() {
  if (state.isCloning) return;
  if (!el("cloneConsent").checked) return showToast("Ovoz egasining roziligini tasdiqlang", "error");
  const refText = el("cloneRefText").value.trim();
  const targetText = el("cloneTargetText").value.trim();
  if (!state.cloneBlob) {
    showToast("Avval mikrofondan yozing yoki audio fayl yuklang", "error");
    return;
  }
  if (!refText || !targetText) {
    showToast("Namuna transkripti va yangi matnni kiriting", "error");
    return;
  }

  state.isCloning = true;
  const btn = el("cloneRunBtn");
  btn.disabled = true;
  el("cloneBtnText").textContent = "⏳ Ovoz klonlanmoqda...";
  el("cloneProgress").classList.remove("hidden");

  try {
    const fd = new FormData();
    fd.append("audio", state.cloneBlob, state.cloneBlob.name || "clone_ref.webm");
    fd.append("ref_text", refText);
    fd.append("target_text", targetText);
    fd.append("consent", "true");
    fd.append("lang", "auto");
    fd.append("speed", el("cloneSpeed").value);
    fd.append("nfe_step", el("cloneNfe").value);
    fd.append("engine", el("cloneEngineSelect")?.value || "omnivoice");
    const save = el("cloneSaveToBank").checked;
    fd.append("save_to_bank", String(save));
    if (save) {
      fd.append("new_voice_name", el("cloneNewVoiceName").value.trim() || "Mening Ovozim");
      fd.append("new_voice_gender", el("cloneNewVoiceGender").value);
      fd.append("new_voice_lang", el("cloneNewVoiceLang").value);
    }

    const res = await apiFetch("/api/clone", { method: "POST", body: fd });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Klonlash xatosi");

    const result = await pollJob(data.job_id, (job) => {
      const stage = job.stage || (job.status === "queued" ? "Navbatda kutilmoqda..." : "Ovoz tembri ko'chirilmoqda...");
      el("cloneProgressText").textContent = `${stage} (${job.elapsed_sec || 0}s)`;
    });

    const dur = result.duration_sec ?? 0;
    playInDock(result.audio_url, "Klonlangan Ovoz", `${dur}s · ${(result.detected_lang || "").toUpperCase()}`);
    showToast("Klonlangan nutq tayyor!");
    if (save) await loadVoices();
    loadHistory();
  } catch (err) {
    if (err.status !== 401) showToast(err.message, "error");
  } finally {
    state.isCloning = false;
    btn.disabled = false;
    el("cloneBtnText").textContent = "🧬 Klonlash va Gapirtirish";
    el("cloneProgress").classList.add("hidden");
  }
}

// ==================== JOB POLLING & HISTORY ====================
async function pollJob(jobId, onTick) {
  while (true) {
    await new Promise((r) => setTimeout(r, 850));
    const res = await apiFetch(`/api/jobs/${jobId}`);
    const job = await res.json();
    if (onTick) onTick(job);
    if (job.status === "done") return job;
    if (job.status === "error") throw new Error(job.error || "Sintez jarayonida xatolik");
  }
}

async function loadHistory() {
  const list = el("historyList");
  if (!list || !state.user) return;
  try {
    const res = await apiFetch("/api/history");
    const data = await res.json();
    const items = data.items || [];
    if (!items.length) {
      list.innerHTML = `<div class="list-row"><div class="list-row-info"><div class="list-row-title">Hozircha yaratilgan audio fayllar yo'q</div><div class="list-row-sub">Ovoz studiyasida birinchi nutqni sintez qiling.</div></div></div>`;
      return;
    }

    list.innerHTML = items
      .map(
        (item, idx) => `
      <div class="list-row" style="animation: cardCascade 0.36s var(--ease-spring) ${(idx % 10) * 28}ms backwards">
        <div class="list-row-info">
          <div class="list-row-title">🔊 ${escapeHtml(item.filename)}</div>
          <div class="list-row-sub">${item.duration ? `${item.duration}s · ` : ""}${item.size_kb} KB · ${escapeHtml(formatTs(item.created_at))}</div>
        </div>
        <div class="list-row-actions">
          <button class="glass-btn sm lens-press" onclick="playInDock('${escapeHtml(item.audio_url)}', '${escapeHtml(item.filename)}', '${item.size_kb} KB')">▶ Eshitish</button>
          <a class="glass-btn sm" href="${escapeHtml(withAuthUrl(item.audio_url))}" download>⬇</a>
          <button class="glass-btn sm danger-soft" onclick="deleteHistoryFile('${escapeHtml(item.filename)}')">🗑️</button>
        </div>
      </div>`
      )
      .join("");
  } catch (err) {
    if (err.status !== 401) showToast("Tarixni yuklab bo'lmadi", "error");
  }
}

window.deleteHistoryFile = async function (filename) {
  try {
    const res = await apiFetch(`/api/outputs/${encodeURIComponent(filename)}`, { method: "DELETE" });
    if (!res.ok) throw new Error("O'chirib bo'lmadi");
    showToast("Audio fayl o'chirildi");
    loadHistory();
  } catch (err) {
    if (err.status !== 401) showToast(err.message, "error");
  }
};

// ==================== EXECUTIVE ADMIN CENTER (ANALYTICS + USERS + CMS + VOICES + TRAIN) ====================
function setupAdminListeners() {
  el("refreshHistoryBtn").addEventListener("click", loadHistory);
  el("refreshAdminBtn").addEventListener("click", loadAdminData);
  el("addAdminBtn").addEventListener("click", createAccountFromAdmin);
  el("saveSiteConfigBtn").addEventListener("click", saveAdminSiteConfig);

  // User search & filter pills
  el("userMgmtSearch").addEventListener("input", (e) => {
    state.userSearch = e.target.value.toLowerCase().trim();
    renderAdminUsersList();
  });

  const ufTrack = el("userRoleFilterPills");
  if (ufTrack) {
    ufTrack.querySelectorAll(".pill-tab").forEach((btn) => {
      btn.addEventListener("click", () => {
        ufTrack.querySelectorAll(".pill-tab").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        positionLiquidPill(ufTrack, btn);
        state.userFilter = btn.dataset.ufilter;
        renderAdminUsersList();
      });
    });
  }

  // Admin Voice Recorder & CRUD
  createMicRecorder({
    canvasId: "admMicCanvas",
    statusId: "admRecStatus",
    timerId: "admRecTimer",
    startBtnId: "admRecStartBtn",
    stopBtnId: "admRecStopBtn",
    previewWrapId: "admVoicePreviewWrap",
    previewAudioId: "admVoicePreviewAudio",
    onRecorded: (blob) => {
      state.admBlob = blob;
    },
  });

  el("admVoiceFileInput").addEventListener("change", (e) => {
    const f = e.target.files?.[0];
    if (!f) return;
    state.admBlob = f;
    el("admVoicePreviewAudio").src = URL.createObjectURL(f);
    el("admVoicePreviewWrap").classList.remove("hidden");
  });

  el("admSaveVoiceBtn").addEventListener("click", async () => {
    const name = el("admVoiceName").value.trim();
    const ref_text = el("admVoiceRefText").value.trim();
    if (!name || !ref_text || !state.admBlob) {
      showToast("Ovoz nomi, audio va aniq transkriptni kiriting!", "error");
      return;
    }

    const btn = el("admSaveVoiceBtn");
    btn.disabled = true;
    try {
      const fd = new FormData();
      fd.append("audio", state.admBlob, state.admBlob.name || "voice.webm");
      fd.append("name", name);
      fd.append("gender", el("admVoiceGender").value);
      fd.append("native_lang", el("admVoiceLang").value);
      fd.append("ref_text", ref_text);
      fd.append("description", el("admVoiceDesc").value.trim());

      const res = await apiFetch("/api/admin/voices", { method: "POST", body: fd });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Saqlashda xatolik");

      showToast("Yangi ovoz Ovozlar Bankiga qo'shildi!");
      el("admVoiceName").value = "";
      el("admVoiceRefText").value = "";
      el("admVoiceDesc").value = "";
      state.admBlob = null;
      el("admVoicePreviewWrap").classList.add("hidden");
      await loadVoices();
      loadAdminOverview();
    } catch (err) {
      if (err.status !== 401) showToast(err.message, "error");
    } finally {
      btn.disabled = false;
    }
  });

  // Dataset Recorder & Add Sample
  createMicRecorder({
    canvasId: "dsMicCanvas",
    statusId: "dsRecStatus",
    timerId: "dsRecTimer",
    startBtnId: "dsRecStartBtn",
    stopBtnId: "dsRecStopBtn",
    previewWrapId: "dsPreviewWrap",
    previewAudioId: "dsPreviewAudio",
    onRecorded: (blob) => {
      state.dsBlob = blob;
    },
  });

  el("dsFileInput").addEventListener("change", (e) => {
    const f = e.target.files?.[0];
    if (!f) return;
    state.dsBlob = f;
    el("dsPreviewAudio").src = URL.createObjectURL(f);
    el("dsPreviewWrap").classList.remove("hidden");
  });

  el("dsAddSampleBtn").addEventListener("click", async () => {
    const text = el("dsSampleText").value.trim();
    if (!state.dsBlob || !text) {
      showToast("Audio va o'qilgan matnni kiriting!", "error");
      return;
    }
    const btn = el("dsAddSampleBtn");
    btn.disabled = true;
    try {
      const fd = new FormData();
      fd.append("audio", state.dsBlob, state.dsBlob.name || "sample.webm");
      fd.append("manifest_name", el("dsManifestName").value.trim() || "custom_sado_voices.csv");
      fd.append("speaker", el("dsSpeakerName").value.trim() || "diktor_1");
      fd.append("text", text);

      const res = await apiFetch("/api/admin/datasets/add-sample", { method: "POST", body: fd });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Namuna qo'shilmadi");

      showToast(`Namuna saqlandi (jami: ${data.total_rows ?? 1} qator)`);
      el("dsSampleText").value = "";
      state.dsBlob = null;
      el("dsPreviewWrap").classList.add("hidden");
      loadAdminDatasets();
      loadAdminOverview();
    } catch (err) {
      if (err.status !== 401) showToast(err.message, "error");
    } finally {
      btn.disabled = false;
    }
  });

  el("startTrainBtn").addEventListener("click", startTraining);
  el("stopTrainBtn").addEventListener("click", stopTraining);
}

async function loadAdminData() {
  if (!state.user || (state.user.role !== "admin" && state.user.role !== "superadmin")) return;
  await Promise.all([
    loadAdminOverview(),
    loadAdminUsers(),
    loadAdminSiteConfigForm(),
    loadAdminDatasets(),
    loadAdminCheckpoints(),
    pollTrainStatus(),
  ]);
  renderAdminVoicesList();
}

async function loadAdminOverview() {
  try {
    const res = await apiFetch("/api/admin/overview?days=14");
    if (!res.ok) return;
    const d = await res.json();
    state.lastOverview = d;
    renderAdminAnalytics(d);
  } catch (_) {}
}

// Replay ALL Admin Charts & Gauges starting cleanly from ZERO (3.mp4 / 4.mp4 / 5.mp4)
function renderAdminAnalytics(d) {
  const tel = d.telemetry || {};
  const sum = tel.summary || {};
  const h = d.health || {};

  // 1. KPI Counters from 0
  animateCounterFromZero(el("kpiGenerations"), sum.total_generations || 0);
  el("kpiGenBreakdown").textContent = `${sum.total_tts || 0} TTS · ${sum.total_clones || 0} Klon · ${sum.total_audio_sec || 0}s audio`;

  animateCounterFromZero(el("kpiUsers"), sum.total_users || 0);
  el("kpiOnlineChip").textContent = `${sum.active_now || 0} online`;
  el("kpiUsersBreakdown").textContent = `24s faol: ${sum.active_24h || 0} · Admin: ${sum.total_admins || 0} · Google: ${sum.google_users || 0}`;

  animateCounterFromZero(el("kpiVoices"), d.voices_total || 0);
  el("kpiVoicesBreakdown").textContent = `${d.voices_female || 0} ayol · ${d.voices_male || 0} erkak`;
  el("kpiOutputsSub").textContent = `${d.outputs_count || 0} ta WAV fayl · ${d.datasets_count || 0} dataset`;

  el("kpiDevice").textContent = h.cuda_available
    ? (h.gpu_name || "CUDA GPU").replace("NVIDIA GeForce ", "")
    : `CPU (${h.cpu_count || 1} yadro)`;
  el("kpiActiveModel").textContent = `Aktiv: ${h.active_model || "auto-trilingual"}`;
  el("totalCharsChip").textContent = `${sum.total_chars || 0} belgi sintezlandi`;

  // 2. 14-Day Activity Multi-Bar Timeline (starts at height: 0% -> animates to real %)
  const daily = tel.daily_series || [];
  const maxDayVal = Math.max(
    1,
    ...daily.map((x) => Math.max(x.tts || 0, x.clone || 0, x.logins || 0))
  );
  const timelineEl = el("dailyTimelineChart");
  if (timelineEl) {
    timelineEl.innerHTML = daily
      .map(
        (day, idx) => `
        <div class="tday-col" title="${escapeHtml(day.label)}: ${day.tts} TTS, ${day.clone} Klon, ${day.logins} Login (${day.chars} belgi)">
          <div class="tday-bars">
            <div class="tbar lime" data-target-h="${day.tts > 0 ? Math.max(10, Math.round((day.tts / maxDayVal) * 100)) : 2}" style="height:0%; transition-delay:${idx * 22}ms"></div>
            <div class="tbar amber" data-target-h="${day.clone > 0 ? Math.max(10, Math.round((day.clone / maxDayVal) * 100)) : 2}" style="height:0%; transition-delay:${idx * 22 + 30}ms"></div>
            <div class="tbar mint" data-target-h="${day.logins > 0 ? Math.max(10, Math.round((day.logins / maxDayVal) * 100)) : 2}" style="height:0%; transition-delay:${idx * 22 + 60}ms"></div>
          </div>
          <span class="tday-lbl">${escapeHtml(day.label.split(" ")[0])}</span>
        </div>`
      )
      .join("");
  }

  // 3. Donut Ring (TTS vs Clone) + GPU Semi-Circular Gauge (reset to full offset -> animate)
  const circum = 276.46;
  const totalGen = (sum.total_tts || 0) + (sum.total_clones || 0);
  animateCounterFromZero(el("donutTotalVal"), totalGen);
  const ttsArc = el("donutTtsArc");
  const cloneArc = el("donutCloneArc");
  if (ttsArc && cloneArc) {
    ttsArc.style.transition = "none";
    cloneArc.style.transition = "none";
    ttsArc.style.strokeDashoffset = String(circum);
    cloneArc.style.strokeDashoffset = String(circum);
  }

  const vram = d.vram || {};
  let usedMem = vram.used_gb || 0;
  let totalMem = vram.total_gb || 0;
  let memTag = "CUDA VRAM";
  if (!totalMem && h.ram) {
    usedMem = h.ram.used_gb || 0;
    totalMem = h.ram.total_gb || 1;
    memTag = "SYSTEM RAM";
  }
  const memPct = totalMem > 0 ? Math.min(100, Math.round((usedMem / totalMem) * 100)) : 0;
  el("gaugeDeviceTag").textContent = memTag;
  animateCounterFromZero(el("gaugePctText"), memPct, "%", 640);
  el("gaugeDetailText").textContent = `${usedMem.toFixed(2)} / ${totalMem.toFixed(1)} GB`;

  const gaugeArc = el("gaugeArc");
  if (gaugeArc) {
    gaugeArc.style.transition = "none";
    gaugeArc.style.strokeDashoffset = "251.3";
  }

  // 4. Language Stacked Mix + Vertical Bars (uses real generations if >0, else real voice bank counts)
  const lgGen = tel.lang_generations || { uz: 0, ru: 0, en: 0 };
  const genSum = (lgGen.uz || 0) + (lgGen.ru || 0) + (lgGen.en || 0);
  const lc = genSum > 0 ? lgGen : (d.lang_counts || { uz: 0, ru: 0, en: 0 });
  el("langTotalChip").textContent = genSum > 0 ? `${genSum} generatsiya` : `${d.voices_total || 0} diktor`;

  const maxLang = Math.max(1, lc.uz || 0, lc.ru || 0, lc.en || 0);
  el("cntUz").textContent = String(lc.uz || 0);
  el("cntRu").textContent = String(lc.ru || 0);
  el("cntEn").textContent = String(lc.en || 0);

  ["barUz", "barRu", "barEn"].forEach((id) => {
    const b = el(id);
    if (b) {
      b.style.transition = "none";
      b.style.height = "0%";
    }
  });
  ["mixUz", "mixRu", "mixEn"].forEach((id) => {
    const m = el(id);
    if (m) {
      m.style.transition = "none";
      m.style.flexGrow = "0";
    }
  });

  // 5. Top Voices Chart + Detailed List
  const voiceStats = tel.voice_usage || [];
  const maxVoiceUse = Math.max(1, ...voiceStats.map((v) => v.uses_count || 0));
  if (el("topVoicesChart")) {
    el("topVoicesChart").innerHTML = voiceStats
      .slice(0, 6)
      .map(
        (v, idx) => `
        <div class="hbar-row">
          <div class="hbar-meta">
            <span class="hbar-name">${v.gender === "female" ? "👩" : "👨"} ${escapeHtml(v.name)} <small style="color:var(--text-muted)">(${(v.lang || "uz").toUpperCase()})</small></span>
            <span class="hbar-val">${v.uses_count} marta · ${v.total_sec}s</span>
          </div>
          <div class="hbar-track">
            <div class="hbar-fill" data-target-w="${v.uses_count > 0 ? Math.max(6, Math.round((v.uses_count / maxVoiceUse) * 100)) : 0}" style="width:0%; transition-delay:${idx * 45}ms"></div>
          </div>
        </div>`
      )
      .join("");
  }
  if (el("topVoicesList")) {
    el("topVoicesList").innerHTML = voiceStats
      .map(
        (v) => `
        <div class="list-row">
          <div class="list-row-info">
            <div class="list-row-title">${escapeHtml(v.name)} <span class="tag-chip">${(v.lang || "uz").toUpperCase()}</span></div>
            <div class="list-row-sub">Ishlatildi: <strong>${v.uses_count}</strong> marta · Jami: ${v.total_chars} belgi · ${v.total_sec}s audio</div>
          </div>
        </div>`
      )
      .join("");
  }

  // 6. Top Users Chart + Detailed Quick List
  const topUsers = tel.top_users || [];
  const maxUserScore = Math.max(
    1,
    ...topUsers.map((u) => (u.total_generations || 0) * 10 + (u.login_count || 0))
  );
  if (el("topUsersChart")) {
    el("topUsersChart").innerHTML = topUsers
      .slice(0, 6)
      .map((u, idx) => {
        const score = (u.total_generations || 0) * 10 + (u.login_count || 0);
        const pct = score > 0 ? Math.max(8, Math.round((score / maxUserScore) * 100)) : 0;
        return `
        <div class="hbar-row">
          <div class="hbar-meta">
            <span class="hbar-name">${u.is_online ? "🟢" : "⚪"} ${escapeHtml(u.full_name || u.email)}</span>
            <span class="hbar-val">${u.total_generations} gen · ${u.login_count} login</span>
          </div>
          <div class="hbar-track">
            <div class="hbar-fill user-bar" data-target-w="${pct}" style="width:0%; transition-delay:${idx * 45}ms"></div>
          </div>
        </div>`;
      })
      .join("");
  }
  if (el("topUsersQuickList")) {
    el("topUsersQuickList").innerHTML = topUsers
      .map(
        (u) => `
        <div class="list-row">
          <div class="list-row-info">
            <div class="list-row-title">
              <span>${escapeHtml(u.full_name || u.email)}</span>
              <span class="role-badge ${escapeHtml(u.role)}">${escapeHtml(u.role.toUpperCase())}</span>
              ${u.is_online ? `<span class="online-pill">● Online</span>` : ""}
            </div>
            <div class="list-row-sub">
              TTS: <strong>${u.tts_count}</strong> · Klon: <strong>${u.clone_count}</strong> · Belgilar: <strong>${u.total_chars}</strong> · Oxirgi kirish: ${escapeHtml(formatTs(u.last_login_at))}
            </div>
          </div>
        </div>`
      )
      .join("");
  }

  // 7. Chronological Audit Feed List
  const events = tel.recent_events || [];
  if (el("recentEventsList")) {
    const evBadge = (et) => {
      if (et === "tts") return `<span class="kpi-badge lime">TTS SINTEZ</span>`;
      if (et === "clone") return `<span class="kpi-badge amber">OVOZ KLON</span>`;
      if (et === "google_login") return `<span class="kpi-badge mint">GOOGLE KIRISH</span>`;
      if (et === "register") return `<span class="kpi-badge coral">RO'YXATDAN O'TDI</span>`;
      return `<span class="tag-chip">LOGIN</span>`;
    };

    el("recentEventsList").innerHTML = events.length
      ? events
          .map(
            (ev) => `
          <div class="list-row">
            <div class="list-row-info">
              <div class="list-row-title">
                ${evBadge(ev.event_type)}
                <span>${escapeHtml(ev.user_name || ev.user_email || "Foydalanuvchi")}</span>
                ${ev.voice_name ? `<span class="tag-chip">🎙️ ${escapeHtml(ev.voice_name)}</span>` : ""}
                ${ev.lang ? `<span class="tag-chip">${escapeHtml(ev.lang.toUpperCase())}</span>` : ""}
              </div>
              <div class="list-row-sub">
                ${escapeHtml(ev.user_email || "")}
                ${ev.chars_count ? ` · ${ev.chars_count} belgi` : ""}
                ${ev.audio_duration_sec ? ` · ${ev.audio_duration_sec}s audio` : ""}
                · Vaqt: ${escapeHtml(formatTs(ev.created_at))} (${escapeHtml(relativeTime(ev.created_at))})
              </div>
            </div>
            <div class="list-row-actions">
              ${
                ev.output_filename
                  ? `<button class="glass-btn sm" onclick="playInDock('/api/outputs/${encodeURIComponent(ev.output_filename)}', '${escapeHtml(ev.output_filename)}', '${ev.audio_duration_sec}s')">▶ Eshitish</button>`
                  : ""
              }
            </div>
          </div>`
          )
          .join("")
      : `<div class="list-row"><div class="list-row-info"><div class="list-row-title">Hozircha faollik qayd etilmagan</div></div></div>`;
  }

  // Trigger smooth spring growth from ZERO on next composite frame!
  requestAnimationFrame(() => {
    requestAnimationFrame(() => {
      document.querySelectorAll("#dailyTimelineChart .tbar").forEach((bar) => {
        bar.style.height = `${bar.dataset.targetH}%`;
      });
      document.querySelectorAll(".hbar-fill[data-target-w]").forEach((bar) => {
        bar.style.width = `${bar.dataset.targetW}%`;
      });

      if (ttsArc && cloneArc) {
        ttsArc.style.transition = "stroke-dashoffset 0.85s var(--ease-spring)";
        cloneArc.style.transition = "stroke-dashoffset 0.85s var(--ease-spring)";
        if (totalGen > 0) {
          const ttsRatio = (sum.total_tts || 0) / totalGen;
          cloneArc.style.strokeDashoffset = "0";
          ttsArc.style.strokeDashoffset = (circum * (1 - ttsRatio)).toFixed(1);
        }
      }

      if (gaugeArc) {
        gaugeArc.style.transition = "stroke-dashoffset 0.85s var(--ease-spring)";
        gaugeArc.style.strokeDashoffset = (251.3 * (1 - memPct / 100)).toFixed(1);
      }

      const setBar = (id, count) => {
        const b = el(id);
        if (!b) return;
        b.style.transition = "height 0.72s var(--ease-bounce)";
        b.style.height = `${count > 0 ? Math.max(12, Math.round((count / maxLang) * 100)) : 3}%`;
      };
      setBar("barUz", lc.uz || 0);
      setBar("barRu", lc.ru || 0);
      setBar("barEn", lc.en || 0);

      const setMix = (id, count) => {
        const m = el(id);
        if (!m) return;
        m.style.transition = "flex-grow 0.72s var(--ease-spring)";
        m.style.flexGrow = String(count > 0 ? count : 0.15);
      };
      setMix("mixUz", lc.uz || 0);
      setMix("mixRu", lc.ru || 0);
      setMix("mixEn", lc.en || 0);
    });
  });
}

// ==================== FULL USER MANAGEMENT ====================
async function loadAdminUsers() {
  try {
    const res = await apiFetch("/api/admin/users");
    if (!res.ok) return;
    const data = await res.json();
    state.adminUsers = data.users || [];
    renderAdminUsersList();
  } catch (err) {
    if (err.status !== 401) showToast("Foydalanuvchilarni yuklashda xatolik", "error");
  }
}

function renderAdminUsersList() {
  const wrap = el("adminUsersList");
  if (!wrap) return;

  const filtered = state.adminUsers.filter((u) => {
    if (state.userFilter === "online" && !u.is_online) return false;
    if (state.userFilter === "admins" && u.role !== "admin" && u.role !== "superadmin") return false;
    if (state.userFilter === "users" && u.role !== "user") return false;
    if (state.userFilter === "blocked" && !u.is_blocked) return false;
    if (state.userSearch) {
      const hay = `${u.full_name || ""} ${u.email || ""} ${u.role}`.toLowerCase();
      if (!hay.includes(state.userSearch)) return false;
    }
    return true;
  });

  if (!filtered.length) {
    wrap.innerHTML = `<div class="list-row"><div class="list-row-info"><div class="list-row-title">Mos foydalanuvchi topilmadi</div></div></div>`;
    return;
  }

  wrap.innerHTML = filtered
    .map((u) => {
      const badgeLabel =
        u.role === "superadmin" ? "SUPERADMIN" : u.role === "admin" ? "ADMIN" : "USER";
      const provBadge =
        (u.auth_provider || "").includes("google")
          ? `<span class="provider-pill">🌐 Google OAuth</span>`
          : `<span class="provider-pill">✉️ Email</span>`;
      const onlineChip = u.is_online
        ? `<span class="online-pill">● Online</span>`
        : `<span class="tag-chip">Oxirgi faollik: ${escapeHtml(relativeTime(u.last_seen_at))}</span>`;
      const blockedChip = u.is_blocked ? `<span class="role-badge blocked">BLOKLANGAN</span>` : "";

      let actions = "";
      if (u.role === "superadmin") {
        actions = `<span class="tag-chip">👑 Asosiy Superadmin</span>`;
      } else if (!u.can_manage) {
        actions = `<span class="tag-chip">🔒 Himoyalangan Admin</span>`;
      } else {
        actions = `
          <button class="glass-btn sm" onclick="openEditUserModal(${u.id})">✏️ Tahrirlash</button>
          <button class="glass-btn sm" onclick="toggleBlockUser(${u.id}, ${!u.is_blocked})">${u.is_blocked ? "✅ Ochish" : "🚫 Bloklash"}</button>
          <button class="glass-btn sm danger-soft" onclick="deleteUserAccount(${u.id}, '${escapeHtml(u.email)}')">🗑️</button>
        `;
      }

      return `
      <div class="list-row">
        <div class="list-row-info">
          <div class="list-row-title">
            <span>${escapeHtml(u.full_name || u.email)}</span>
            <span class="role-badge ${escapeHtml(u.role)}">${badgeLabel}</span>
            ${blockedChip}
            ${provBadge}
            ${onlineChip}
          </div>
          <div class="list-row-sub">
            <strong>${escapeHtml(u.email)}</strong>
            · Ro'yxatdan o'tgan: <strong>${escapeHtml(formatTs(u.created_at))}</strong>
            · Oxirgi login: <strong>${escapeHtml(formatTs(u.last_login_at))}</strong> (${u.login_count || 0} marta)
          </div>
          <div class="list-row-sub">
            Ishlatgani: <strong>${u.tts_count || 0}</strong> TTS · <strong>${u.clone_count || 0}</strong> Klon · <strong>${u.total_chars || 0}</strong> belgi · <strong>${u.total_audio_sec || 0}s</strong> audio
            ${u.created_by && u.created_by !== "self" ? ` · Qo'shdi: ${escapeHtml(u.created_by)}` : ""}
          </div>
        </div>
        <div class="list-row-actions">${actions}</div>
      </div>`;
    })
    .join("");
}

async function createAccountFromAdmin() {
  const full_name = el("newAdminName").value.trim();
  const email = el("newAdminEmail").value.trim();
  const password = el("newAdminPass").value;
  const role = el("newAccountRole").value;
  if (!email || password.length < 6) {
    showToast("Email va kamida 6 belgili parol kiriting", "error");
    return;
  }

  const btn = el("addAdminBtn");
  btn.disabled = true;
  try {
    const res = await apiFetch("/api/admin/users/add-admin", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, full_name, password, role }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Hisob yaratishda xatolik");

    showToast(`${data.user.email} (${data.user.role}) muvaffaqiyatli qo'shildi!`);
    el("newAdminName").value = "";
    el("newAdminEmail").value = "";
    el("newAdminPass").value = "";
    await loadAdminUsers();
    loadAdminOverview();
  } catch (err) {
    if (err.status !== 401) showToast(err.message, "error");
  } finally {
    btn.disabled = false;
  }
}

window.toggleBlockUser = async function (userId, blockFlag) {
  try {
    const res = await apiFetch(`/api/admin/users/${userId}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ is_blocked: blockFlag }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Holatni o'zgartirib bo'lmadi");
    showToast(blockFlag ? "Hisob vaqtincha bloklandi" : "Hisob blokdan chiqarildi");
    await loadAdminUsers();
    loadAdminOverview();
  } catch (err) {
    if (err.status !== 401) showToast(err.message, "error");
  }
};

window.openEditUserModal = function (userId) {
  const u = state.adminUsers.find((x) => x.id === userId);
  if (!u) return;
  const canDemoteAdmin = state.user?.role === "superadmin";

  openGlassModal(
    `Foydalanuvchini tahrirlash: ${u.email}`,
    `
    <div class="field-wrap">
      <label>Ism va Familiya</label>
      <input type="text" id="modalUserName" class="liquid-input" value="${escapeHtml(u.full_name || "")}" />
    </div>
    <div class="field-wrap">
      <label>Rol</label>
      <select id="modalUserRole" class="liquid-select" ${u.role === "admin" && !canDemoteAdmin ? "disabled" : ""}>
        <option value="user" ${u.role === "user" ? "selected" : ""}>👤 Oddiy foydalanuvchi (USER)</option>
        <option value="admin" ${u.role === "admin" ? "selected" : ""}>🛡️ Administrator (ADMIN)</option>
      </select>
    </div>
    <div class="field-wrap">
      <label>Yangi parol o'rnatish (o'zgartirmaslik uchun bo'sh qoldiring)</label>
      <input type="password" id="modalUserPass" class="liquid-input" placeholder="Kamida 6 ta belgi..." />
    </div>
    <button type="button" class="liquid-primary-btn mt-8" onclick="saveEditedUser(${u.id})">💾 Saqlash</button>
    `
  );
};

window.saveEditedUser = async function (userId) {
  const full_name = el("modalUserName").value.trim();
  const role = el("modalUserRole").value;
  const new_password = el("modalUserPass").value;
  try {
    const res = await apiFetch(`/api/admin/users/${userId}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ full_name, role, new_password }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Saqlashda xatolik");
    closeGlassModal();
    showToast("Foydalanuvchi ma'lumotlari yangilandi");
    await loadAdminUsers();
    loadAdminOverview();
  } catch (err) {
    if (err.status !== 401) showToast(err.message, "error");
  }
};

window.deleteUserAccount = async function (userId, email) {
  try {
    const res = await apiFetch(`/api/admin/users/${userId}`, { method: "DELETE" });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Hisobni o'chirishga ruxsat yo'q");
    showToast(`${email} o'chirildi`);
    await loadAdminUsers();
    loadAdminOverview();
  } catch (err) {
    if (err.status !== 401) showToast(err.message, "error");
  }
};

// ==================== SITE CONTROL CMS ====================
async function loadAdminSiteConfigForm() {
  if (!state.user || (state.user.role !== "admin" && state.user.role !== "superadmin")) return;
  try {
    const res = await apiFetch("/api/admin/site-config");
    if (!res.ok) return;
    const data = await res.json();
    const s = data.settings || {};

    el("cfgSiteName").value = s.site_name || "SadoAI";
    el("cfgSiteTagline").value = s.site_tagline || "";
    el("cfgBanner").value = s.announcement_banner || "";
    el("cfgAuthTitle").value = s.auth_title || "";
    el("cfgAuthSub").value = s.auth_subtitle || "";
    el("cfgStudioTitle").value = s.studio_title || "";
    el("cfgStudioSub").value = s.studio_subtitle || "";
    el("cfgStudioPlaceholder").value = s.studio_placeholder || "";
    el("cfgCloneTitle").value = s.clone_title || "";
    el("cfgCloneSub").value = s.clone_subtitle || "";
    el("cfgSampleUz").value = s.sample_uz || "";
    el("cfgSampleRu").value = s.sample_ru || "";
    el("cfgSampleEn").value = s.sample_en || "";

    el("cfgAllowReg").checked = String(s.allow_registration).toLowerCase() !== "false";
    el("cfgAllowClone").checked = String(s.allow_user_cloning).toLowerCase() !== "false";
    el("cfgGoogleEnabled").checked = String(s.google_oauth_enabled).toLowerCase() !== "false";

    el("cfgMaxChars").value = s.max_text_chars || "2500";
    el("cfgDefSpeed").value = s.default_speed || "1.0";
    el("cfgDefNfe").value = s.default_nfe_step || "24";
    el("cfgGoogleClientId").value = s.google_client_id || "";
    el("cfgGoogleClientSecret").value = s.google_client_secret || "";
    if (el("oauthCallbackUrlHint")) {
      el("oauthCallbackUrlHint").textContent = `${window.location.origin}/api/auth/google/callback`;
    }
  } catch (_) {}
}

async function saveAdminSiteConfig() {
  const btn = el("saveSiteConfigBtn");
  btn.disabled = true;
  try {
    const settings = {
      site_name: el("cfgSiteName").value.trim() || "SadoAI",
      site_tagline: el("cfgSiteTagline").value.trim(),
      announcement_banner: el("cfgBanner").value.trim(),
      auth_title: el("cfgAuthTitle").value.trim(),
      auth_subtitle: el("cfgAuthSub").value.trim(),
      studio_title: el("cfgStudioTitle").value.trim(),
      studio_subtitle: el("cfgStudioSub").value.trim(),
      studio_placeholder: el("cfgStudioPlaceholder").value.trim(),
      clone_title: el("cfgCloneTitle").value.trim(),
      clone_subtitle: el("cfgCloneSub").value.trim(),
      sample_uz: el("cfgSampleUz").value.trim(),
      sample_ru: el("cfgSampleRu").value.trim(),
      sample_en: el("cfgSampleEn").value.trim(),
      allow_registration: el("cfgAllowReg").checked,
      allow_user_cloning: el("cfgAllowClone").checked,
      google_oauth_enabled: el("cfgGoogleEnabled").checked,
      max_text_chars: el("cfgMaxChars").value,
      default_speed: el("cfgDefSpeed").value,
      default_nfe_step: el("cfgDefNfe").value,
      google_client_id: el("cfgGoogleClientId").value.trim(),
      google_client_secret: el("cfgGoogleClientSecret").value.trim(),
    };

    const res = await apiFetch("/api/admin/site-config", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ settings }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Sozlamalarni saqlab bo'lmadi");

    applySiteConfig(data.config);
    showToast("Sayt matnlari va sozlamalari jonli yangilandi!");
  } catch (err) {
    if (err.status !== 401) showToast(err.message, "error");
  } finally {
    btn.disabled = false;
  }
}

// ==================== ADMIN VOICES CRUD + EDIT MODAL ====================
function renderAdminVoicesList() {
  const wrap = el("adminVoiceList");
  if (!wrap) return;
  wrap.innerHTML = state.voices
    .map(
      (v) => `
    <div class="list-row">
      <div class="list-row-info">
        <div class="list-row-title">${v.gender === "female" ? "👩" : "👨"} ${escapeHtml(v.name)} <span class="tag-chip">${(v.native_lang || "uz").toUpperCase()}</span></div>
        <div class="list-row-sub">${escapeHtml((v.ref_text || "").slice(0, 85))}</div>
      </div>
      <div class="list-row-actions">
        <button class="glass-btn sm" onclick="previewVoice('${escapeHtml(v.id)}')">▶</button>
        <button class="glass-btn sm" onclick="openEditVoiceModal('${escapeHtml(v.id)}')">✏️</button>
        <button class="glass-btn sm danger-soft" onclick="deleteAdminVoice('${escapeHtml(v.id)}')">🗑️</button>
      </div>
    </div>`
    )
    .join("");
}

window.openEditVoiceModal = function (voiceId) {
  const v = state.voices.find((x) => x.id === voiceId);
  if (!v) return;
  openGlassModal(
    `Ovozni tahrirlash: ${v.name}`,
    `
    <div class="field-wrap">
      <label>Ovoz nomi</label>
      <input type="text" id="editVoiceName" class="liquid-input" value="${escapeHtml(v.name)}" />
    </div>
    <div class="row-2">
      <div class="field-wrap">
        <label>Jinsi</label>
        <select id="editVoiceGender" class="liquid-select">
          <option value="female" ${v.gender === "female" ? "selected" : ""}>👩 Ayol</option>
          <option value="male" ${v.gender === "male" ? "selected" : ""}>👨 Erkak</option>
        </select>
      </div>
      <div class="field-wrap">
        <label>Tili</label>
        <select id="editVoiceLang" class="liquid-select">
          <option value="uz" ${v.native_lang === "uz" ? "selected" : ""}>🇺🇿 O'zbek</option>
          <option value="ru" ${v.native_lang === "ru" ? "selected" : ""}>🇷🇺 Русский</option>
          <option value="en" ${v.native_lang === "en" ? "selected" : ""}>🇬🇧 English</option>
        </select>
      </div>
    </div>
    <div class="field-wrap">
      <label>Audio transkripti (ref_text)</label>
      <textarea id="editVoiceRef" class="liquid-textarea sm-area" rows="3">${escapeHtml(v.ref_text || "")}</textarea>
    </div>
    <div class="field-wrap">
      <label>Tavsif</label>
      <input type="text" id="editVoiceDesc" class="liquid-input" value="${escapeHtml(v.description || "")}" />
    </div>
    <button type="button" class="liquid-primary-btn mt-8" onclick="saveEditedVoice('${escapeHtml(v.id)}')">💾 Ovozni Yangilash</button>
    `
  );
};

window.saveEditedVoice = async function (voiceId) {
  const v = state.voices.find((x) => x.id === voiceId);
  try {
    const res = await apiFetch(`/api/admin/voices/${encodeURIComponent(voiceId)}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: el("editVoiceName").value.trim(),
        gender: el("editVoiceGender").value,
        native_lang: el("editVoiceLang").value,
        ref_text: el("editVoiceRef").value.trim(),
        description: el("editVoiceDesc").value.trim(),
        tags: v?.tags || ["real"],
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Ovoz yangilanmadi");
    closeGlassModal();
    showToast("Ovoz ma'lumotlari saqlandi");
    await loadVoices();
    loadAdminOverview();
  } catch (err) {
    if (err.status !== 401) showToast(err.message, "error");
  }
};

window.deleteAdminVoice = async function (voiceId) {
  try {
    const res = await apiFetch(`/api/admin/voices/${encodeURIComponent(voiceId)}`, { method: "DELETE" });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Ovozni o'chirib bo'lmadi");
    showToast("Ovoz bankdan o'chirildi");
    await loadVoices();
    loadAdminOverview();
  } catch (err) {
    if (err.status !== 401) showToast(err.message, "error");
  }
};

// ==================== DATASETS, FINE-TUNING & CHECKPOINTS ====================
async function loadAdminDatasets() {
  const wrap = el("adminDatasetsList");
  const select = el("trainManifestSelect");
  if (!wrap) return;
  try {
    const res = await apiFetch("/api/admin/datasets");
    if (!res.ok) return;
    const data = await res.json();
    const list = data.datasets || [];

    if (select) {
      select.innerHTML = list.length
        ? list.map((d) => `<option value="${escapeHtml(d.path)}">${escapeHtml(d.name)} (${d.rows} qator)</option>`).join("")
        : `<option value="">Dataset manifest mavjud emas</option>`;
    }

    wrap.innerHTML = list.length
      ? list
          .map(
            (d) => `
        <div class="list-row">
          <div class="list-row-info">
            <div class="list-row-title">📄 ${escapeHtml(d.name)}</div>
            <div class="list-row-sub">${d.rows} ta audio yozuv · ${d.total_minutes || 0} daqiqa</div>
          </div>
        </div>`
          )
          .join("")
      : `<div class="list-row"><div class="list-row-info"><div class="list-row-title">Datasetlar hali yaratilmagan</div></div></div>`;
  } catch (_) {}
}

async function loadAdminCheckpoints() {
  const wrap = el("adminCheckpointsList");
  const baseSel = el("trainBaseCkptSelect");
  if (!wrap) return;
  try {
    const res = await apiFetch("/api/admin/checkpoints");
    if (!res.ok) return;
    const data = await res.json();
    const list = data.checkpoints || [];

    if (baseSel) {
      const fineTuneBases = list.filter((c) => c.path !== "auto-trilingual");
      baseSel.innerHTML =
        `<option value="">Asosiy bazaviy modeldan boshlash</option>` +
        fineTuneBases.map((c) => `<option value="${escapeHtml(c.path)}">${escapeHtml(c.name)}</option>`).join("");
    }

    wrap.innerHTML = list
      .map(
        (c) => `
      <div class="list-row">
        <div class="list-row-info">
          <div class="list-row-title">🧠 ${escapeHtml(c.name)} ${c.active ? `<span class="role-badge admin">AKTIV</span>` : ""}</div>
          <div class="list-row-sub">${c.path === "auto-trilingual" ? "Specialist Stack" : "Fine-Tuned Safetensors"} · ${c.size_mb ? `${c.size_mb} MB` : ""}</div>
        </div>
        <div class="list-row-actions">
          ${c.active ? "" : `<button class="glass-btn sm" onclick="switchActiveModel('${escapeHtml(c.path)}')">Faollashtirish</button>`}
        </div>
      </div>`
      )
      .join("");
  } catch (_) {}
}

window.switchActiveModel = async function (path) {
  try {
    const res = await apiFetch("/api/admin/model/switch", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ model_path: path }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Almashtirib bo'lmadi");
    showToast(`Model faollashtirildi: ${data.active_model_path || path}`);
    loadHealth();
    loadAdminCheckpoints();
    loadAdminOverview();
  } catch (err) {
    if (err.status !== 401) showToast(err.message, "error");
  }
};

async function startTraining() {
  const manifest = el("trainManifestSelect")?.value;
  if (!manifest) {
    showToast("Avval dataset manifestini yarating!", "error");
    return;
  }
  try {
    const payload = {
      manifest_path: manifest,
      epochs: parseInt(el("trainEpochs").value || "15", 10),
      lr: parseFloat(el("trainLr").value || "2e-5"),
      batch_size: parseInt(el("trainBatch").value || "1", 10),
      grad_accum: parseInt(el("trainGradAccum").value || "8", 10),
    };
    const baseCkpt = el("trainBaseCkptSelect").value;
    if (baseCkpt) payload.base_checkpoint = baseCkpt;

    const res = await apiFetch("/api/admin/train/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "O'qitishni boshlab bo'lmadi");
    showToast("Fine-tuning boshlandi!");
    if (!state.trainPollTimer) {
      state.trainPollTimer = setInterval(pollTrainStatus, 2500);
    }
    pollTrainStatus();
  } catch (err) {
    if (err.status !== 401) showToast(err.message, "error");
  }
}

async function stopTraining() {
  try {
    await apiFetch("/api/admin/train/stop", { method: "POST" });
    showToast("O'qitish to'xtatildi");
    pollTrainStatus();
  } catch (_) {}
}

async function pollTrainStatus() {
  const badge = el("trainStatusBadge");
  const logBox = el("trainLogBox");
  if (!badge || !logBox || !state.user) return;
  if (state.user.role !== "admin" && state.user.role !== "superadmin") return;

  try {
    const res = await apiFetch("/api/admin/train/status");
    if (!res.ok) return;
    const data = await res.json();
    badge.textContent = data.status || "idle";
    if (typeof data.logs === "string" && data.logs.trim()) {
      logBox.textContent = data.logs;
      logBox.scrollTop = logBox.scrollHeight;
    }
    if (data.status === "running" && !state.trainPollTimer) {
      state.trainPollTimer = setInterval(pollTrainStatus, 2500);
    } else if (data.status !== "running" && state.trainPollTimer) {
      clearInterval(state.trainPollTimer);
      state.trainPollTimer = null;
      loadAdminCheckpoints();
    }
  } catch (_) {}
}

// ==================== FLOATING AUDIO DOCK ====================
function setupAudioDock() {
  const audio = el("globalAudio");
  const playBtn = el("dockPlayBtn");
  const seek = el("dockSeek");
  const timeEl = el("dockTime");

  playBtn.addEventListener("click", () => {
    if (!audio.src) return;
    if (audio.paused) {
      ensureAudioAnalyser();
      audio.play().catch(() => {});
    } else {
      audio.pause();
    }
  });

  audio.addEventListener("play", () => {
    playBtn.textContent = "⏸";
    drawDockSpectrum();
  });
  audio.addEventListener("pause", () => {
    playBtn.textContent = "▶";
  });
  audio.addEventListener("ended", () => {
    playBtn.textContent = "▶";
  });
  audio.addEventListener("timeupdate", () => {
    if (!audio.duration) return;
    seek.value = String((audio.currentTime / audio.duration) * 100);
    timeEl.textContent = `${fmtTime(audio.currentTime)} / ${fmtTime(audio.duration)}`;
  });

  seek.addEventListener("input", () => {
    if (!audio.duration) return;
    audio.currentTime = (parseFloat(seek.value) / 100) * audio.duration;
  });

  el("dockCloseBtn").addEventListener("click", stopPlayer);
}

function fmtTime(sec) {
  if (!isFinite(sec)) return "0:00";
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${m}:${String(s).padStart(2, "0")}`;
}

function stopPlayer() {
  const audio = el("globalAudio");
  audio.pause();
  audio.currentTime = 0;
  el("playerDock").classList.add("hidden");
}

function ensureAudioAnalyser() {
  try {
    if (!state.audioCtx) {
      state.audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    }
    if (state.audioCtx.state === "suspended") {
      state.audioCtx.resume();
    }
    if (!state.audioSourceConnected) {
      const audio = el("globalAudio");
      const src = state.audioCtx.createMediaElementSource(audio);
      state.analyser = state.audioCtx.createAnalyser();
      state.analyser.fftSize = 64;
      src.connect(state.analyser);
      state.analyser.connect(state.audioCtx.destination);
      state.audioSourceConnected = true;
    }
  } catch (_) {}
}

function drawDockSpectrum() {
  const audio = el("globalAudio");
  const canvas = el("dockVisualizer");
  if (!canvas || audio.paused) return;

  const ctx2d = canvas.getContext("2d");
  const w = canvas.width;
  const h = canvas.height;
  ctx2d.clearRect(0, 0, w, h);

  if (state.analyser) {
    const arr = new Uint8Array(state.analyser.frequencyBinCount);
    state.analyser.getByteFrequencyData(arr);
    const bars = 28;
    const step = w / bars;
    for (let i = 0; i < bars; i++) {
      const val = arr[i % arr.length] / 255;
      const bh = Math.max(4, val * (h - 4));
      const grad = ctx2d.createLinearGradient(0, h - bh, 0, h);
      grad.addColorStop(0, "#c8f542");
      grad.addColorStop(1, "#f59e0b");
      ctx2d.fillStyle = grad;
      ctx2d.fillRect(i * step + 2, (h - bh) / 2, Math.max(3, step - 4), bh);
    }
  }
  requestAnimationFrame(drawDockSpectrum);
}

window.playInDock = function (url, title, sub = "") {
  const resolvedUrl = withAuthUrl(url);
  const audio = el("globalAudio");
  el("dockTitle").textContent = title;
  el("dockSub").textContent = sub;
  el("dockDownloadBtn").href = resolvedUrl;
  el("playerDock").classList.remove("hidden");

  audio.src = resolvedUrl;
  ensureAudioAnalyser();
  audio.play().catch((err) => showToast("Audio ijro xatosi: " + err.message, "error"));
};

// ==================== BOOTSTRAP ====================
document.addEventListener("DOMContentLoaded", () => {
  initPillGroups();
  initLensSliders();
  initSpecularTracking();
  setupModalListeners();
  setupAuthListeners();
  setupNavigation();
  setupStudioListeners();
  setupVoiceGalleryListeners();
  setupCloneListeners();
  setupAdminListeners();
  setupAudioDock();
  checkInitialSession();
});
