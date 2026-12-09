(() => {
  "use strict";
  // When LiftLine is live on Google Play, put its listing URL here: every download button
  // switches to the store automatically. Until then they download the APK directly.
  const PLAY_URL = "";
  const APK_URL = "https://github.com/JavedRNC/LiftLine/releases/download/android-latest/LiftLine.apk";
  const RELEASE = "https://api.github.com/repos/JavedRNC/LiftLine/releases/tags/android-latest";

  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch { /* private mode */ } },
  };
  document.documentElement.classList.add("js");

  // ------------------------------------------------------------------ language
  const EN = {};
  $$("[data-i18n]").forEach((el) => { EN[el.dataset.i18n] = el.innerHTML; });
  let lang = store.get("lang") || ((navigator.language || "").toLowerCase().startsWith("hi") ? "hi" : "en");
  const t = (key) => (lang === "hi" && window.HI && window.HI[key]) || EN[key] || key;
  function applyLang(animate) {
    const swap = () => {
      document.documentElement.lang = lang;
      $$("[data-i18n]").forEach((el) => { el.innerHTML = t(el.dataset.i18n); });
      $$(".lang button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.lang === lang)));
      document.title = lang === "hi" ? "लिफ़्टलाइन · भारतीय जिम के लिए जिम मैनेजमेंट ऐप" : "LiftLine · Gym management app for Indian gyms";
      markNow();
      setupDownload();
    };
    if (!animate || reduce) return swap();
    document.body.classList.add("switching");
    setTimeout(() => { swap(); document.body.classList.remove("switching"); }, 180);
  }
  $$(".lang button").forEach((b) => b.addEventListener("click", () => {
    if (b.dataset.lang === lang) return;
    lang = b.dataset.lang;
    store.set("lang", lang);
    applyLang(true);
  }));

  // ------------------------------------------------------------------ scrolling gym background
  const floats = $$(".scene .f").map((el) => ({ el, sp: parseFloat(getComputedStyle(el).getPropertyValue("--sp")) || 0.3,
    rot: parseFloat(getComputedStyle(el).getPropertyValue("--rot")) || 0 }));
  const words = $(".scene .words");
  const floor = $(".floor");
  const header = $(".top");
  let ticking = false;
  function onScroll() {
    const y = window.scrollY;
    header.classList.toggle("scrolled", y > 10);
    if (reduce) return;
    // each item drifts up slower than the page (depth) and turns a little as you scroll
    for (const f of floats) f.el.style.transform = `translate3d(0, ${-y * f.sp}px, 0) rotate(${y * f.rot}deg)`;
    if (words) words.style.transform = `translate3d(${-y * 0.12}px, ${-y * 0.18}px, 0)`;
    if (floor) {
      floor.querySelector(".far").style.transform = `translateY(${y * 0.12}px)`;
      floor.querySelector(".near").style.transform = `translateY(${y * 0.05}px)`;
    }
    ticking = false;
  }
  window.addEventListener("scroll", () => { if (!ticking) { ticking = true; requestAnimationFrame(onScroll); } }, { passive: true });
  onScroll();

  // hero phone follows the pointer (desktop)
  const front = $(".p-front");
  const phones = $(".hero-phones");
  if (front && phones && !reduce && matchMedia("(pointer: fine)").matches) {
    phones.addEventListener("pointermove", (e) => {
      const r = phones.getBoundingClientRect();
      const x = (e.clientX - r.left) / r.width - 0.5;
      const yy = (e.clientY - r.top) / r.height - 0.5;
      front.style.setProperty("--ry", `${x * 18}deg`);
      front.style.setProperty("--rx", `${-yy * 12}deg`);
    });
    phones.addEventListener("pointerleave", () => { front.style.removeProperty("--ry"); front.style.removeProperty("--rx"); });
  }
  // feature cards glow where the pointer is
  $$(".card").forEach((c) => c.addEventListener("pointermove", (e) => {
    const r = c.getBoundingClientRect();
    c.style.setProperty("--mx", `${e.clientX - r.left}px`);
    c.style.setProperty("--my", `${e.clientY - r.top}px`);
  }));

  // ------------------------------------------------------------------ reveal + counters
  const countUp = (el) => {
    const target = Number(el.dataset.count);
    if (reduce) { el.textContent = target; return; }
    const t0 = performance.now();
    const step = (now) => {
      const p = Math.min(1, (now - t0) / 1100);
      el.textContent = Math.round(target * (1 - Math.pow(1 - p, 3)));
      if (p < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  };
  const io = new IntersectionObserver((entries) => {
    entries.forEach((e) => {
      if (!e.isIntersecting) return;
      e.target.classList.add("in");
      e.target.querySelectorAll("[data-count]").forEach(countUp);
      io.unobserve(e.target);
    });
  }, { threshold: 0.15, rootMargin: "0px 0px -40px 0px" });
  $$(".reveal").forEach((el, i) => { el.style.transitionDelay = `${(i % 4) * 70}ms`; io.observe(el); });

  // ------------------------------------------------------------------ role tabs
  const tabs = $$('[role="tab"]');
  function select(tab) {
    tabs.forEach((x) => {
      const on = x === tab;
      x.setAttribute("aria-selected", String(on));
      x.tabIndex = on ? 0 : -1;
      document.getElementById(x.getAttribute("aria-controls")).hidden = !on;
    });
  }
  tabs.forEach((tab, i) => {
    tab.addEventListener("click", () => select(tab));
    tab.addEventListener("keydown", (e) => {
      const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
      if (!d) return;
      const next = tabs[(i + d + tabs.length) % tabs.length];
      select(next);
      next.focus();
    });
  });

  // ------------------------------------------------------------------ the gym day, India time
  const toMin = (hhmm) => { const [h, m] = hhmm.split(":").map(Number); return h * 60 + m; };
  function indiaMinutes() {
    const parts = new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Kolkata", hour: "2-digit", minute: "2-digit", hour12: false }).formatToParts(new Date());
    const get = (k) => Number((parts.find((p) => p.type === k) || {}).value || 0);
    return (get("hour") % 24) * 60 + get("minute");
  }
  function markNow() {
    const now = indiaMinutes();
    $$(".timeline li").forEach((li) => {
      li.classList.toggle("now", now >= toMin(li.dataset.from) && now < toMin(li.dataset.to));
    });
  }
  markNow();
  setInterval(markNow, 60000);

  // ------------------------------------------------------------------ downloads
  function setupDownload() {
    const playLive = Boolean(PLAY_URL);
    const href = playLive ? PLAY_URL : APK_URL;
    ["dl-btn", "hero-dl"].forEach((id) => {
      const a = document.getElementById(id);
      if (!a) return;
      a.href = id === "hero-dl" && !playLive ? "#download" : href;
      if (playLive) { a.removeAttribute("download"); a.target = "_blank"; a.rel = "noopener"; }
    });
    if (playLive) {
      const small = $("#dl-small");
      if (small) small.textContent = lang === "hi" ? "इसे पाएँ" : "Get it on";
      const label = $("#dl-label");
      if (label) label.textContent = "Google Play";
      const soon = $("#play-soon");
      if (soon) soon.hidden = true;
    }
  }
  setupDownload();

  // latest build: size and date from the GitHub release
  fetch(RELEASE, { headers: { Accept: "application/vnd.github+json" } })
    .then((r) => (r.ok ? r.json() : null))
    .then((rel) => {
      const apk = rel && (rel.assets || []).find((a) => a.name.endsWith(".apk"));
      if (!apk) return;
      const mb = (apk.size / 1048576).toFixed(0);
      const day = new Date(apk.updated_at).toLocaleDateString(lang === "hi" ? "hi-IN" : "en-IN", { day: "numeric", month: "long", year: "numeric" });
      const el = $("#build");
      if (el) el.textContent = lang === "hi" ? `नवीनतम संस्करण · ${mb} MB · ${day}` : `Latest build · ${mb} MB · updated ${day}`;
    })
    .catch(() => {});

  applyLang(false);
})();
