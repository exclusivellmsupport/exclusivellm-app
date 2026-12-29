/* Exclusive LLM — site interactions */
(() => {
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];

  /* ---------- language: each page is TR or EN (separate URLs) ---------- */
  const setLang = (l) => { document.body.dataset.lang = l; restartRotator(); };
  const initial = document.body.dataset.lang || "tr";
  $$(".lang a").forEach((a) => a.addEventListener("click", () => { try { localStorage.setItem("lang", a.getAttribute("hreflang")); } catch (e) {} }));

  /* ---------- rotating headline word ---------- */
  let rotTimer = null;
  function restartRotator() {
    clearInterval(rotTimer);
    const lang = document.body.dataset.lang;
    const rot = $(`.rotator.${lang}`);
    if (!rot) return;
    const words = $$("span", rot);
    let i = 0;
    words.forEach((w, k) => { w.classList.toggle("on", k === 0); w.classList.remove("out"); });
    if (reduce) return;
    rotTimer = setInterval(() => {
      const cur = words[i];
      cur.classList.remove("on"); cur.classList.add("out");
      setTimeout(() => cur.classList.remove("out"), 650);
      i = (i + 1) % words.length;
      words[i].classList.add("on");
    }, 2600);
  }
  setLang(initial);

  /* ---------- header + year ---------- */
  const header = $("header.top");
  const onScroll = () => header.classList.toggle("scrolled", scrollY > 20);
  addEventListener("scroll", onScroll, { passive: true }); onScroll();
  const yr = $("#yr"); if (yr) yr.textContent = new Date().getFullYear();

  /* ---------- cursor spotlight + card glow ---------- */
  const spot = $(".spot");
  addEventListener("pointermove", (e) => {
    if (e.pointerType !== "mouse") return;
    spot.style.left = e.clientX + "px"; spot.style.top = e.clientY + "px";
    pointer.x = e.clientX; pointer.y = e.clientY; pointer.active = true;
  }, { passive: true });
  addEventListener("pointerleave", () => { pointer.active = false; });
  $$(".card").forEach((c) => c.addEventListener("pointermove", (e) => {
    const r = c.getBoundingClientRect();
    c.style.setProperty("--mx", e.clientX - r.left + "px");
    c.style.setProperty("--my", e.clientY - r.top + "px");
  }));

  /* ---------- 3D tilt (apps + phone) ---------- */
  if (!reduce && matchMedia("(hover: hover)").matches) {
    $$(".app").forEach((el) => {
      el.addEventListener("pointermove", (e) => {
        const r = el.getBoundingClientRect();
        const x = (e.clientX - r.left) / r.width - 0.5, y = (e.clientY - r.top) / r.height - 0.5;
        el.style.transform = `perspective(1400px) rotateY(${x * 5}deg) rotateX(${-y * 5}deg)`;
      });
      el.addEventListener("pointerleave", () => { el.style.transform = ""; });
    });
    const stage = $(".stage"), phone = $(".phone");
    if (stage && phone) stage.addEventListener("pointermove", (e) => {
      const r = stage.getBoundingClientRect();
      const x = (e.clientX - r.left) / r.width - 0.5, y = (e.clientY - r.top) / r.height - 0.5;
      phone.style.setProperty("--ry", `${-14 + x * 22}deg`); phone.style.setProperty("--rx", `${6 - y * 16}deg`);
    });
    if (stage && phone) stage.addEventListener("pointerleave", () => { phone.style.removeProperty("--ry"); phone.style.removeProperty("--rx"); });
  }

  /* ---------- game filters (home) ---------- */
  const filters = $(".filters");
  if (filters) {
    filters.hidden = false;
    filters.addEventListener("click", (e) => {
      const b = e.target.closest("button"); if (!b) return;
      $$("button", filters).forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
      $$(".apps .app").forEach((c) => { c.hidden = b.dataset.f !== "all" && c.dataset.cat !== b.dataset.f; });
    });
  }

  /* ---------- reveal on scroll + counters + meter ---------- */
  const io = new IntersectionObserver((entries) => {
    entries.forEach((en) => {
      if (!en.isIntersecting) return;
      const el = en.target;
      el.classList.add("in");
      if (el.classList.contains("meter")) el.classList.add("on");
      $$("[data-count]", el).forEach(countUp);
      io.unobserve(el);
    });
  }, { threshold: 0.18 });
  $$(".rv, .meter").forEach((el) => io.observe(el));
  function countUp(el) {
    const end = +el.dataset.count, pct = "pct" in el.dataset, tr = document.body.dataset.lang === "tr";
    const pre = pct && tr ? "%" : "", suf = pct && !tr ? "%" : "";
    if (reduce) { el.textContent = pre + end + suf; return; }
    const t0 = performance.now(), dur = 1600;
    const step = (t) => {
      const p = Math.min(1, (t - t0) / dur), v = Math.round(end * (1 - Math.pow(1 - p, 3)));
      el.textContent = pre + v + suf;
      if (p < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }

  /* ---------- measurement: Play / social clicks (works with whichever analytics is installed) ---------- */
  const track = (name, params) => {
    try {
      if (typeof window.gtag === "function") window.gtag("event", name, params);
      if (window.goatcounter && window.goatcounter.count)
        window.goatcounter.count({ path: name + "/" + Object.values(params).join("/"), title: name, event: true });
    } catch (e) {}
  };
  document.addEventListener("click", (e) => {
    const a = e.target.closest && e.target.closest("a[href]");
    if (!a) return;
    const lang = document.body.dataset.lang || "tr";
    if (a.dataset.play) track("play_click", { app: a.dataset.play, page: a.dataset.page || "", lang });
    else if (a.dataset.appstore) track("appstore_click", { app: a.dataset.appstore, page: a.dataset.page || "", lang });
    else if (/instagram\.com|tiktok\.com|youtube\.com|x\.com/.test(a.hostname)) track("social_click", { network: a.hostname.replace(/^www\./, ""), lang });
  });

  /* ---------- YouTube: load the player only on click ---------- */
  $$(".yt").forEach((el) => el.addEventListener("click", () => {
    const f = document.createElement("iframe");
    f.src = "https://www.youtube-nocookie.com/embed/" + el.dataset.id + "?autoplay=1&rel=0";
    f.allow = "autoplay; encrypted-media; picture-in-picture"; f.allowFullScreen = true; f.title = el.dataset.title || "Video";
    el.replaceChildren(f);
  }, { once: true }));

  /* ---------- neural network background ---------- */
  const pointer = { x: -1e4, y: -1e4, active: false };
  const cv = $("#neural"), ctx = cv.getContext("2d");
  let W, H, DPR, nodes = [], pulses = [];
  function resize() {
    DPR = Math.min(devicePixelRatio || 1, 2);
    W = cv.width = innerWidth * DPR; H = cv.height = innerHeight * DPR;
    lastW = innerWidth;
    // 24.11.2026: mobilde daha az düğüm (O(n²) çizgi döngüsü, INP/pil)
    const n = Math.round(Math.min(innerWidth < 760 ? 36 : 90, (innerWidth * innerHeight) / 14000));
    nodes = Array.from({ length: n }, () => ({
      x: Math.random() * W, y: Math.random() * H,
      vx: (Math.random() - 0.5) * 0.25 * DPR, vy: (Math.random() - 0.5) * 0.25 * DPR,
      r: (Math.random() * 1.6 + 0.8) * DPR, hue: Math.random() < 0.18 ? 265 : 205 + Math.random() * 25,
    }));
  }
  let lastW = 0;
  resize();
  // mobilde adres çubuğu açılıp kapanınca yükseklik değişir: yalnızca genişlik değişince yeniden kur
  addEventListener("resize", () => { if (innerWidth !== lastW) resize(); else { H = cv.height = innerHeight * DPR; } });
  const LINK = 140;
  function tick() {
    ctx.clearRect(0, 0, W, H);
    const link = LINK * DPR, px = pointer.x * DPR, py = pointer.y * DPR;
    for (const p of nodes) {
      if (!reduce) { p.x += p.vx; p.y += p.vy; }
      if (p.x < 0 || p.x > W) p.vx *= -1;
      if (p.y < 0 || p.y > H) p.vy *= -1;
      if (pointer.active) {
        const dx = px - p.x, dy = py - p.y, d = Math.hypot(dx, dy);
        if (d < 180 * DPR) { p.x += dx * 0.004; p.y += dy * 0.004; }
      }
    }
    for (let i = 0; i < nodes.length; i++) {
      const a = nodes[i];
      for (let j = i + 1; j < nodes.length; j++) {
        const b = nodes[j], d = Math.hypot(a.x - b.x, a.y - b.y);
        if (d < link) {
          ctx.strokeStyle = `hsla(${a.hue},90%,65%,${(1 - d / link) * 0.28})`;
          ctx.lineWidth = DPR * 0.8;
          ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
          if (!reduce && Math.random() < 0.0006 && pulses.length < 24) pulses.push({ a, b, t: 0 });
        }
      }
      if (pointer.active) {
        const d = Math.hypot(a.x - px, a.y - py);
        if (d < 200 * DPR) {
          ctx.strokeStyle = `rgba(56,214,255,${(1 - d / (200 * DPR)) * 0.5})`;
          ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(px, py); ctx.stroke();
        }
      }
    }
    for (const p of nodes) {
      ctx.fillStyle = `hsla(${p.hue},95%,72%,.9)`;
      ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, 7); ctx.fill();
    }
    pulses = pulses.filter((s) => {
      s.t += 0.02;
      const x = s.a.x + (s.b.x - s.a.x) * s.t, y = s.a.y + (s.b.y - s.a.y) * s.t;
      const g = ctx.createRadialGradient(x, y, 0, x, y, 7 * DPR);
      g.addColorStop(0, "rgba(160,235,255,.95)"); g.addColorStop(1, "rgba(56,214,255,0)");
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y, 7 * DPR, 0, 7); ctx.fill();
      return s.t < 1;
    });
    if (!document.hidden) requestAnimationFrame(tick); else paused = true;
  }
  let paused = false;
  document.addEventListener("visibilitychange", () => { if (!document.hidden && paused) { paused = false; requestAnimationFrame(tick); } });
  requestAnimationFrame(tick);

  /* ---------- hero phone: real gameplay clips (29.12.2026) ----------
     img/hero/<key>-<lang>.mp4 + .webp poster. Only the clip on screen and the next one are ever downloaded.
     CookTour is played in landscape, so the phone turns sideways for it (.land). */
  const screen = $(".phone .screen");
  if (!screen) return;
  const LANG = document.body.dataset.lang || "tr", LI = { tr: 0, en: 1, es: 2 }[LANG] ?? 1;
  const phone = $(".phone"), card = $(".now"), icon = $(".now-ic", card), segBox = $(".now-seg", card);
  const scenes = $$(".scene", screen);
  const imgBase = icon.getAttribute("src").replace(/[^/]*$/, "");
  const saver = !!(navigator.connection && navigator.connection.saveData);
  const still = reduce || saver; // posters only
  const STILL = 7000;
  const clip = (el) => `${imgBase}hero/${el.dataset.k}-${(el.dataset.langs || "tr en es").split(" ").includes(LANG) ? LANG : "en"}`;
  const vids = scenes.map((el) => $("video", el));
  const segs = scenes.map((_, i) => {
    const s = document.createElement("i");
    s.addEventListener("click", (e) => { e.preventDefault(); e.stopPropagation(); go(i); });
    segBox.appendChild(s);
    return s;
  });
  let cur = 0, prev = -1, st = 0, last = performance.now(), visible = false, leave = 0;
  function load(i, full) {
    const v = vids[i];
    if (!v.poster) v.poster = clip(scenes[i]) + ".webp";
    if (full && !still && !v.getAttribute("src")) { v.preload = "auto"; v.src = clip(scenes[i]) + ".mp4"; }
  }
  function play() {
    if (still || !visible || document.hidden) return;
    load(cur, true);
    const p = vids[cur].play();
    if (p) p.catch(() => {}); // autoplay refused (e.g. low power mode): the poster stays and the timer moves on
  }
  function setCard() {
    const d = scenes[cur].dataset;
    icon.src = imgBase + d.icon + ".png";
    card.href = d.href;
    $(".now-name", card).textContent = d.name;
    $(".now-genre", card).textContent = d.genre.split("|")[LI];
    card.classList.remove("flip"); void card.offsetWidth; card.classList.add("flip");
    segs.forEach((s, i) => { s.classList.toggle("done", i < cur); s.style.removeProperty("--p"); });
  }
  function go(i) {
    i = (i + scenes.length) % scenes.length;
    if (i === cur) return;
    clearTimeout(leave);
    if (prev >= 0) scenes[prev].classList.remove("leave");
    prev = cur; scenes[prev].classList.remove("on"); scenes[prev].classList.add("leave");
    cur = i; st = 0;
    load(cur, visible);
    try { vids[cur].currentTime = 0; } catch (e) {}
    scenes[cur].classList.add("on");
    screen.classList.remove("swap"); void screen.offsetWidth; screen.classList.add("swap");
    phone.classList.toggle("land", scenes[cur].hasAttribute("data-land"));
    const old = prev;
    leave = setTimeout(() => { scenes[old].classList.remove("leave"); vids[old].pause(); prev = -1; }, 950);
    setCard(); play();
  }
  phone.addEventListener("click", () => go(cur + 1));
  vids.forEach((v, i) => v.addEventListener("ended", () => { if (i === cur) go(cur + 1); }));
  const sync = () => { if (visible && !document.hidden) play(); else vids[cur].pause(); };
  new IntersectionObserver((es) => { visible = es[es.length - 1].isIntersecting; sync(); }).observe($(".stage"));
  document.addEventListener("visibilitychange", sync);
  setCard();
  function frame(now) {
    const dt = Math.min(100, now - last); last = now;
    if (visible && !document.hidden) {
      const v = vids[cur], live = !still && !v.paused && v.duration > 0;
      let p;
      if (live) {
        p = v.currentTime / v.duration; st = 0;
        if (p > 0.35) { const n = (cur + 1) % scenes.length; load(n, true); }
      } else { st += dt; p = st / STILL; if (p >= 1) { go(cur + 1); p = 0; } }
      segs[cur].style.setProperty("--p", Math.min(1, p).toFixed(3));
    }
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
})();

/* 20.11.2026: Android ziyaretçiye oyun sayfasında "Google Play'de aç" alt bandı (oturum başına kapatılabilir) */
(function () {
  var bar = document.getElementById('getbar');
  if (!bar || !/Android/i.test(navigator.userAgent || '')) return;
  try { if (sessionStorage.getItem('getbar-closed') === '1') return; } catch (e) {}
  bar.hidden = false;
  document.body.classList.add('has-getbar');
  var x = bar.querySelector('.getbar-x');
  if (x) x.addEventListener('click', function () {
    bar.hidden = true;
    document.body.classList.remove('has-getbar');
    try { sessionStorage.setItem('getbar-closed', '1'); } catch (e) {}
  });
})();
