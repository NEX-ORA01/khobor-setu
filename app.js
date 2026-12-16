(() => {
  const DATA_URL = "https://raw.githubusercontent.com/NEX-ORA01/khobor-setu/data/data.json";
  const FALLBACK_URL = "sample-data.json";
  const TYPES = { paper: "দৈনিক পত্রিকা", portal: "অনলাইন পোর্টাল", tv: "টিভি চ্যানেল", intl: "বিদেশি বাংলা সেবা" };
  const CATS = ["রাজনীতি", "অর্থনীতি", "খেলা", "বিনোদন", "আন্তর্জাতিক", "প্রযুক্তি", "অপরাধ ও দুর্ঘটনা"];
  const bn = n => Number(n).toLocaleString("bn-BD");
  const safe = u => (/^https?:\/\//i.test(u) ? u : "#");
  const $ = s => document.querySelector(s);

  const store = {
    get(k, d) { try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : d; } catch { return d; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* ঠিক আছে */ } },
  };
  const read = new Set(store.get("ks_read", []));
  const prevVisit = store.get("ks_last", 0);
  let data = null, q = "", cat = "", cur = 0, hold = false;
  const LIM0 = { trend: 6, news: 30 }, lim = { ...LIM0 };

  function h(tag, props = {}, ...kids) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(props)) k === "class" ? (el.className = v) : el.setAttribute(k, v);
    for (const kid of kids.flat()) if (kid != null) el.append(kid);
    return el;
  }
  const ext = (href, text, title) =>
    h("a", { href: safe(href), "data-u": href, target: "_blank", rel: "noopener noreferrer",
             class: read.has(href) ? "seen" : "", ...(title && { title }) }, text);
  const commas = list => list.flatMap((el, i) => [i ? ", " : null, el]);
  const hit = s => !q || (s || "").toLowerCase().includes(q);
  const empty = msg => h("p", { class: "empty" }, msg);
  const isNew = iso => prevVisit && iso && new Date(iso).getTime() > prevVisit;

  function ago(iso) {
    if (!iso) return "";
    const m = Math.max(0, Math.round((Date.now() - new Date(iso)) / 60000));
    if (m < 1) return "এইমাত্র";
    if (m < 60) return bn(m) + " মিনিট আগে";
    const hr = Math.floor(m / 60);
    return hr < 24 ? bn(hr) + " ঘণ্টা আগে" : bn(Math.floor(hr / 24)) + " দিন আগে";
  }

  const strip = t => {
    const on = new Set(t.sources.map(s => s.name));
    return h("div", { class: "strip", role: "img", "aria-label": bn(t.count) + "টি সংবাদমাধ্যমে" },
      data.sites.map(s => h("i", { class: on.has(s.name) ? "on" : "", title: s.name })));
  };
  const cover = t => h("div", { class: "cover" }, strip(t),
    h("span", {}, h("b", {}, bn(t.count)), "টি মাধ্যমে"), h("span", {}, ago(t.time)));
  const sources = (t, max = 99) => {
    const shown = t.sources.slice(0, max).map(s => ext(s.url, s.name, s.title));
    const more = t.sources.length - shown.length;
    return h("p", { class: "from" }, commas(shown), more > 0 ? ` এবং আরও ${bn(more)}টি` : null);
  };

  const TILE = { "রাজনীতি": "#5B3E96", "অর্থনীতি": "#1F6F8B", "খেলা": "#1F7A4D", "বিনোদন": "#A23B72",
                 "আন্তর্জাতিক": "#2D5DA8", "প্রযুক্তি": "#3C6E71", "অপরাধ ও দুর্ঘটনা": "#9A3B3B" };

  // ডান পাশের ছবি: আসল ছবি থাকলে সেটা (সূত্রের নামসহ, ক্লিক করলে আসল খবরে), না থাকলে বিষয়ের রঙিন কার্ড
  function pic(t) {
    const tile = () => h("div", { class: "pic ph", style: "background:" + (TILE[t.cat] || "#4A5B70"), "aria-hidden": "true" },
      h("span", {}, t.cat && t.cat !== "সাধারণ" ? t.cat : "খবর"));
    if (!t.img || !/^https:\/\//.test(t.img.url)) return tile();
    const img = h("img", { src: t.img.url, alt: "", loading: "lazy", referrerpolicy: "no-referrer" });
    const box = h("a", { class: "pic", href: safe(t.img.link), "data-u": t.img.link, target: "_blank", rel: "noopener noreferrer",
      title: t.img.name + "-এ পড়ুন" }, img, h("small", {}, "ছবি: " + t.img.name));
    img.addEventListener("error", () => box.replaceWith(tile()));
    return box;
  }

  function go(i) {
    const slides = [...$("#brief").children], n = slides.length;
    if (!n) return;
    cur = (i + n) % n;
    $("#brief").style.transform = `translateX(-${cur * 100}%)`;
    slides.forEach((el, k) => { el.inert = k !== cur; });
    [...$("#dots").children].forEach((d, k) => d.setAttribute("aria-current", String(k === cur)));
  }

  function renderBrief() {
    const top = data.trending.slice(0, 5);
    if (top.length) document.getElementById("snap")?.remove();
    $("#brief").replaceChildren(...top.map((t, i) =>
      h("article", { class: "slide", "aria-label": bn(i + 1) + " / " + bn(top.length) },
        pic(t),
        h("div", { class: "cap" },
          h("div", { class: "kick" }, h("span", { class: "num", "aria-hidden": "true" }, bn(i + 1)),
            t.cat && t.cat !== "সাধারণ" ? h("span", { class: "k" }, t.cat) : null),
          h("h3", {}, t.title), cover(t), sources(t, 4)))));
    $("#dots").replaceChildren(...top.map((_, i) =>
      h("button", { type: "button", "data-i": i, "aria-label": "খবর " + bn(i + 1) }, bn(i + 1))));
    $("#cov").hidden = !top.length;
    go(Math.min(cur, top.length - 1));
    const n = data.trending.filter(t => isNew(t.time)).length;
    $("#fresh").textContent = prevVisit && n ? `শেষবার আসার পর নতুন ${bn(n)}টি বিষয়` : "";
  }

  function renderCats() {
    const list = [["", "সব"], ...CATS.map(c => [c, c])];
    $("#cats").replaceChildren(...list.map(([v, label]) =>
      h("button", { type: "button", "data-c": v, "aria-pressed": String(cat === v) }, label)));
  }

  function renderTrending() {
    const filtering = q || cat;
    let list = data.trending.filter(t => (!cat || t.cat === cat) && (hit(t.title) || t.sources.some(s => hit(s.title))));
    if (!filtering) list = list.slice(5);
    $("#more-trend").hidden = list.length <= lim.trend;
    list = list.slice(0, lim.trend);
    $("#h-trend").textContent = filtering ? "আলোচিত" : "আরও আলোচিত";
    $("#trend").replaceChildren(...(list.length ? list.map(t =>
      h("article", { class: "topic" },
        h("h3", {}, isNew(t.time) ? h("span", { class: "tag" }, "নতুন") : null, t.title),
        cover(t), sources(t))) : [empty(filtering ? "এই শর্তে কোনো আলোচিত বিষয় পাওয়া যায়নি।" : "আর কোনো আলোচিত বিষয় নেই।")]));
  }

  const okImg = i => i.img && /^https:\/\//.test(i.img);
  const meta = i => h("small", {}, h("span", {}, i.source), h("span", {}, ago(i.time)));
  const kind = i => i.cat && i.cat !== "সাধারণ" ? h("span", { class: "k", style: "--c:" + (TILE[i.cat] || "#4A5B70") }, i.cat) : null;

  function card(i) {
    const img = h("img", { src: i.img, alt: "", loading: "lazy", referrerpolicy: "no-referrer" });
    const thumb = h("a", { class: "th", href: safe(i.url), "data-u": i.url, target: "_blank", rel: "noopener noreferrer", tabindex: "-1", "aria-hidden": "true" }, img);
    const box = h("article", { class: "nc" }, thumb,
      h("div", { class: "nb" }, kind(i),
        h("h3", {}, isNew(i.time) ? h("span", { class: "tag" }, "নতুন") : null, ext(i.url, i.title)), meta(i)));
    img.addEventListener("error", () => thumb.remove());
    return box;
  }
  // ছবি ছাড়া খবর: ২-৩টা শিরোনাম এক কার্ডে
  const group = items => h("article", { class: "nc nl" }, items.map(i =>
    h("div", { class: "nr" }, kind(i), h("h3", {}, isNew(i.time) ? h("span", { class: "tag" }, "নতুন") : null, ext(i.url, i.title)), meta(i))));

  function renderLatest() {
    const list = data.latest.filter(i => (!cat || i.cat === cat) && (hit(i.title) || hit(i.source)));
    $("#h-news").textContent = cat || "সর্বশেষ খবর";
    const shown = list.slice(0, lim.news), out = [];
    let buf = [];
    for (const i of shown) {
      if (okImg(i)) { out.push(card(i)); continue; }
      buf.push(i);
      if (buf.length === 3) { out.push(group(buf)); buf = []; }
    }
    if (buf.length) out.push(group(buf));
    $("#news").replaceChildren(...(out.length ? out : [empty("কিছু পাওয়া যায়নি।")]));
    $("#more-news").hidden = list.length <= lim.news;
  }

  function chip(s) {
    const host = new URL(s.url).hostname;
    const a = h("a", { class: "chip", href: safe(s.url), target: "_blank", rel: "noopener noreferrer" });
    const img = h("img", { src: "https://www.google.com/s2/favicons?sz=64&domain=" + host, alt: "", width: "30", height: "30", loading: "lazy" });
    const fallback = () => img.replaceWith(h("i", {}, [...s.name][0]));
    img.addEventListener("error", fallback);
    img.addEventListener("load", () => { if (img.naturalWidth < 32) fallback(); });
    a.append(img, h("span", {}, s.name));
    return a;
  }

  function renderSites() {
    const rows = Object.entries(TYPES).flatMap(([type, label]) => {
      const list = data.sites.filter(s => s.type === type && hit(s.name));
      return list.length ? [h("p", { class: "grp" }, label), h("div", { class: "chips" }, list.map(chip))] : [];
    });
    $("#sites").replaceChildren(...rows);
  }

  function render() {
    if (!data) return;
    renderBrief(); renderCats(); renderTrending(); renderLatest(); renderSites();
    const st = data.stats;
    $("#stamp").textContent = "হালনাগাদ " + ago(data.updated) + (st ? ", " + bn(st.ok) + "/" + bn(st.total) + "টি সাইট" : "");
  }

  async function load() {
    for (const url of [DATA_URL, FALLBACK_URL]) {
      try {
        const r = await fetch(url, { cache: "no-cache" });
        if (!r.ok) throw new Error(r.status);
        data = await r.json();
        return render();
      } catch (e) { /* পরেরটা চেষ্টা */ }
    }
    $("#stamp").textContent = "ডেটা লোড হয়নি";
  }

  const markRead = e => {
    const a = e.target.closest("a[data-u]");
    if (!a) return;
    read.add(a.dataset.u);
    store.set("ks_read", [...read].slice(-500));
    a.classList.add("seen");
  };
  document.addEventListener("click", markRead);
  document.addEventListener("auxclick", markRead);
  $("#cats").addEventListener("click", e => {
    const b = e.target.closest("button[data-c]");
    if (b) {
      cat = b.dataset.c; Object.assign(lim, LIM0); render();
      // ক্যাটাগরি বাছলে সরাসরি খবরের তালিকায় নিয়ে যাওয়া (পাতার নিচে থাকলেও)
      const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
      $("#h-news").scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
    }
  });
  $("#more-news").addEventListener("click", () => { lim.news += 30; renderLatest(); });
  $("#more-trend").addEventListener("click", () => { lim.trend += 10; renderTrending(); });
  $("#prev").addEventListener("click", () => go(cur - 1));
  $("#next").addEventListener("click", () => go(cur + 1));
  $("#dots").addEventListener("click", e => { const b = e.target.closest("button[data-i]"); if (b) go(+b.dataset.i); });
  const cov = $("#cov");
  ["mouseenter", "focusin"].forEach(ev => cov.addEventListener(ev, () => { hold = true; }));
  ["mouseleave", "focusout"].forEach(ev => cov.addEventListener(ev, () => { hold = false; }));
  let tx = 0;
  cov.addEventListener("touchstart", e => { tx = e.touches[0].clientX; }, { passive: true });
  cov.addEventListener("touchend", e => { const d = e.changedTouches[0].clientX - tx; if (Math.abs(d) > 45) go(cur + (d < 0 ? 1 : -1)); });
  if (!matchMedia("(prefers-reduced-motion: reduce)").matches)
    setInterval(() => { if (!hold && !document.hidden) go(cur + 1); }, 7000);
  $("#q").addEventListener("input", e => { q = e.target.value.trim().toLowerCase(); Object.assign(lim, LIM0); render(); });
  const saveVisit = () => store.set("ks_last", Date.now());
  addEventListener("pagehide", saveVisit);
  document.addEventListener("visibilitychange", () => { if (document.hidden) saveVisit(); });
  load();
  setInterval(load, 5 * 60 * 1000);
})();
