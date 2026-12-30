(() => {
  "use strict";

  /* ------------------------------------------------------------------ */
  /*  Icons                                                              */
  /* ------------------------------------------------------------------ */

  const ICONS = {
    calendar: '<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M8 3v4M16 3v4M3 10h18"/>',
    users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>',
    ticket: '<path d="M3 9a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v1a2 2 0 0 0 0 4v1a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-1a2 2 0 0 0 0-4Z"/><path d="M13 7v10" stroke-dasharray="2 3"/>',
    sparkles: '<path d="m12 3 1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9Z"/><path d="m19 15 .9 2.1L22 18l-2.1.9L19 21l-.9-2.1L16 18l2.1-.9Z"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    x: '<path d="M18 6 6 18M6 6l12 12"/>',
    check: '<path d="m5 12 5 5L20 7"/>',
    alert: '<path d="M12 9v4M12 17h.01"/><path d="M10.3 3.6 2.6 17a2 2 0 0 0 1.7 3h15.4a2 2 0 0 0 1.7-3L13.7 3.6a2 2 0 0 0-3.4 0Z"/>',
    trash: '<path d="M3 6h18M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6M10 11v6M14 11v6"/>',
    edit: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/>',
    lock: '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
    logout: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="m16 17 5-5-5-5"/><path d="M21 12H9"/>',
    message: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2Z"/>',
    send: '<path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/>',
    bookmark: '<path d="m19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2Z"/>',
    "bookmark-fill": '<path d="m19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2Z" fill="currentColor"/>',
    "map-pin": '<path d="M20 10c0 5-8 12-8 12s-8-7-8-12a8 8 0 0 1 16 0Z"/><circle cx="12" cy="10" r="3"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    share: '<path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8"/><path d="m16 6-4-4-4 4"/><path d="M12 2v13"/>',
    download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m7 10 5 5 5-5"/><path d="M12 15V3"/>',
    "arrow-right": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    refresh: '<path d="M21 12a9 9 0 1 1-2.64-6.36"/><path d="M21 3v6h-6"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
  };

  function icon(name, size = 18) {
    return `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name] || ""}</svg>`;
  }

  /* ------------------------------------------------------------------ */
  /*  State & helpers                                                    */
  /* ------------------------------------------------------------------ */

  const DEFAULT_CATEGORIES = ["Workshop", "Social", "Sports", "Music", "Career", "Academic", "Other"];

  const state = {
    users: [],
    events: [],
    categories: DEFAULT_CATEGORIES.slice(),
    writesEnabled: false,
    currentUser: null,
    authChecked: false,
    authMode: "login",
    authNotice: "",
    organizerInviteRequired: false,
    signupRole: "attendee",
    tab: "discover",
    filter: "all",
    categoryFilter: "all",
    dateFilter: "all",
    sortBy: "upcoming",
    search: "",
    loading: true,
    error: null,
    modal: null,
    pendingDeepLinkEventId: new URLSearchParams(window.location.search).get("event") || null,
    eventAnnouncements: { eventId: null, items: [], loading: false, error: null, ready: true, canPost: false },
    inboxAnnouncements: { items: [], loading: false, error: null, ready: true },
    unreadAnnouncements: [],
    unreadBannerDismissed: false,
    pendingLoginNotify: false,
    bannerDismissed: sessionStorage.getItem("cc_banner_dismissed") === "1",
  };
  let lastFocusedEl = null;
  let chatPollTimer = null;

  function seenKey(userId = state.currentUser?.id) {
    return userId ? `cc_seen_ann_${userId}` : null;
  }

  function getSeenIds(userId = state.currentUser?.id) {
    const key = seenKey(userId);
    if (!key) return new Set();
    try {
      const parsed = JSON.parse(localStorage.getItem(key) || "[]");
      return new Set(Array.isArray(parsed) ? parsed : []);
    } catch {
      return new Set();
    }
  }

  function markAnnouncementsSeen(ids) {
    const key = seenKey();
    if (!key || !ids?.length) return;
    const seen = getSeenIds();
    for (const id of ids) {
      if (id) seen.add(id);
    }
    // Cap stored IDs to keep localStorage tiny.
    const arr = Array.from(seen).slice(-500);
    localStorage.setItem(key, JSON.stringify(arr));
    state.unreadAnnouncements = state.unreadAnnouncements.filter((a) => !seen.has(a.id));
    renderHeader();
    renderBanner();
  }

  function computeUnread(items) {
    const userId = state.currentUser?.id;
    if (!userId) return [];
    const seen = getSeenIds(userId);
    return (items || []).filter((item) => item.author_id !== userId && !seen.has(item.id));
  }

  async function checkAnnouncementNotifications({ notifyToast = false } = {}) {
    if (!state.currentUser) {
      state.unreadAnnouncements = [];
      return;
    }
    try {
      const data = await api("/api/announcements");
      const items = data.announcements || [];
      const unread = computeUnread(items);
      state.unreadAnnouncements = unread;
      if (notifyToast && unread.length > 0) {
        state.unreadBannerDismissed = false;
        const latest = unread[0];
        const preview = latest.message.length > 70 ? `${latest.message.slice(0, 70)}…` : latest.message;
        const label =
          unread.length === 1
            ? `New announcement in ${latest.event_title}: “${preview}”`
            : `${unread.length} new announcements — latest in ${latest.event_title}: “${preview}”`;
        toast(label);
      }
      renderHeader();
      renderBanner();
    } catch {
      /* ignore background notification check errors */
    }
  }

  const COVER_THEMES = [
    ["#ee3d6e", "#132033"],
    ["#2a4bd7", "#fbfcf8"],
    ["#ffc53d", "#132033"],
    ["#0d8a5e", "#fbfcf8"],
    ["#ef7d3e", "#132033"],
    ["#132033", "#ffc53d"],
    ["#7c5cd6", "#fbfcf8"],
  ];

  const AVATAR_THEMES = [
    ["#ffc53d", "#132033"],
    ["#f6a6bc", "#132033"],
    ["#a9b8f5", "#132033"],
    ["#8fd9bd", "#132033"],
    ["#f3b27a", "#132033"],
    ["#cbb6f2", "#132033"],
  ];

  const esc = (value) =>
    String(value ?? "").replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));

  const $ = (sel, root = document) => root.querySelector(sel);

  function hash(str) {
    let h = 0;
    for (let i = 0; i < String(str).length; i++) h = (h * 31 + String(str).charCodeAt(i)) >>> 0;
    return h;
  }

  function coverTheme(key) {
    const [bg, fg] = COVER_THEMES[hash(key) % COVER_THEMES.length];
    return `--cover-bg:${bg};--cover-ink:${fg}`;
  }

  function avatarTheme(key) {
    const [bg, fg] = AVATAR_THEMES[hash(key) % AVATAR_THEMES.length];
    return `--av-bg:${bg};--av-ink:${fg}`;
  }

  function initialsFor(value) {
    const cleaned = String(value || "?").replace(/^demo[._-]?/i, "").split(/[.\s@_-]+/).filter(Boolean);
    const letters = cleaned.slice(0, 2).map((part) => part[0]).join("");
    return (letters || "?").toUpperCase();
  }

  function eventInitials(title) {
    const words = String(title || "Event").replace(/^(demo:|demo\s+)/i, "").split(/\s+/).filter(Boolean);
    return (words.slice(0, 2).map((w) => w[0]).join("") || "E").toUpperCase();
  }

  function avatarHtml(user, cls = "") {
    const email = typeof user === "string" ? user : user?.email;
    const id = typeof user === "string" ? user : user?.id || email;
    return `<span class="avatar ${cls}" style="${avatarTheme(id || email)}" title="${esc(email || "")}">${esc(initialsFor(email))}</span>`;
  }

  function currentUser() {
    return state.currentUser;
  }

  function isOrganizer(user = currentUser()) {
    return user?.role === "organizer";
  }

  function getEvent(id) {
    return state.events.find((e) => e.id === id) || null;
  }

  function isRegistered(event, user = currentUser()) {
    if (!event || !user) return false;
    return event.attendees.some((a) => a.user_id === user.id);
  }

  function relativeTime(iso) {
    if (!iso) return "";
    const date = new Date(iso);
    if (Number.isNaN(date.getTime())) return "";
    const diff = Date.now() - date.getTime();
    const mins = Math.round(diff / 60000);
    if (mins < 1) return "just now";
    if (mins < 60) return `${mins}m ago`;
    const hours = Math.round(mins / 60);
    if (hours < 24) return `${hours}h ago`;
    const days = Math.round(hours / 24);
    if (days < 30) return `${days}d ago`;
    return date.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
  }

  function sameLocalDay(a, b) {
    return a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate();
  }

  function formatEventWhen(event) {
    if (!event?.starts_at) return "";
    const dt = new Date(event.starts_at);
    if (Number.isNaN(dt.getTime())) return "";
    const now = new Date();
    const tomorrow = new Date(now);
    tomorrow.setDate(now.getDate() + 1);
    const timeStr = dt.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
    if (sameLocalDay(dt, now)) return `Today · ${timeStr}`;
    if (sameLocalDay(dt, tomorrow)) return `Tomorrow · ${timeStr}`;
    const dateStr = dt.toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" });
    return `${dateStr} · ${timeStr}`;
  }

  function formatEventRange(event) {
    if (!event?.starts_at) return "";
    const start = new Date(event.starts_at);
    if (Number.isNaN(start.getTime())) return "";
    const startLabel = start.toLocaleString(undefined, {
      weekday: "short",
      month: "short",
      day: "numeric",
      year: "numeric",
      hour: "numeric",
      minute: "2-digit",
    });
    if (!event.ends_at) return startLabel;
    const end = new Date(event.ends_at);
    if (Number.isNaN(end.getTime())) return startLabel;
    if (sameLocalDay(start, end)) {
      return `${startLabel} – ${end.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" })}`;
    }
    return `${startLabel} – ${end.toLocaleString(undefined, {
      weekday: "short",
      month: "short",
      day: "numeric",
      hour: "numeric",
      minute: "2-digit",
    })}`;
  }

  function toLocalDatetimeInput(iso) {
    if (!iso) return "";
    const dt = new Date(iso);
    if (Number.isNaN(dt.getTime())) return "";
    const pad = (n) => String(n).padStart(2, "0");
    return `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}T${pad(dt.getHours())}:${pad(dt.getMinutes())}`;
  }

  function fromLocalDatetimeInput(value) {
    if (!value) return null;
    const dt = new Date(value);
    if (Number.isNaN(dt.getTime())) return null;
    return dt.toISOString();
  }

  function isEventToday(event) {
    if (!event?.starts_at) return false;
    const dt = new Date(event.starts_at);
    return !Number.isNaN(dt.getTime()) && sameLocalDay(dt, new Date());
  }

  function isEventThisWeek(event) {
    if (!event?.starts_at) return false;
    const dt = new Date(event.starts_at);
    if (Number.isNaN(dt.getTime())) return false;
    const startOfToday = new Date();
    startOfToday.setHours(0, 0, 0, 0);
    const endOfWeek = new Date(startOfToday);
    endOfWeek.setDate(endOfWeek.getDate() + 7);
    return dt >= startOfToday && dt < endOfWeek;
  }

  function categoryClass(category) {
    const slug = String(category || "other").toLowerCase().replace(/[^a-z0-9]+/g, "-");
    return `cat-${slug}`;
  }

  function shareUrlFor(eventId) {
    const url = new URL(window.location.href);
    url.search = `?event=${encodeURIComponent(eventId)}`;
    url.hash = "";
    return url.toString();
  }

  function googleCalendarUrl(event) {
    if (!event?.starts_at) return "";
    const start = new Date(event.starts_at);
    if (Number.isNaN(start.getTime())) return "";
    const end = event.ends_at ? new Date(event.ends_at) : new Date(start.getTime() + 60 * 60 * 1000);
    const fmt = (d) => d.toISOString().replace(/[-:]/g, "").replace(/\.\d{3}Z$/, "Z");
    const params = new URLSearchParams({
      action: "TEMPLATE",
      text: event.title || "CampusConnect Event",
      dates: `${fmt(start)}/${fmt(end)}`,
      details: event.description || "",
      location: event.location || "",
    });
    return `https://calendar.google.com/calendar/render?${params.toString()}`;
  }

  function toast(message, type = "success") {
    const root = $("#toastRoot");
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    el.innerHTML = `${icon(type === "error" ? "alert" : "check", 18)}<span>${esc(message)}</span>`;
    root.appendChild(el);
    setTimeout(() => {
      el.classList.add("leaving");
      setTimeout(() => el.remove(), 220);
    }, type === "error" ? 5200 : 3200);
  }

  async function api(path, options = {}, { skipAuthRedirect = false } = {}) {
    const response = await fetch(path, {
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
    let data = {};
    try {
      data = await response.json();
    } catch {
      /* ignore non-json body */
    }
    if (!response.ok) {
      if (response.status === 401 && !skipAuthRedirect && state.currentUser) {
        state.currentUser = null;
        state.events = [];
        state.users = [];
        state.modal = null;
        document.body.style.overflow = "";
        state.authMode = "login";
        state.authNotice = "";
        toast("Your session expired. Please sign in again.", "error");
        renderHeader();
        renderBanner();
        renderModal();
        renderMain();
      }
      const err = new Error(data.error || `Request failed with status ${response.status}`);
      err.status = response.status;
      throw err;
    }
    return data;
  }

  /* ------------------------------------------------------------------ */
  /*  Data loading & auth bootstrap                                      */
  /* ------------------------------------------------------------------ */

  async function bootstrapAuth() {
    state.loading = true;
    state.error = null;
    renderHeader();
    renderBanner();
    renderMain();
    try {
      try {
        const health = await api("/health", {}, { skipAuthRedirect: true });
        state.organizerInviteRequired = Boolean(health.organizer_invite_required);
      } catch {
        /* ignore health config error */
      }
      const me = await api("/api/auth/me", {}, { skipAuthRedirect: true });
      state.currentUser = me.user || null;
      state.writesEnabled = Boolean(me.writes_enabled);
      state.authChecked = true;
      if (state.currentUser) {
        state.pendingLoginNotify = true;
        await loadData(true);
        return;
      }
    } catch (error) {
      state.authChecked = true;
      if (error.status === 401) {
        state.currentUser = null;
      } else {
        state.error = error.message || "Could not verify session.";
      }
    }
    state.loading = false;
    renderHeader();
    renderBanner();
    renderMain();
  }

  async function loadData(initial = false) {
    if (!state.currentUser) {
      state.loading = false;
      renderHeader();
      renderBanner();
      renderMain();
      return;
    }
    if (initial) {
      state.loading = true;
      state.error = null;
      renderMain();
    }
    try {
      const data = await api("/api/events");
      state.users = data.users || [];
      state.events = data.events || [];
      if (Array.isArray(data.categories) && data.categories.length) {
        state.categories = data.categories;
      }
      if (data.current_user) state.currentUser = data.current_user;
      state.writesEnabled = Boolean(data.writes_enabled);
      state.error = null;
      if (state.tab === "manage" && !isOrganizer()) state.tab = "discover";
    } catch (error) {
      if (error.status === 401) return;
      state.error = error.message || "Could not load data.";
    } finally {
      state.loading = false;
      renderHeader();
      renderBanner();
      renderMain();
      renderModal();
      if (state.currentUser && !state.error) {
        if (state.pendingDeepLinkEventId) {
          const targetId = state.pendingDeepLinkEventId;
          state.pendingDeepLinkEventId = null;
          if (getEvent(targetId)) {
            openModal({ type: "detail", eventId: targetId });
          } else {
            toast("That shared event link could not be found.", "error");
          }
        }
        const shouldToast = state.pendingLoginNotify;
        state.pendingLoginNotify = false;
        checkAnnouncementNotifications({ notifyToast: shouldToast });
      }
    }
  }

  /* ------------------------------------------------------------------ */
  /*  Header & banner                                                    */
  /* ------------------------------------------------------------------ */

  function renderHeader() {
    const user = currentUser();
    const btn = $("#userBtn");
    const avatar = $("#userAvatar");
    const name = $("#userName");
    const role = $("#userRole");
    const menu = $("#userMenu");
    const badge = $("#announcementsBadge");

    if (badge) {
      if (!user) {
        badge.hidden = true;
      } else {
        const unreadCount = state.unreadAnnouncements.length;
        badge.textContent = unreadCount > 99 ? "99+" : String(unreadCount);
        badge.hidden = unreadCount <= 0;
        badge.title = unreadCount ? `${unreadCount} unread announcement${unreadCount === 1 ? "" : "s"}` : "";
      }
    }

    if (!user) {
      avatar.textContent = "?";
      name.textContent = "Signed out";
      role.textContent = "";
      role.className = "role-badge";
      menu.innerHTML = "";
      btn.disabled = true;
      return;
    }

    avatar.textContent = initialsFor(user.email);
    avatar.style.cssText = avatarTheme(user.id);
    name.textContent = user.email;
    name.title = user.email;
    role.textContent = user.role || "member";
    role.className = `role-badge ${user.role === "organizer" ? "organizer" : "attendee"}`;

    menu.innerHTML = `
      <div class="menu-label">Signed in account</div>
      <div class="menu-account-card">
        ${avatarHtml(user, "sm")}
        <span class="menu-item-text">
          <span class="menu-item-email">${esc(user.email)}</span>
          <span class="menu-item-sub">${esc(user.role || "member")}</span>
        </span>
      </div>
      <button type="button" class="menu-item danger" data-action="logout">
        ${icon("logout", 16)}
        <span class="menu-item-text">
          <span class="menu-item-email">Sign out</span>
        </span>
      </button>
      <div class="menu-foot">
        Authenticated with Supabase Auth.
        ${state.writesEnabled ? "" : "<br/>Writes are currently read-only."}
      </div>`;

    btn.disabled = Boolean(state.loading);
  }

  function renderBanner() {
    const slot = $("#bannerSlot");
    if (!state.currentUser || state.loading || state.error) {
      slot.innerHTML = "";
      return;
    }

    const parts = [];
    const unread = state.unreadAnnouncements;
    if (unread.length && !state.unreadBannerDismissed) {
      const latest = unread[0];
      const eventNames = Array.from(new Set(unread.map((a) => a.event_title || "Event"))).slice(0, 2);
      const moreEvents = new Set(unread.map((a) => a.event_id)).size - eventNames.length;
      const where = eventNames.join(", ") + (moreEvents > 0 ? ` +${moreEvents} more` : "");
      const preview = latest.message.length > 90 ? `${latest.message.slice(0, 90)}…` : latest.message;
      parts.push(`
        <div class="banner notify" role="status">
          <span style="color:#4f46e5">${icon("message", 18)}</span>
          <div class="banner-body">
            <strong>${unread.length === 1 ? "1 new announcement" : `${unread.length} new announcements`}</strong>
            in ${esc(where)}: “${esc(preview)}”
          </div>
          <div class="banner-actions">
            <button type="button" class="btn btn-primary btn-sm" data-action="open-announcements">View</button>
            <button type="button" class="banner-close" data-action="dismiss-unread" aria-label="Dismiss notification">${icon("x", 16)}</button>
          </div>
        </div>`);
    }

    if (!state.writesEnabled && !state.bannerDismissed) {
      parts.push(`
        <div class="banner">
          <span style="color:#b45309">${icon("lock", 18)}</span>
          <div>
            <strong>Read-only mode.</strong> Your Supabase publishable key can read data, but row-level security
            blocks writes (creating events, registering, etc.). Add <code>SUPABASE_SERVICE_ROLE_KEY</code> to
            <code>Backend/.env</code> and restart the server to unlock all actions.
          </div>
          <button type="button" class="banner-close" data-action="dismiss-banner" aria-label="Dismiss notice">${icon("x", 16)}</button>
        </div>`);
    }

    slot.innerHTML = parts.length ? `<div class="banner-wrap">${parts.join("")}</div>` : "";
  }

  /* ------------------------------------------------------------------ */
  /*  Main render                                                        */
  /* ------------------------------------------------------------------ */

  function authHtml() {
    const isSignup = state.authMode === "signup";
    return `
      <section class="auth-shell" aria-label="CampusConnect authentication">
        <div class="auth-poster">
          <div class="auth-brand">
            <span class="brand-mark">
              <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round"><path d="M16.5 7.5a6.5 6.5 0 1 0 0 9"/></svg>
            </span>
            <span class="brand-text">Campus<strong>Connect</strong></span>
          </div>
          <h2>Show up.<br />Sign up.<br />Host something.</h2>
          <p>Every workshop, meetup and late-night idea on campus, on one noticeboard. Find your people and save your seat.</p>
        </div>
        <div class="auth-panel">
          <div class="auth-head">
            <h1>${isSignup ? "Create your account" : "Welcome back"}</h1>
            <p>${isSignup ? "Join workshops, meetups, and campus events with Supabase Auth." : "Sign in to discover, register for, and manage campus events."}</p>
          </div>
          <div class="auth-tabs" role="tablist">
            <button type="button" role="tab" aria-selected="${!isSignup}" class="auth-tab ${!isSignup ? "active" : ""}" data-action="set-auth-mode" data-mode="login">Sign in</button>
            <button type="button" role="tab" aria-selected="${isSignup}" class="auth-tab ${isSignup ? "active" : ""}" data-action="set-auth-mode" data-mode="signup">Create account</button>
          </div>
          <form id="authForm" novalidate>
            <div class="form-error" id="authError"></div>
            <div class="form-success ${state.authNotice ? "show" : ""}" id="authSuccess">${esc(state.authNotice)}</div>
            <div class="form-field">
              <label for="authEmail">Email address</label>
              <input class="input" id="authEmail" name="email" type="email" autocomplete="email" placeholder="you@campus.edu" required />
            </div>
            <div class="form-field">
              <label for="authPassword">Password</label>
              <input class="input" id="authPassword" name="password" type="password" minlength="6" autocomplete="${isSignup ? "new-password" : "current-password"}" placeholder="${isSignup ? "At least 6 characters" : "Enter your password"}" required />
            </div>
            ${
              isSignup
                ? `<div class="form-field">
                    <label>Account role</label>
                    <div class="role-grid">
                      <label class="role-option">
                        <input type="radio" name="role" value="attendee" ${state.signupRole !== "organizer" ? "checked" : ""} />
                        <strong>Attendee</strong>
                        <span>Browse &amp; register for events</span>
                      </label>
                      <label class="role-option">
                        <input type="radio" name="role" value="organizer" ${state.signupRole === "organizer" ? "checked" : ""} />
                        <strong>Organizer</strong>
                        <span>Host &amp; manage events</span>
                      </label>
                    </div>
                  </div>
                  ${
                    state.organizerInviteRequired && state.signupRole === "organizer"
                      ? `<div class="form-field">
                           <label for="authInviteCode">Organizer invite code</label>
                           <input class="input" id="authInviteCode" name="invite_code" type="password" autocomplete="off" placeholder="Enter organizer invite code" required />
                         </div>`
                      : ""
                  }`
                : ""
            }
            <button type="submit" class="btn btn-primary auth-submit" id="authSubmit">
              ${isSignup ? `${icon("plus", 16)} Create account` : `${icon("arrow-right", 16)} Sign in`}
            </button>
          </form>
          <div class="auth-foot">Secured by Supabase Auth · HttpOnly session cookies</div>
        </div>
      </section>`;
  }

  function renderMain() {
    const app = $("#app");
    const isAuthView = !state.loading && !state.error && !state.currentUser;
    document.body.classList.toggle("auth-view", isAuthView);

    if (state.loading) {
      app.innerHTML = `
        <div class="loading-page">
          <div class="spinner"></div>
          <p>Loading CampusConnect…</p>
        </div>`;
      return;
    }

    if (state.error) {
      app.innerHTML = `
        <div class="error-panel">
          <div class="empty-icon">${icon("alert", 26)}</div>
          <h3>Could not reach the server</h3>
          <p>${esc(state.error)}</p>
          <button type="button" class="btn btn-primary" data-action="retry">${icon("refresh", 16)} Try again</button>
        </div>`;
      return;
    }

    const user = currentUser();
    if (!user) {
      app.innerHTML = authHtml();
      return;
    }

    app.innerHTML =
      heroHtml(user) +
      statsHtml(user) +
      upcomingRailHtml() +
      toolbarHtml(user) +
      `<div id="contentSlot">${contentHtml(user)}</div>`;
  }

  function upcomingRailHtml() {
    const now = Date.now();
    const soonest = state.events
      .filter((e) => {
        if (!e.starts_at || e.effective_status === "closed" || e.effective_status === "cancelled") return false;
        const t = new Date(e.starts_at).getTime();
        return !Number.isNaN(t) && t >= now - 60 * 60 * 1000;
      })
      .sort((a, b) => new Date(a.starts_at).getTime() - new Date(b.starts_at).getTime())
      .slice(0, 4);
    if (!soonest.length) return "";
    return `
      <section class="upcoming-rail" aria-label="Coming up soon">
        <div class="rail-label">${icon("clock", 14)} Coming up</div>
        <div class="rail-list">
          ${soonest
            .map(
              (ev) => `
              <button type="button" class="rail-chip ${isEventToday(ev) ? "is-today" : ""}" data-action="details" data-id="${esc(ev.id)}">
                <span class="rail-when">${esc(formatEventWhen(ev))}</span>
                <span class="rail-title">${esc(ev.title)}</span>
                ${ev.location ? `<span class="rail-loc">${icon("map-pin", 12)} ${esc(ev.location)}</span>` : ""}
              </button>`
            )
            .join("")}
        </div>
      </section>`;
  }

  function renderContent() {
    const slot = $("#contentSlot");
    const user = currentUser();
    if (!slot || !user || state.loading || state.error) {
      renderMain();
      return;
    }
    slot.innerHTML = contentHtml(user);
    slot.classList.add("instant-grid");
  }

  function heroHtml(user) {
    const firstName = user.email.split("@")[0].replace(/^demo[._-]?/i, "").replace(/[._-]+/g, " ");
    const safeName = firstName ? firstName.charAt(0).toUpperCase() + firstName.slice(1) : "there";
    const cta = isOrganizer(user)
      ? `<button type="button" class="btn btn-primary" data-action="open-create">${icon("plus", 17)} Host an event</button>`
      : `<button type="button" class="btn btn-primary" data-action="go-discover">${icon("calendar", 17)} Browse events</button>`;
    return `
      <section class="hero">
        <div class="hero-copy">
          <h1>Hey ${esc(safeName)}, here’s what’s on campus.</h1>
          <p>Workshops, meetups and everything else students are putting on. Grab a seat in one click, or post your own event for the whole campus.</p>
        </div>
        <div class="hero-cta">${cta}</div>
      </section>`;
  }

  function statsHtml(user) {
    const openCount = state.events.filter((e) => e.effective_status === "open").length;
    const totalRegs = state.events.reduce((sum, e) => sum + e.registered_count, 0);
    const myRegs = state.events.filter((e) => isRegistered(e, user)).length;
    const items = [
      { value: openCount, label: "Events open now" },
      { value: totalRegs, label: "Seats taken" },
      { value: myRegs, label: "Your registrations" },
      { value: state.users.length, label: "People on campus" },
    ];
    return `<section class="pulse" aria-label="Campus at a glance">${items
      .map(
        (item) => `
        <div class="pulse-item">
          <span class="pulse-value">${item.value}</span>
          <span class="pulse-label">${item.label}</span>
        </div>`
      )
      .join("")}</section>`;
  }

  function toolbarHtml(user) {
    const mineCount = state.events.filter((e) => isRegistered(e, user)).length;
    const savedCount = state.events.filter((e) => e.is_saved).length;
    const myEvents = state.events.filter((e) => e.organizer_id === user.id);
    const tabs = [
      { id: "discover", label: "Discover", count: state.events.length },
      { id: "mine", label: "My registrations", count: mineCount },
      { id: "saved", label: "Saved", count: savedCount },
    ];
    if (isOrganizer(user)) tabs.push({ id: "manage", label: "Manage events", count: myEvents.length });
    tabs.push({ id: "people", label: "People", count: state.users.length });

    const showFilters = ["discover", "saved", "manage"].includes(state.tab);
    const filterDefs = [
      ["all", "All"],
      ["open", "Open"],
      ["full", "Full"],
      ["closed", "Closed"],
    ];
    const dateDefs = [
      ["all", "Any time"],
      ["today", "Today"],
      ["week", "This week"],
    ];
    return `
      <div class="toolbar">
        <div class="tabs" role="tablist">
          ${tabs
            .map(
              (t) => `
              <button type="button" role="tab" aria-selected="${state.tab === t.id}" class="tab ${state.tab === t.id ? "active" : ""}" data-action="set-tab" data-tab="${t.id}">
                ${esc(t.label)} <span class="tab-count">${t.count}</span>
              </button>`
            )
            .join("")}
        </div>
        ${
          showFilters
            ? `<div class="filters">
                ${filterDefs
                  .map(
                    ([id, label]) =>
                      `<button type="button" class="pill ${state.filter === id ? "active" : ""}" data-action="set-filter" data-filter="${id}">${label}</button>`
                  )
                  .join("")}
              </div>`
            : ""
        }
      </div>
      ${
        showFilters
          ? `<div class="discovery-bar">
              <div class="date-pills">
                ${dateDefs
                  .map(
                    ([id, label]) =>
                      `<button type="button" class="mini-pill ${state.dateFilter === id ? "active" : ""}" data-action="set-date-filter" data-date="${id}">${label}</button>`
                  )
                  .join("")}
              </div>
              <div class="select-group">
                <label class="sr-only" for="categorySelect">Filter by category</label>
                <select id="categorySelect" class="control-select" aria-label="Filter by category">
                  <option value="all" ${state.categoryFilter === "all" ? "selected" : ""}>All categories</option>
                  ${state.categories
                    .map(
                      (cat) =>
                        `<option value="${esc(cat)}" ${state.categoryFilter === cat ? "selected" : ""}>${esc(cat)}</option>`
                    )
                    .join("")}
                </select>
                <label class="sr-only" for="sortSelect">Sort events</label>
                <select id="sortSelect" class="control-select" aria-label="Sort events">
                  <option value="upcoming" ${state.sortBy === "upcoming" ? "selected" : ""}>Sort: Upcoming</option>
                  <option value="newest" ${state.sortBy === "newest" ? "selected" : ""}>Sort: Newest</option>
                  <option value="popular" ${state.sortBy === "popular" ? "selected" : ""}>Sort: Most popular</option>
                </select>
              </div>
            </div>`
          : ""
      }`;
  }

  function matchesSearch(event) {
    const q = state.search.trim().toLowerCase();
    if (!q) return true;
    return (
      event.title.toLowerCase().includes(q) ||
      (event.description || "").toLowerCase().includes(q) ||
      (event.location || "").toLowerCase().includes(q) ||
      (event.category || "").toLowerCase().includes(q) ||
      (event.organizer_email || "").toLowerCase().includes(q) ||
      event.attendees.some((a) => a.email.toLowerCase().includes(q))
    );
  }

  function sortEvents(events) {
    const copy = events.slice();
    if (state.sortBy === "popular") {
      copy.sort((a, b) => b.registered_count - a.registered_count || a.title.localeCompare(b.title));
      return copy;
    }
    if (state.sortBy === "newest") {
      copy.sort((a, b) => {
        const ta = a.created_at ? new Date(a.created_at).getTime() : 0;
        const tb = b.created_at ? new Date(b.created_at).getTime() : 0;
        return tb - ta || a.title.localeCompare(b.title);
      });
      return copy;
    }
    // upcoming (default): open events with soonest start first
    copy.sort((a, b) => {
      const openDiff = (a.effective_status !== "open") - (b.effective_status !== "open");
      if (openDiff) return openDiff;
      const sa = a.starts_at ? new Date(a.starts_at).getTime() : Number.MAX_SAFE_INTEGER;
      const sb = b.starts_at ? new Date(b.starts_at).getTime() : Number.MAX_SAFE_INTEGER;
      if (sa !== sb) return sa - sb;
      return a.title.localeCompare(b.title);
    });
    return copy;
  }

  function contentHtml(user) {
    if (state.tab === "people") return peopleHtml(user);

    let events = state.events.slice();
    if (state.tab === "mine") events = events.filter((e) => isRegistered(e, user));
    if (state.tab === "saved") events = events.filter((e) => e.is_saved);
    if (state.tab === "manage") events = events.filter((e) => e.organizer_id === user.id);

    events = events.filter((e) => matchesSearch(e));

    if (["discover", "saved", "manage"].includes(state.tab)) {
      if (state.filter !== "all") {
        events = events.filter((e) => {
          if (state.filter === "open") return e.effective_status === "open";
          if (state.filter === "full") return e.effective_status === "full";
          if (state.filter === "closed") return e.effective_status === "closed" || e.effective_status === "cancelled";
          return true;
        });
      }
      if (state.categoryFilter !== "all") {
        events = events.filter((e) => (e.category || "Other") === state.categoryFilter);
      }
      if (state.dateFilter === "today") {
        events = events.filter(isEventToday);
      } else if (state.dateFilter === "week") {
        events = events.filter(isEventThisWeek);
      }
      events = sortEvents(events);
    }

    if (!events.length) return emptyHtml(user);
    return `<section class="events-grid">${events.map((e) => eventCardHtml(e, user)).join("")}</section>`;
  }

  function emptyHtml(user) {
    if (state.search.trim()) {
      return `
        <div class="empty-state">
          <div class="empty-icon">${icon("search", 26)}</div>
          <h3>No matches for “${esc(state.search.trim())}”</h3>
          <p>Try a different title, category, location, organizer, or attendee.</p>
          <button type="button" class="btn btn-secondary" data-action="clear-search">Clear search</button>
        </div>`;
    }
    if (state.tab === "saved") {
      return `
        <div class="empty-state">
          <div class="empty-icon">${icon("bookmark", 26)}</div>
          <h3>No saved events yet</h3>
          <p>Tap the bookmark icon on any event card to shortlist it for later.</p>
          <button type="button" class="btn btn-primary" data-action="go-discover">${icon("calendar", 16)} Browse events</button>
        </div>`;
    }
    if (state.dateFilter !== "all" || state.categoryFilter !== "all" || state.filter !== "all") {
      return `
        <div class="empty-state">
          <div class="empty-icon">${icon("calendar", 26)}</div>
          <h3>No events match these filters</h3>
          <p>Reset your date, category, or status filters to see more on campus.</p>
          <button type="button" class="btn btn-secondary" data-action="reset-filters">Reset filters</button>
        </div>`;
    }
    if (state.tab === "mine") {
      return `
        <div class="empty-state">
          <div class="empty-icon">${icon("ticket", 26)}</div>
          <h3>You haven’t registered yet</h3>
          <p>Find a workshop or meetup that interests you and grab your spot.</p>
          <button type="button" class="btn btn-primary" data-action="go-discover">${icon("calendar", 16)} Browse events</button>
        </div>`;
    }
    if (state.tab === "manage") {
      return `
        <div class="empty-state">
          <div class="empty-icon">${icon("calendar", 26)}</div>
          <h3>No events hosted yet</h3>
          <p>Create your first event and watch registrations roll in.</p>
          <button type="button" class="btn btn-primary" data-action="open-create">${icon("plus", 16)} New event</button>
        </div>`;
    }
    return `
      <div class="empty-state">
        <div class="empty-icon">${icon("calendar", 26)}</div>
        <h3>No events to show</h3>
        <p>${isOrganizer(user) ? "Create the first event for your campus." : "Check back soon for new campus events."}</p>
        ${isOrganizer(user) ? `<button type="button" class="btn btn-primary" data-action="open-create">${icon("plus", 16)} New event</button>` : ""}
      </div>`;
  }

  function statusPill(status) {
    const labels = { open: "Open", full: "Full", closed: "Closed", cancelled: "Cancelled" };
    const label = labels[status] || status;
    return `<span class="status-pill ${esc(status)}"><span class="dot"></span>${esc(label)}</span>`;
  }

  function eventCardHtml(event, user) {
    const registered = isRegistered(event, user);
    const isHost = event.organizer_id === user.id;
    const capacity = Number(event.capacity) || 0;
    const pct = capacity ? Math.min(100, Math.round((event.registered_count / capacity) * 100)) : 0;
    const progressTone = pct >= 100 ? "full" : pct >= 75 ? "warn" : "";
    const spotsLabel =
      event.spots_left === null
        ? `${capacity} seats`
        : event.spots_left > 0
        ? `${event.spots_left} spot${event.spots_left === 1 ? "" : "s"} left`
        : "No spots left";

    const attendeesHtml = event.attendees.length
      ? `<div class="attendee-row">
           <div class="avatar-stack">
             ${event.attendees.slice(0, 4).map((a) => avatarHtml({ id: a.user_id, email: a.email })).join("")}
           </div>
           ${
             event.registered_count > 4
               ? `<span class="more">+${event.registered_count - 4} going</span>`
               : `<span class="more">${registered ? "You’re going" : `${event.registered_count} going`}</span>`
           }
         </div>`
      : `<div class="attendee-row"><span class="more">Be the first to register</span></div>`;

    let primaryAction;
    if (registered) {
      primaryAction = `<button type="button" class="btn btn-secondary btn-sm" data-action="cancel" data-id="${esc(event.id)}">${icon("x", 15)} Cancel registration</button>`;
    } else if (event.effective_status === "full") {
      if (event.is_waitlisted) {
        primaryAction = `<button type="button" class="btn btn-secondary btn-sm" data-action="leave-waitlist" data-id="${esc(event.id)}">${icon("clock", 15)} Waitlist #${event.waitlist_position || "?"} · Leave</button>`;
      } else {
        primaryAction = `<button type="button" class="btn btn-secondary btn-sm waitlist-btn" data-action="join-waitlist" data-id="${esc(event.id)}">${icon("clock", 15)} Join waitlist${event.waitlist_count ? ` (${event.waitlist_count})` : ""}</button>`;
      }
    } else if (event.effective_status !== "open") {
      primaryAction = `<button type="button" class="btn btn-secondary btn-sm" disabled>${icon("lock", 15)} Registration ${esc(event.effective_status)}</button>`;
    } else {
      primaryAction = `<button type="button" class="btn btn-primary btn-sm" data-action="register" data-id="${esc(event.id)}">${icon("ticket", 15)} Register</button>`;
    }

    const manageAction =
      isHost && state.tab === "manage"
        ? `<button type="button" class="btn btn-secondary btn-sm" data-action="open-edit" data-id="${esc(event.id)}">${icon("edit", 15)} Edit</button>
           <button type="button" class="btn btn-secondary btn-sm" data-action="toggle-status" data-id="${esc(event.id)}">${icon(event.status === "open" ? "lock" : "check", 15)} ${event.status === "open" ? "Close" : "Reopen"}</button>`
        : "";

    const whenLabel = formatEventWhen(event);
    const metaRows = [];
    if (whenLabel) {
      metaRows.push(`<div class="event-meta-item ${isEventToday(event) ? "is-today" : ""}">${icon("clock", 14)}<span>${esc(whenLabel)}</span></div>`);
    }
    if (event.location) {
      metaRows.push(`<div class="event-meta-item">${icon("map-pin", 14)}<span>${esc(event.location)}</span></div>`);
    }

    return `
      <article class="event-card">
        <div class="event-cover" style="${coverTheme(event.id || event.title)}">
          <span class="cover-initials">${esc(eventInitials(event.title))}</span>
          <div class="cover-right">
            ${statusPill(event.effective_status)}
            <button type="button" class="bookmark-btn ${event.is_saved ? "saved" : ""}" data-action="toggle-save" data-id="${esc(event.id)}" title="${event.is_saved ? "Remove bookmark" : "Save event"}" aria-label="${event.is_saved ? "Remove bookmark" : "Save event"}" aria-pressed="${Boolean(event.is_saved)}">
              ${icon(event.is_saved ? "bookmark-fill" : "bookmark", 16)}
            </button>
          </div>
        </div>
        <div class="event-body">
          <div class="card-tags">
            <span class="category-chip ${categoryClass(event.category)}">${esc(event.category || "Other")}</span>
            ${isEventToday(event) ? `<span class="today-chip">Today</span>` : ""}
          </div>
          <h3 class="event-title" title="${esc(event.title)}">${esc(event.title)}</h3>
          ${metaRows.length ? `<div class="event-meta-list">${metaRows.join("")}</div>` : ""}
          ${event.description ? `<p class="event-desc">${esc(event.description)}</p>` : ""}
          <div class="event-host">
            ${avatarHtml({ id: event.organizer_id, email: event.organizer_email }, "sm")}
            <span>Hosted by ${esc(event.organizer_email)}</span>
            ${isHost ? `<span class="you-tag">You</span>` : ""}
          </div>
          <div class="capacity-block">
            <div class="capacity-head">
              <span><strong>${event.registered_count}</strong> of <strong>${capacity}</strong> registered${event.waitlist_count ? ` · <strong>${event.waitlist_count}</strong> waiting` : ""}</span>
              <span>${esc(spotsLabel)}</span>
            </div>
            <div class="progress ${progressTone}"><span style="width:${pct}%"></span></div>
          </div>
          ${attendeesHtml}
          ${
            event.announcement_count > 0
              ? `<div class="ann-card-chip">${icon("message", 13)} ${event.announcement_count} announcement${event.announcement_count === 1 ? "" : "s"}</div>`
              : ""
          }
        </div>
        <div class="event-actions">
          ${primaryAction}
          ${manageAction}
          <button type="button" class="btn btn-ghost btn-sm" data-action="details" data-id="${esc(event.id)}">Details</button>
        </div>
      </article>`;
  }

  function peopleHtml(user) {
    const q = state.search.trim().toLowerCase();
    const users = state.users.filter(
      (u) => !q || u.email.toLowerCase().includes(q) || (u.role || "").toLowerCase().includes(q)
    );
    if (!users.length) {
      return `
        <div class="empty-state">
          <div class="empty-icon">${icon("users", 26)}</div>
          <h3>No people match your search</h3>
          <p>Clear the search to see everyone on CampusConnect.</p>
          ${q ? `<button type="button" class="btn btn-secondary" data-action="clear-search">Clear search</button>` : ""}
        </div>`;
    }

    return `<section class="people-grid">${users
      .map((u) => {
        const hosted = state.events.filter((e) => e.organizer_id === u.id).length;
        const registered = state.events.reduce(
          (sum, e) => sum + e.attendees.filter((a) => a.user_id === u.id).length,
          0
        );
        const detail =
          u.role === "organizer"
            ? `${hosted} event${hosted === 1 ? "" : "s"} hosted · ${registered} registration${registered === 1 ? "" : "s"}`
            : `${registered} registration${registered === 1 ? "" : "s"}`;
        return `
          <div class="person-card ${u.id === user.id ? "me" : ""}">
            ${avatarHtml(u, "lg")}
            <div class="person-info">
              <div class="person-email" title="${esc(u.email)}">${esc(u.email)}</div>
              <div class="person-sub">
                <span class="role-badge ${u.role === "organizer" ? "organizer" : "attendee"}">${esc(u.role || "member")}</span>
                ${u.id === user.id ? `<span class="you-tag" style="font-size:10.5px;font-weight:700;color:#4f46e5">You</span>` : ""}
              </div>
              <div class="person-sub">${esc(detail)}</div>
            </div>
          </div>`;
      })
      .join("")}</section>`;
  }

  /* ------------------------------------------------------------------ */
  /*  Modals                                                             */
  /* ------------------------------------------------------------------ */

  function stopChatPolling() {
    if (chatPollTimer) {
      clearInterval(chatPollTimer);
      chatPollTimer = null;
    }
  }

  function startChatPolling(fn) {
    stopChatPolling();
    chatPollTimer = setInterval(fn, 15000);
  }

  async function fetchEventAnnouncements(eventId, { silent = false } = {}) {
    if (!silent) {
      state.eventAnnouncements = {
        eventId,
        items: [],
        loading: true,
        error: null,
        ready: true,
        canPost: false,
      };
      renderModal();
    }
    try {
      const data = await api(`/api/events/${encodeURIComponent(eventId)}/announcements`);
      if (state.modal?.type !== "detail" || state.modal.eventId !== eventId) return;
      const items = data.announcements || [];
      const seenBefore = getSeenIds();
      state.eventAnnouncements = {
        eventId,
        items: items.map((item) => ({
          ...item,
          is_new: item.author_id !== currentUser()?.id && !seenBefore.has(item.id),
        })),
        loading: false,
        error: null,
        ready: data.announcements_ready !== false,
        canPost: Boolean(data.can_post),
      };
      const ev = getEvent(eventId);
      if (ev) ev.announcement_count = state.eventAnnouncements.items.length;
      markAnnouncementsSeen(items.map((item) => item.id));
      renderChatSection();
    } catch (error) {
      if (state.modal?.type !== "detail" || state.modal.eventId !== eventId) return;
      state.eventAnnouncements = {
        eventId,
        items: [],
        loading: false,
        error: error.message || "Could not load announcements.",
        ready: true,
        canPost: false,
      };
      renderChatSection();
    }
  }

  async function fetchInboxAnnouncements({ silent = false } = {}) {
    if (!silent) {
      state.inboxAnnouncements = { items: [], loading: true, error: null, ready: true };
      renderModal();
    }
    try {
      const data = await api("/api/announcements");
      if (state.modal?.type !== "announcements-inbox") return;
      const items = data.announcements || [];
      const seenBefore = getSeenIds();
      state.inboxAnnouncements = {
        items: items.map((item) => ({
          ...item,
          is_new: item.author_id !== currentUser()?.id && !seenBefore.has(item.id),
        })),
        loading: false,
        error: null,
        ready: data.announcements_ready !== false,
      };
      markAnnouncementsSeen(items.map((item) => item.id));
      renderModal();
    } catch (error) {
      if (state.modal?.type !== "announcements-inbox") return;
      state.inboxAnnouncements = {
        items: [],
        loading: false,
        error: error.message || "Could not load announcements.",
        ready: true,
      };
      renderModal();
    }
  }

  function chatBubbleHtml(item, { showEventTag = false } = {}) {
    return `
      <div class="chat-bubble">
        <div class="chat-bubble-head">
          ${avatarHtml({ id: item.author_id, email: item.author_email }, "sm")}
          <div class="chat-bubble-meta">
            <span class="chat-author">${esc(item.author_email)}</span>
            <span class="role-badge organizer">organizer</span>
            ${item.is_new ? `<span class="new-pill">New</span>` : ""}
            ${showEventTag ? `<button type="button" class="chat-event-link" data-action="details" data-id="${esc(item.event_id)}">${esc(item.event_title || "Event")}</button>` : ""}
            <span class="chat-time">${esc(relativeTime(item.created_at))}</span>
          </div>
          ${item.is_owner ? `<button type="button" class="chat-del-btn" data-action="delete-announcement" data-event-id="${esc(item.event_id)}" data-id="${esc(item.id)}" title="Delete announcement" aria-label="Delete announcement">${icon("x", 14)}</button>` : ""}
        </div>
        <p class="chat-text">${esc(item.message)}</p>
      </div>`;
  }

  function eventChatSectionHtml(event) {
    const user = currentUser();
    const isHost = event.organizer_id === user.id;
    const registered = isRegistered(event, user);

    if (!isHost && !registered) {
      return `
        <section class="chatbox-section">
          <div class="chatbox-head">
            <h3 class="detail-section-title" style="margin:0">${icon("message", 13)} Announcements chatbox</h3>
          </div>
          <div class="attendee-empty">Register for this event to see announcements from the organizer.</div>
        </section>`;
    }

    const ann = state.eventAnnouncements.eventId === event.id
      ? state.eventAnnouncements
      : { items: [], loading: true, error: null, ready: true, canPost: isHost };

    if (!ann.ready) {
      return `
        <section class="chatbox-section">
          <div class="chatbox-head">
            <h3 class="detail-section-title" style="margin:0">${icon("message", 13)} Announcements chatbox</h3>
          </div>
          <div class="chat-setup-note">
            <strong>Announcements table not set up yet.</strong> Run
            <code>supabase/migrations/002_announcements.sql</code> in the Supabase SQL Editor to enable organizer announcements.
          </div>
        </section>`;
    }

    let messagesBody = "";
    if (ann.loading) {
      messagesBody = `<div class="chat-empty">Loading announcements…</div>`;
    } else if (ann.error) {
      messagesBody = `<div class="chat-empty">${esc(ann.error)}</div>`;
    } else if (!ann.items.length) {
      messagesBody = `<div class="chat-empty">${isHost ? "No announcements yet. Post an update below for all registered participants." : "No announcements from the organizer yet."}</div>`;
    } else {
      messagesBody = ann.items.map((item) => chatBubbleHtml(item)).join("");
    }

    const footer = isHost
      ? `<form class="chat-composer" id="announcementForm" data-event-id="${esc(event.id)}" novalidate>
           <div class="form-error" id="annError"></div>
           <textarea class="chat-textarea" id="annMessage" name="message" maxlength="1000" placeholder="Write an announcement for all participants…" required></textarea>
           <div class="chat-composer-row">
             <span class="chat-hint">Visible to all registered participants · Ctrl+Enter to send</span>
             <button type="submit" class="btn btn-primary btn-sm" id="annSubmit">${icon("send", 14)} Send</button>
           </div>
         </form>`
      : `<div class="chat-readonly-note">${icon("lock", 13)} Only the organizer can post announcements in this chatbox.</div>`;

    return `
      <section class="chatbox-section">
        <div class="chatbox-head">
          <h3 class="detail-section-title" style="margin:0">${icon("message", 13)} Announcements (${ann.items.length})</h3>
          <button type="button" class="btn btn-ghost btn-sm" data-action="refresh-chat" data-id="${esc(event.id)}">${icon("refresh", 14)} Refresh</button>
        </div>
        <div class="chatbox-box">
          <div class="chatbox-messages" id="eventChatMessages">${messagesBody}</div>
          ${footer}
        </div>
      </section>`;
  }

  function renderChatSection() {
    if (state.modal?.type !== "detail") return;
    const event = getEvent(state.modal.eventId);
    const slot = $("#eventChatSlot");
    if (!event || !slot) {
      renderModal();
      return;
    }
    slot.innerHTML = eventChatSectionHtml(event);
    const scroller = $("#eventChatMessages");
    if (scroller) scroller.scrollTop = scroller.scrollHeight;
  }

  function announcementsInboxModalHtml() {
    const user = currentUser();
    const myHosted = state.events.filter((e) => e.organizer_id === user?.id);
    const inbox = state.inboxAnnouncements;

    let body = "";
    if (!inbox.ready) {
      body = `
        <div class="chat-setup-note">
          <strong>Announcements table not set up yet.</strong> Run
          <code>supabase/migrations/002_announcements.sql</code> in the Supabase SQL Editor to enable organizer announcements.
        </div>`;
    } else if (inbox.loading) {
      body = `<div class="chat-empty">Loading announcements…</div>`;
    } else if (inbox.error) {
      body = `<div class="chat-empty">${esc(inbox.error)}</div>`;
    } else if (!inbox.items.length) {
      body = `<div class="chat-empty">No announcements yet for your events. Updates from organizers will appear here.</div>`;
    } else {
      body = inbox.items.map((item) => chatBubbleHtml(item, { showEventTag: true })).join("");
    }

    const composer =
      inbox.ready && myHosted.length
        ? `<form class="chat-composer" id="inboxAnnouncementForm" novalidate>
             <div class="form-error" id="inboxAnnError"></div>
             <select class="input" id="inboxEventSelect" name="event_id" style="height:38px;font-size:13px">
               ${myHosted.map((ev) => `<option value="${esc(ev.id)}">${esc(ev.title)} (${ev.registered_count} going)</option>`).join("")}
             </select>
             <textarea class="chat-textarea" id="inboxAnnMessage" name="message" maxlength="1000" placeholder="Send an announcement to participants of the selected event…" required></textarea>
             <div class="chat-composer-row">
               <span class="chat-hint">Posts to the selected event's chatbox · Ctrl+Enter to send</span>
               <button type="submit" class="btn btn-primary btn-sm" id="inboxAnnSubmit">${icon("send", 14)} Post announcement</button>
             </div>
           </form>`
        : `<div class="chat-readonly-note">${icon("message", 13)} Showing announcements from events you've registered for or host.</div>`;

    return `
      <div class="modal-backdrop" data-action="backdrop-close">
        <div class="modal wide" role="dialog" aria-modal="true" aria-labelledby="inboxTitle">
          <div class="modal-head">
            <div>
              <h2 id="inboxTitle">Announcements chatbox</h2>
              <p>Latest updates from organizers across your events.</p>
            </div>
            <button type="button" class="modal-close" data-action="close-modal" aria-label="Close">${icon("x", 18)}</button>
          </div>
          <div class="modal-body">
            <div class="chatbox-head" style="margin-bottom:8px">
              <span class="detail-section-title" style="margin:0">${inbox.items.length} message${inbox.items.length === 1 ? "" : "s"}</span>
              <button type="button" class="btn btn-ghost btn-sm" data-action="refresh-inbox">${icon("refresh", 14)} Refresh</button>
            </div>
            <div class="chatbox-box">
              <div class="chatbox-messages tall">${body}</div>
              ${composer}
            </div>
          </div>
        </div>
      </div>`;
  }

  function openModal(modal) {
    if (!state.modal) lastFocusedEl = document.activeElement;
    stopChatPolling();
    state.modal = modal;
    renderModal();
    document.body.style.overflow = "hidden";
    if (modal.type === "detail") {
      const event = getEvent(modal.eventId);
      const user = currentUser();
      if (event && user && (event.organizer_id === user.id || isRegistered(event, user))) {
        fetchEventAnnouncements(modal.eventId);
        startChatPolling(() => fetchEventAnnouncements(modal.eventId, { silent: true }));
      }
    } else if (modal.type === "announcements-inbox") {
      fetchInboxAnnouncements();
      startChatPolling(() => fetchInboxAnnouncements({ silent: true }));
    }
  }

  function closeModal() {
    stopChatPolling();
    const hadDetail = state.modal?.type === "detail";
    state.modal = null;
    renderModal();
    document.body.style.overflow = "";
    if (hadDetail && new URLSearchParams(window.location.search).has("event")) {
      const url = new URL(window.location.href);
      url.searchParams.delete("event");
      window.history.replaceState({}, "", url.pathname + url.search + url.hash);
    }
    if (lastFocusedEl && typeof lastFocusedEl.focus === "function" && lastFocusedEl.isConnected) {
      lastFocusedEl.focus();
    }
    lastFocusedEl = null;
  }

  function renderModal() {
    const root = $("#modalRoot");
    if (!state.modal) {
      root.innerHTML = "";
      return;
    }
    if (state.modal.type === "announcements-inbox") {
      root.innerHTML = announcementsInboxModalHtml();
      return;
    }
    if (state.modal.type === "create") {
      root.innerHTML = createModalHtml();
      setTimeout(() => $("#eventTitle")?.focus(), 30);
      return;
    }
    if (state.modal.type === "edit") {
      const event = getEvent(state.modal.eventId);
      if (!event) {
        root.innerHTML = "";
        state.modal = null;
        document.body.style.overflow = "";
        return;
      }
      root.innerHTML = editModalHtml(event);
      setTimeout(() => $("#editEventTitle")?.focus(), 30);
      return;
    }
    if (state.modal.type === "confirm-delete") {
      const event = getEvent(state.modal.eventId);
      if (!event) {
        root.innerHTML = "";
        state.modal = null;
        document.body.style.overflow = "";
        return;
      }
      root.innerHTML = confirmDeleteModalHtml(event);
      setTimeout(() => $("#confirmDeleteBtn")?.focus(), 30);
      return;
    }
    if (state.modal.type === "detail") {
      const event = getEvent(state.modal.eventId);
      if (!event) {
        root.innerHTML = "";
        state.modal = null;
        document.body.style.overflow = "";
        return;
      }
      root.innerHTML = detailModalHtml(event);
      setTimeout(() => $(".modal-close", root)?.focus(), 30);
    }
  }

  function eventFormFieldsHtml(event = null) {
    const isEdit = Boolean(event);
    const minCap = isEdit ? Math.max(1, event.registered_count || 0) : 1;
    const prefix = isEdit ? "editEvent" : "event";
    const selectedCategory = event?.category || "Other";
    return `
      <div class="form-field">
        <label for="${prefix}Title">Event title</label>
        <input class="input" id="${prefix}Title" name="title" type="text" maxlength="120" value="${esc(event?.title || "")}" placeholder="e.g. Intro to Machine Learning" required />
      </div>
      <div class="form-row">
        <div class="form-field">
          <label for="${prefix}Category">Category</label>
          <select class="input" id="${prefix}Category" name="category">
            ${state.categories
              .map(
                (cat) =>
                  `<option value="${esc(cat)}" ${selectedCategory === cat ? "selected" : ""}>${esc(cat)}</option>`
              )
              .join("")}
          </select>
        </div>
        <div class="form-field">
          <label for="${prefix}Capacity">Capacity</label>
          <input class="input" id="${prefix}Capacity" name="capacity" type="number" min="${minCap}" max="10000" value="${esc(event?.capacity ?? 20)}" required />
          ${isEdit ? `<div class="hint">At least ${minCap} (${event.registered_count} going).</div>` : ""}
        </div>
      </div>
      <div class="form-row">
        <div class="form-field">
          <label for="${prefix}StartsAt">Starts at</label>
          <input class="input" id="${prefix}StartsAt" name="starts_at" type="datetime-local" value="${esc(toLocalDatetimeInput(event?.starts_at))}" />
        </div>
        <div class="form-field">
          <label for="${prefix}EndsAt">Ends at <span class="opt-tag">(optional)</span></label>
          <input class="input" id="${prefix}EndsAt" name="ends_at" type="datetime-local" value="${esc(toLocalDatetimeInput(event?.ends_at))}" />
        </div>
      </div>
      <div class="form-field">
        <label for="${prefix}Location">Location <span class="opt-tag">(optional)</span></label>
        <input class="input" id="${prefix}Location" name="location" type="text" maxlength="160" value="${esc(event?.location || "")}" placeholder="e.g. Student Union, Room 204 or Zoom link" />
      </div>
      <div class="form-field">
        <label for="${prefix}Description">Description <span class="opt-tag">(optional)</span></label>
        <textarea class="input form-textarea" id="${prefix}Description" name="description" maxlength="1000" placeholder="Share what to expect, who should join, or what to bring…">${esc(event?.description || "")}</textarea>
      </div>
      ${
        isEdit
          ? `<div class="form-field">
               <label for="editEventStatus">Status</label>
               <select class="input" id="editEventStatus" name="status">
                 <option value="open" ${event.status === "open" ? "selected" : ""}>Open</option>
                 <option value="closed" ${event.status === "closed" ? "selected" : ""}>Closed</option>
                 <option value="cancelled" ${event.status === "cancelled" ? "selected" : ""}>Cancelled</option>
               </select>
             </div>`
          : ""
      }`;
  }

  function editModalHtml(event) {
    return `
      <div class="modal-backdrop" data-action="backdrop-close">
        <div class="modal wide" role="dialog" aria-modal="true" aria-labelledby="editTitle">
          <div class="modal-head">
            <div>
              <h2 id="editTitle">Edit event</h2>
              <p>Update event details, schedule, seat capacity, or status.</p>
            </div>
            <button type="button" class="modal-close" data-action="close-modal" aria-label="Close">${icon("x", 18)}</button>
          </div>
          <div class="modal-body">
            <form id="editEventForm" data-id="${esc(event.id)}" novalidate>
              <div class="form-error" id="editError"></div>
              ${eventFormFieldsHtml(event)}
              <div class="modal-actions">
                <button type="button" class="btn btn-secondary" data-action="close-modal">Cancel</button>
                <button type="submit" class="btn btn-primary" id="editSubmit">${icon("check", 16)} Save changes</button>
              </div>
            </form>
          </div>
        </div>
      </div>`;
  }

  function confirmDeleteModalHtml(event) {
    return `
      <div class="modal-backdrop" data-action="backdrop-close">
        <div class="modal" role="dialog" aria-modal="true" aria-labelledby="deleteTitle">
          <div class="modal-head">
            <div>
              <h2 id="deleteTitle">Delete event?</h2>
              <p>This action cannot be undone.</p>
            </div>
            <button type="button" class="modal-close" data-action="close-modal" aria-label="Close">${icon("x", 18)}</button>
          </div>
          <div class="modal-body">
            <p class="confirm-copy">
              Are you sure you want to permanently delete <strong>${esc(event.title)}</strong>
              and all <strong>${event.registered_count}</strong> registration${event.registered_count === 1 ? "" : "s"}?
            </p>
            <div class="modal-actions">
              <button type="button" class="btn btn-secondary" data-action="close-modal">Cancel</button>
              <button type="button" class="btn btn-danger" id="confirmDeleteBtn" data-action="confirm-delete-event" data-id="${esc(event.id)}">${icon("trash", 16)} Delete event</button>
            </div>
          </div>
        </div>
      </div>`;
  }

  function createModalHtml() {
    return `
      <div class="modal-backdrop" data-action="backdrop-close">
        <div class="modal wide" role="dialog" aria-modal="true" aria-labelledby="createTitle">
          <div class="modal-head">
            <div>
              <h2 id="createTitle">Create a new event</h2>
              <p>Publish it to the CampusConnect noticeboard.</p>
            </div>
            <button type="button" class="modal-close" data-action="close-modal" aria-label="Close">${icon("x", 18)}</button>
          </div>
          <div class="modal-body">
            <form id="createEventForm" novalidate>
              <div class="form-error" id="createError"></div>
              ${eventFormFieldsHtml(null)}
              <div class="modal-actions">
                <button type="button" class="btn btn-secondary" data-action="close-modal">Cancel</button>
                <button type="submit" class="btn btn-primary" id="createSubmit">${icon("plus", 16)} Create event</button>
              </div>
            </form>
          </div>
        </div>
      </div>`;
  }

  function detailModalHtml(event) {
    const user = currentUser();
    const registered = isRegistered(event, user);
    const isHost = event.organizer_id === user.id;
    const capacity = Number(event.capacity) || 0;
    const pct = capacity ? Math.min(100, Math.round((event.registered_count / capacity) * 100)) : 0;
    const progressTone = pct >= 100 ? "full" : pct >= 75 ? "warn" : "";

    let actions = "";
    if (isHost) {
      const toggleLabel = event.status === "open" ? "Close registrations" : "Reopen registrations";
      const toggleIcon = event.status === "open" ? "lock" : "check";
      actions = `
        <button type="button" class="btn btn-secondary" data-action="open-edit" data-id="${esc(event.id)}">${icon("edit", 16)} Edit event</button>
        <button type="button" class="btn btn-secondary" data-action="toggle-status" data-id="${esc(event.id)}">${icon(toggleIcon, 16)} ${toggleLabel}</button>
        <button type="button" class="btn btn-danger" data-action="delete-event" data-id="${esc(event.id)}">${icon("trash", 16)} Delete event</button>`;
    } else if (registered) {
      actions = `<button type="button" class="btn btn-secondary" data-action="cancel" data-id="${esc(event.id)}">${icon("x", 16)} Cancel my registration</button>`;
    } else if (event.effective_status === "full") {
      if (event.is_waitlisted) {
        actions = `<button type="button" class="btn btn-secondary" data-action="leave-waitlist" data-id="${esc(event.id)}">${icon("clock", 16)} Leave waitlist (#${event.waitlist_position || "?"})</button>`;
      } else {
        actions = `<button type="button" class="btn btn-primary" data-action="join-waitlist" data-id="${esc(event.id)}">${icon("clock", 16)} Join waitlist${event.waitlist_count ? ` (${event.waitlist_count} waiting)` : ""}</button>`;
      }
    } else if (event.effective_status !== "open") {
      actions = `<button type="button" class="btn btn-secondary" disabled>${icon("lock", 16)} Registration ${esc(event.effective_status)}</button>`;
    } else {
      actions = `<button type="button" class="btn btn-primary" data-action="register" data-id="${esc(event.id)}">${icon("ticket", 16)} Register for this event</button>`;
    }

    const attendees = event.attendees.length
      ? `<ul class="attendee-list">${event.attendees
          .map(
            (a) => `
            <li class="attendee-item">
              ${avatarHtml({ id: a.user_id, email: a.email }, "sm")}
              <div class="who">
                <div class="email">${esc(a.email)} ${a.user_id === user.id ? `<span class="you-tag">You</span>` : ""}</div>
                <div class="when">${esc(a.role || "member")} · registered ${esc(relativeTime(a.registered_at))}</div>
              </div>
            </li>`
          )
          .join("")}</ul>`
      : `<div class="attendee-empty">No one has registered yet. Be the first!</div>`;

    const waitlistSection =
      isHost && Array.isArray(event.waitlist) && event.waitlist.length
        ? `<div class="waitlist-panel">
             <h3 class="detail-section-title" style="margin:18px 0 8px">Waitlist (${event.waitlist.length})</h3>
             <ul class="attendee-list">${event.waitlist
               .map(
                 (w) => `
                 <li class="attendee-item">
                   <span class="wl-pos">#${w.position}</span>
                   ${avatarHtml({ id: w.user_id, email: w.email }, "sm")}
                   <div class="who">
                     <div class="email">${esc(w.email)}</div>
                     <div class="when">joined waitlist ${esc(relativeTime(w.joined_at))}</div>
                   </div>
                 </li>`
               )
               .join("")}</ul>
           </div>`
        : "";

    const rangeLabel = formatEventRange(event);
    const gcalUrl = googleCalendarUrl(event);

    return `
      <div class="modal-backdrop" data-action="backdrop-close">
        <div class="modal wide" role="dialog" aria-modal="true" aria-labelledby="detailTitle">
          <div class="detail-cover" style="${coverTheme(event.id || event.title)}">
            <span class="cover-initials">${esc(eventInitials(event.title))}</span>
            <div class="cover-right">
              ${statusPill(event.effective_status)}
              <button type="button" class="bookmark-btn ${event.is_saved ? "saved" : ""}" data-action="toggle-save" data-id="${esc(event.id)}" title="${event.is_saved ? "Remove bookmark" : "Save event"}" aria-label="${event.is_saved ? "Remove bookmark" : "Save event"}">
                ${icon(event.is_saved ? "bookmark-fill" : "bookmark", 16)}
              </button>
            </div>
          </div>
          <div class="modal-head">
            <div>
              <div class="card-tags" style="margin-bottom:8px">
                <span class="category-chip ${categoryClass(event.category)}">${esc(event.category || "Other")}</span>
                ${isEventToday(event) ? `<span class="today-chip">Today</span>` : ""}
              </div>
              <h2 id="detailTitle">${esc(event.title)}</h2>
              <p>Hosted by ${esc(event.organizer_email)} ${isHost ? "· You are the organizer" : ""}</p>
            </div>
            <button type="button" class="modal-close" data-action="close-modal" aria-label="Close">${icon("x", 18)}</button>
          </div>
          <div class="modal-body">
            ${
              rangeLabel || event.location
                ? `<div class="detail-meta-card">
                     ${rangeLabel ? `<div class="detail-meta-row">${icon("clock", 16)} <span>${esc(rangeLabel)}</span></div>` : ""}
                     ${event.location ? `<div class="detail-meta-row">${icon("map-pin", 16)} <span>${esc(event.location)}</span></div>` : ""}
                   </div>`
                : ""
            }
            ${event.description ? `<p class="detail-description">${esc(event.description)}</p>` : ""}
            <div class="detail-utility-bar">
              <button type="button" class="btn btn-secondary btn-sm" data-action="share-event" data-id="${esc(event.id)}">${icon("share", 14)} Copy link</button>
              <button type="button" class="btn btn-secondary btn-sm" data-action="toggle-save" data-id="${esc(event.id)}">${icon(event.is_saved ? "bookmark-fill" : "bookmark", 14)} ${event.is_saved ? "Saved" : "Save"}</button>
              ${
                event.starts_at
                  ? `<a class="btn btn-secondary btn-sm" href="${esc(gcalUrl)}" target="_blank" rel="noopener noreferrer">${icon("calendar", 14)} Google Calendar</a>
                     <a class="btn btn-secondary btn-sm" href="/api/events/${encodeURIComponent(event.id)}/calendar.ics">${icon("download", 14)} Download .ics</a>`
                  : ""
              }
            </div>
            <div class="detail-summary">
              <div class="detail-tile"><strong>${event.registered_count}</strong><span>Registered</span></div>
              <div class="detail-tile"><strong>${capacity}</strong><span>Capacity</span></div>
              <div class="detail-tile"><strong>${event.waitlist_count ? event.waitlist_count : event.spots_left === null ? "∞" : event.spots_left}</strong><span>${event.waitlist_count ? "Waitlisted" : "Spots left"}</span></div>
            </div>
            <div class="capacity-block" style="margin-bottom:18px">
              <div class="capacity-head">
                <span>Seats filled</span>
                <span><strong>${pct}%</strong></span>
              </div>
              <div class="progress ${progressTone}"><span style="width:${pct}%"></span></div>
            </div>
            <h3 class="detail-section-title">Attendees (${event.registered_count})</h3>
            ${attendees}
            ${waitlistSection}
            <div id="eventChatSlot">${eventChatSectionHtml(event)}</div>
            <div class="modal-actions">${actions}</div>
          </div>
        </div>
      </div>`;
  }

  /* ------------------------------------------------------------------ */
  /*  Actions                                                            */
  /* ------------------------------------------------------------------ */

  async function withButtonBusy(button, fn) {
    if (!button) return fn();
    const original = button.innerHTML;
    button.disabled = true;
    button.innerHTML = `<span class="spinner light"></span> Working…`;
    try {
      return await fn();
    } finally {
      if (button.isConnected) {
        button.disabled = false;
        button.innerHTML = original;
      }
    }
  }

  async function handleAction(action, el) {
    const id = el.dataset.id;

    switch (action) {
      case "retry":
        if (state.currentUser) await loadData(true);
        else await bootstrapAuth();
        return;

      case "set-auth-mode":
        state.authMode = el.dataset.mode === "signup" ? "signup" : "login";
        state.authNotice = "";
        renderMain();
        setTimeout(() => $("#authEmail")?.focus(), 20);
        return;

      case "logout":
        await withButtonBusy(el, async () => {
          try {
            await api("/api/auth/logout", { method: "POST" }, { skipAuthRedirect: true });
          } catch {
            /* ignore logout network errors */
          }
          state.currentUser = null;
          state.users = [];
          state.events = [];
          state.unreadAnnouncements = [];
          state.unreadBannerDismissed = false;
          state.pendingLoginNotify = false;
          state.search = "";
          state.tab = "discover";
          state.filter = "all";
          state.authMode = "login";
          state.authNotice = "";
          $("#searchInput").value = "";
          closeUserMenu();
          closeModal();
          renderHeader();
          renderBanner();
          renderMain();
          toast("Signed out");
        });
        return;

      case "dismiss-banner":
        state.bannerDismissed = true;
        sessionStorage.setItem("cc_banner_dismissed", "1");
        renderBanner();
        return;

      case "dismiss-unread":
        state.unreadBannerDismissed = true;
        renderBanner();
        return;

      case "open-create":
        openModal({ type: "create" });
        return;

      case "open-edit":
        if (getEvent(id)) openModal({ type: "edit", eventId: id });
        return;

      case "open-announcements":
        if (!currentUser()) return;
        openModal({ type: "announcements-inbox" });
        return;

      case "refresh-chat":
        if (id) await fetchEventAnnouncements(id);
        return;

      case "refresh-inbox":
        await fetchInboxAnnouncements();
        return;

      case "delete-announcement": {
        const eventId = el.dataset.eventId;
        if (!eventId || !id) return;
        await withButtonBusy(el, async () => {
          try {
            await api(
              `/api/events/${encodeURIComponent(eventId)}/announcements/${encodeURIComponent(id)}`,
              { method: "DELETE" }
            );
            toast("Announcement deleted");
            if (state.modal?.type === "detail") {
              await fetchEventAnnouncements(eventId, { silent: true });
            } else if (state.modal?.type === "announcements-inbox") {
              await fetchInboxAnnouncements({ silent: true });
              const ev = getEvent(eventId);
              if (ev && ev.announcement_count > 0) ev.announcement_count -= 1;
              renderHeader();
            }
          } catch (error) {
            if (error.status !== 401) toast(error.message, "error");
          }
        });
        return;
      }

      case "close-modal":
        closeModal();
        return;

      case "backdrop-close":
        if (el.classList.contains("modal-backdrop")) closeModal();
        return;

      case "go-discover":
        state.tab = "discover";
        state.filter = "all";
        renderMain();
        window.scrollTo({ top: 0, behavior: "smooth" });
        return;

      case "clear-search":
        state.search = "";
        $("#searchInput").value = "";
        renderContent();
        return;

      case "set-tab":
        state.tab = el.dataset.tab;
        renderMain();
        return;

      case "set-filter":
        state.filter = el.dataset.filter;
        renderMain();
        return;

      case "set-date-filter":
        state.dateFilter = el.dataset.date || "all";
        renderMain();
        return;

      case "reset-filters":
        state.filter = "all";
        state.dateFilter = "all";
        state.categoryFilter = "all";
        renderMain();
        return;

      case "toggle-save": {
        const event = getEvent(id);
        if (!event) return;
        const nextSaved = !event.is_saved;
        try {
          await api(`/api/events/${encodeURIComponent(id)}/save`, {
            method: nextSaved ? "POST" : "DELETE",
          });
          event.is_saved = nextSaved;
          renderMain();
          if (state.modal?.type === "detail" && state.modal.eventId === id) renderModal();
          toast(nextSaved ? "Saved to your shortlist" : "Removed from saved");
        } catch (error) {
          if (error.status !== 401) toast(error.message, "error");
        }
        return;
      }

      case "join-waitlist": {
        await withButtonBusy(el, async () => {
          try {
            const data = await api(`/api/events/${encodeURIComponent(id)}/waitlist`, {
              method: "POST",
            });
            toast(`Joined waitlist (#${data.position} in line)`);
            await loadData();
          } catch (error) {
            if (error.status !== 401) toast(error.message, "error");
            if (error.status !== 401) await loadData();
          }
        });
        return;
      }

      case "leave-waitlist": {
        await withButtonBusy(el, async () => {
          try {
            await api(`/api/events/${encodeURIComponent(id)}/waitlist`, {
              method: "DELETE",
            });
            toast("Left the waitlist");
            await loadData();
          } catch (error) {
            if (error.status !== 401) toast(error.message, "error");
            if (error.status !== 401) await loadData();
          }
        });
        return;
      }

      case "share-event": {
        const url = shareUrlFor(id);
        try {
          if (navigator.clipboard?.writeText) {
            await navigator.clipboard.writeText(url);
            toast("Share link copied to clipboard");
          } else {
            window.prompt("Copy this event link:", url);
          }
        } catch {
          window.prompt("Copy this event link:", url);
        }
        return;
      }

      case "details":
        if (getEvent(id)) {
          openModal({ type: "detail", eventId: id });
          const url = new URL(window.location.href);
          url.searchParams.set("event", id);
          window.history.replaceState({}, "", url.toString());
        }
        return;

      case "register": {
        const user = currentUser();
        if (!user) return;
        await withButtonBusy(el, async () => {
          try {
            await api(`/api/events/${encodeURIComponent(id)}/register`, {
              method: "POST",
              body: JSON.stringify({}),
            });
            toast(`Registered for “${getEvent(id)?.title || "event"}”`);
            await loadData();
          } catch (error) {
            if (error.status !== 401) toast(error.message, "error");
            if (error.status !== 401) await loadData();
          }
        });
        return;
      }

      case "cancel": {
        const user = currentUser();
        if (!user) return;
        await withButtonBusy(el, async () => {
          try {
            const res = await api(`/api/events/${encodeURIComponent(id)}/register`, {
              method: "DELETE",
            });
            toast(
              res.promoted_from_waitlist
                ? "Registration cancelled · Next waitlisted person was promoted"
                : "Registration cancelled"
            );
            await loadData();
          } catch (error) {
            if (error.status !== 401) toast(error.message, "error");
            if (error.status !== 401) await loadData();
          }
        });
        return;
      }

      case "toggle-status": {
        const event = getEvent(id);
        if (!event) return;
        const next = event.status === "open" ? "closed" : "open";
        await withButtonBusy(el, async () => {
          try {
            await api(`/api/events/${encodeURIComponent(id)}`, {
              method: "PATCH",
              body: JSON.stringify({ status: next }),
            });
            toast(next === "open" ? "Event reopened" : "Event closed");
            await loadData();
          } catch (error) {
            toast(error.message, "error");
          }
        });
        return;
      }

      case "delete-event": {
        const event = getEvent(id);
        if (!event) return;
        openModal({ type: "confirm-delete", eventId: event.id });
        return;
      }

      case "confirm-delete-event": {
        const event = getEvent(id);
        if (!event) return;
        await withButtonBusy(el, async () => {
          try {
            await api(`/api/events/${encodeURIComponent(id)}`, { method: "DELETE" });
            toast("Event deleted");
            closeModal();
            await loadData();
          } catch (error) {
            toast(error.message, "error");
          }
        });
        return;
      }

      default:
        return;
    }
  }

  /* ------------------------------------------------------------------ */
  /*  User menu                                                          */
  /* ------------------------------------------------------------------ */

  function closeUserMenu() {
    $("#userMenu").hidden = true;
    $(".user-picker").classList.remove("open");
    $("#userBtn").setAttribute("aria-expanded", "false");
  }

  function toggleUserMenu() {
    const menu = $("#userMenu");
    const open = menu.hidden;
    menu.hidden = !open;
    $(".user-picker").classList.toggle("open", open);
    $("#userBtn").setAttribute("aria-expanded", String(open));
  }

  /* ------------------------------------------------------------------ */
  /*  Events                                                             */
  /* ------------------------------------------------------------------ */

  document.addEventListener("click", (event) => {
    const actionEl = event.target.closest("[data-action]");
    if (actionEl) {
      if (actionEl.dataset.action === "backdrop-close") {
        if (event.target === actionEl) {
          event.preventDefault();
          handleAction("backdrop-close", actionEl);
        }
        return;
      }
      event.preventDefault();
      handleAction(actionEl.dataset.action, actionEl);
      return;
    }
    if (!event.target.closest(".user-picker")) closeUserMenu();
  });

  $("#userBtn").addEventListener("click", (event) => {
    event.stopPropagation();
    if (state.loading || !state.currentUser) return;
    toggleUserMenu();
  });

  $("#app").addEventListener("submit", async (event) => {
    if (event.target.id !== "authForm") return;
    event.preventDefault();
    const form = event.target;
    const errorBox = $("#authError");
    const successBox = $("#authSuccess");
    const submit = $("#authSubmit");
    const email = form.elements.email.value.trim();
    const password = form.elements.password.value;
    const isSignup = state.authMode === "signup";
    const role = isSignup ? form.elements.role?.value || "attendee" : undefined;
    const invite_code = isSignup ? form.elements.invite_code?.value?.trim() || "" : undefined;

    errorBox.classList.remove("show");
    errorBox.textContent = "";
    successBox.classList.remove("show");
    successBox.textContent = "";
    state.authNotice = "";

    if (!email || !email.includes("@")) {
      errorBox.textContent = "Please enter a valid email address.";
      errorBox.classList.add("show");
      return;
    }
    if (password.length < 6) {
      errorBox.textContent = "Password must be at least 6 characters.";
      errorBox.classList.add("show");
      return;
    }

    await withButtonBusy(submit, async () => {
      try {
        if (isSignup) {
          const data = await api(
            "/api/auth/signup",
            {
              method: "POST",
              body: JSON.stringify({ email, password, role, ...(invite_code ? { invite_code } : {}) }),
            },
            { skipAuthRedirect: true }
          );
          if (data.requires_confirmation) {
            state.authMode = "login";
            state.authNotice = data.message || "Check your email to confirm your account, then sign in.";
            renderMain();
            return;
          }
          state.currentUser = data.user;
          state.writesEnabled = Boolean(data.writes_enabled);
          state.pendingLoginNotify = true;
          state.unreadBannerDismissed = false;
          toast(`Welcome, ${data.user.email}!`);
          await loadData(true);
        } else {
          const data = await api(
            "/api/auth/login",
            {
              method: "POST",
              body: JSON.stringify({ email, password }),
            },
            { skipAuthRedirect: true }
          );
          state.currentUser = data.user;
          state.writesEnabled = Boolean(data.writes_enabled);
          state.pendingLoginNotify = true;
          state.unreadBannerDismissed = false;
          toast(`Signed in as ${data.user.email}`);
          await loadData(true);
        }
      } catch (error) {
        errorBox.textContent = error.message;
        errorBox.classList.add("show");
      }
    });
  });

  $("#refreshBtn").addEventListener("click", async (event) => {
    const btn = event.currentTarget;
    btn.classList.add("spinning");
    try {
      await loadData();
      toast("Data refreshed");
    } finally {
      btn.classList.remove("spinning");
    }
  });

  const searchInput = $("#searchInput");
  searchInput.addEventListener("input", () => {
    state.search = searchInput.value;
    if (!state.loading && !state.error) renderContent();
  });

  $("#app").addEventListener("change", (event) => {
    if (event.target.id === "categorySelect") {
      state.categoryFilter = event.target.value || "all";
      renderContent();
    } else if (event.target.id === "sortSelect") {
      state.sortBy = event.target.value || "upcoming";
      renderContent();
    } else if (event.target.name === "role" && event.target.closest("#authForm")) {
      state.signupRole = event.target.value === "organizer" ? "organizer" : "attendee";
      if (state.organizerInviteRequired) {
        const emailVal = $("#authEmail")?.value || "";
        const passVal = $("#authPassword")?.value || "";
        renderMain();
        if ($("#authEmail")) $("#authEmail").value = emailVal;
        if ($("#authPassword")) $("#authPassword").value = passVal;
      }
    }
  });

  document.addEventListener("keydown", (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
      const active = document.activeElement;
      if (active && (active.id === "annMessage" || active.id === "inboxAnnMessage")) {
        event.preventDefault();
        active.closest("form")?.requestSubmit();
        return;
      }
    }
    if (event.key === "Escape") {
      if (state.modal) closeModal();
      else closeUserMenu();
      return;
    }
    if (event.key === "Tab" && state.modal) {
      const modal = $("#modalRoot .modal");
      if (!modal) return;
      const focusable = Array.from(
        modal.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])')
      );
      if (!focusable.length) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
      return;
    }
    if (event.key === "/" && !state.modal) {
      const active = document.activeElement;
      const typing = active && ["INPUT", "TEXTAREA", "SELECT"].includes(active.tagName);
      if (!typing) {
        event.preventDefault();
        searchInput.focus();
      }
    }
  });

  $("#modalRoot").addEventListener("submit", async (event) => {
    if (event.target.id === "announcementForm") {
      event.preventDefault();
      const form = event.target;
      const eventId = form.dataset.eventId;
      const errorBox = $("#annError");
      const submit = $("#annSubmit");
      const message = form.elements.message.value.trim();

      errorBox.classList.remove("show");
      errorBox.textContent = "";
      if (!message) {
        errorBox.textContent = "Write a message before sending.";
        errorBox.classList.add("show");
        return;
      }

      await withButtonBusy(submit, async () => {
        try {
          await api(`/api/events/${encodeURIComponent(eventId)}/announcements`, {
            method: "POST",
            body: JSON.stringify({ message }),
          });
          toast("Announcement sent to participants");
          form.reset();
          await fetchEventAnnouncements(eventId, { silent: true });
        } catch (error) {
          if (error.status !== 401) {
            errorBox.textContent = error.message;
            errorBox.classList.add("show");
          }
        }
      });
      return;
    }

    if (event.target.id === "inboxAnnouncementForm") {
      event.preventDefault();
      const form = event.target;
      const eventId = form.elements.event_id.value;
      const errorBox = $("#inboxAnnError");
      const submit = $("#inboxAnnSubmit");
      const message = form.elements.message.value.trim();

      errorBox.classList.remove("show");
      errorBox.textContent = "";
      if (!message) {
        errorBox.textContent = "Write a message before sending.";
        errorBox.classList.add("show");
        return;
      }

      await withButtonBusy(submit, async () => {
        try {
          await api(`/api/events/${encodeURIComponent(eventId)}/announcements`, {
            method: "POST",
            body: JSON.stringify({ message }),
          });
          toast("Announcement posted");
          form.reset();
          await fetchInboxAnnouncements({ silent: true });
          const ev = getEvent(eventId);
          if (ev) ev.announcement_count = (Number(ev.announcement_count) || 0) + 1;
          renderHeader();
        } catch (error) {
          if (error.status !== 401) {
            errorBox.textContent = error.message;
            errorBox.classList.add("show");
          }
        }
      });
      return;
    }

    if (event.target.id === "editEventForm") {
      event.preventDefault();
      const form = event.target;
      const eventId = form.dataset.id;
      const errorBox = $("#editError");
      const submit = $("#editSubmit");
      const title = form.elements.title.value.trim();
      const capacity = Number(form.elements.capacity.value);
      const status = form.elements.status.value;
      const category = form.elements.category.value || "Other";
      const starts_at = fromLocalDatetimeInput(form.elements.starts_at.value);
      const ends_at = fromLocalDatetimeInput(form.elements.ends_at.value);
      const location = form.elements.location.value.trim() || null;
      const description = form.elements.description.value.trim() || null;
      const current = getEvent(eventId);

      errorBox.classList.remove("show");
      errorBox.textContent = "";

      if (title.length < 3 || title.length > 120) {
        errorBox.textContent = "Title must be between 3 and 120 characters.";
        errorBox.classList.add("show");
        return;
      }
      if (!Number.isInteger(capacity) || capacity < 1 || capacity > 10000) {
        errorBox.textContent = "Capacity must be a whole number between 1 and 10000.";
        errorBox.classList.add("show");
        return;
      }
      if (starts_at && ends_at && new Date(ends_at) <= new Date(starts_at)) {
        errorBox.textContent = "End date/time must be after the start date/time.";
        errorBox.classList.add("show");
        return;
      }
      if (current && capacity < current.registered_count) {
        errorBox.textContent = `Capacity cannot be less than the current ${current.registered_count} registration(s).`;
        errorBox.classList.add("show");
        return;
      }

      await withButtonBusy(submit, async () => {
        try {
          await api(`/api/events/${encodeURIComponent(eventId)}`, {
            method: "PATCH",
            body: JSON.stringify({ title, capacity, status, category, starts_at, ends_at, location, description }),
          });
          toast(`Updated “${title}”`);
          closeModal();
          await loadData();
        } catch (error) {
          errorBox.textContent = error.message;
          errorBox.classList.add("show");
        }
      });
      return;
    }

    if (event.target.id !== "createEventForm") return;
    event.preventDefault();
    const form = event.target;
    const errorBox = $("#createError");
    const submit = $("#createSubmit");
    const title = form.elements.title.value.trim();
    const capacity = Number(form.elements.capacity.value);
    const category = form.elements.category.value || "Other";
    const starts_at = fromLocalDatetimeInput(form.elements.starts_at.value);
    const ends_at = fromLocalDatetimeInput(form.elements.ends_at.value);
    const location = form.elements.location.value.trim() || null;
    const description = form.elements.description.value.trim() || null;
    const user = currentUser();

    errorBox.classList.remove("show");
    errorBox.textContent = "";

    if (!user || user.role !== "organizer") {
      errorBox.textContent = "Only organizer accounts can create events.";
      errorBox.classList.add("show");
      return;
    }
    if (title.length < 3 || title.length > 120) {
      errorBox.textContent = "Title must be between 3 and 120 characters.";
      errorBox.classList.add("show");
      return;
    }
    if (!Number.isInteger(capacity) || capacity < 1 || capacity > 10000) {
      errorBox.textContent = "Capacity must be a whole number between 1 and 10000.";
      errorBox.classList.add("show");
      return;
    }
    if (starts_at && ends_at && new Date(ends_at) <= new Date(starts_at)) {
      errorBox.textContent = "End date/time must be after the start date/time.";
      errorBox.classList.add("show");
      return;
    }

    await withButtonBusy(submit, async () => {
      try {
        const data = await api("/api/events", {
          method: "POST",
          body: JSON.stringify({ title, capacity, category, starts_at, ends_at, location, description }),
        });
        toast(`Event “${data.event?.title || title}” created`);
        closeModal();
        state.tab = "manage";
        state.filter = "all";
        await loadData();
      } catch (error) {
        if (error.status !== 401) {
          errorBox.textContent = error.message;
          errorBox.classList.add("show");
        }
      }
    });
  });

  /* ------------------------------------------------------------------ */
  /*  Boot                                                               */
  /* ------------------------------------------------------------------ */

  bootstrapAuth();
})();
