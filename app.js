(() => {
  // ডেটা আসে GitHub-এর "data" ব্রাঞ্চ থেকে। নিচের দুটি জায়গা নিজের ইউজারনেম/রিপোর নামে বদলান।
  const DATA_URL = "https://raw.githubusercontent.com/YOUR_GITHUB_USER/YOUR_REPO/data/data.json";
  const FALLBACK_URL = "sample-data.json"; // DATA_URL কাজ না করলে ডেমো ডেটা

  const TYPES = { paper: "দৈনিক পত্রিকা", portal: "অনলাইন পোর্টাল", tv: "টিভি চ্যানেল" };
  const bn = n => Number(n).toLocaleString("bn-BD");
  const safe = u => (/^https?:\/\//i.test(u) ? u : "#");
  const $ = s => document.querySelector(s);
  let data = null, tab = "trending", q = "";

  function h(tag, props = {}, ...kids) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(props)) k === "class" ? (el.className = v) : el.setAttribute(k, v);
    for (const kid of kids.flat()) if (kid != null) el.append(kid);
    return el;
  }
  const ext = (href, text, cls = "", title = "") =>
    h("a", { href: safe(href), target: "_blank", rel: "noopener noreferrer", class: cls, ...(title && { title }) }, text);

  function ago(iso) {
    if (!iso) return "";
    const m = Math.max(0, Math.round((Date.now() - new Date(iso)) / 60000));
    if (m < 1) return "এইমাত্র";
    if (m < 60) return bn(m) + " মিনিট আগে";
    const hr = Math.floor(m / 60);
    return hr < 24 ? bn(hr) + " ঘণ্টা আগে" : bn(Math.floor(hr / 24)) + " দিন আগে";
  }
  const hit = s => !q || (s || "").toLowerCase().includes(q);
  const empty = msg => h("p", { class: "empty" }, msg);

  function viewTrending() {
    const list = data.trending.filter(t => hit(t.title) || t.sources.some(s => hit(s.title)));
    if (!list.length) return empty(q ? "এই শব্দে কোনো আলোচিত বিষয় পাওয়া যায়নি।" : "এখনো কোনো বিষয় একাধিক সাইটে আসেনি। কিছুক্ষণ পর আবার দেখুন।");
    return h("ol", { class: "topics" }, list.map(t =>
      h("li", { class: "topic" },
        h("div", { class: "count" }, h("b", {}, bn(t.count)), h("span", {}, "সাইটে")),
        h("div", {},
          h("h2", {}, t.title),
          h("p", { class: "meta" }, ago(t.time)),
          h("ul", { class: "srcs" }, t.sources.map(s => h("li", {}, ext(s.url, s.name, "chip " + s.type, s.title))))))));
  }

  function viewLatest() {
    const list = data.latest.filter(i => hit(i.title) || hit(i.source));
    if (!list.length) return empty("কোনো খবর পাওয়া যায়নি।");
    return h("ul", { class: "news" }, list.map(i =>
      h("li", {}, ext(i.url, i.title), h("small", {}, i.source + (i.time ? " · " + ago(i.time) : "")))));
  }

  function viewSites() {
    const box = h("div", { class: "sites" });
    for (const [type, label] of Object.entries(TYPES)) {
      const list = data.sites.filter(s => s.type === type && (hit(s.name)));
      if (list.length) box.append(h("h2", {}, label), h("ul", {}, list.map(s => h("li", {}, ext(s.url, s.name)))));
    }
    return box.children.length ? box : empty("কিছু পাওয়া যায়নি।");
  }

  function render() {
    if (!data) return;
    $("#view").replaceChildren(({ trending: viewTrending, latest: viewLatest, sites: viewSites })[tab]());
    document.querySelectorAll("[role=tab]").forEach(b => b.setAttribute("aria-selected", b.dataset.tab === tab));
    const st = data.stats;
    $("#status").textContent = "হালনাগাদ: " + ago(data.updated) + (st ? ` · ${bn(st.ok)}/${bn(st.total)}টি সাইট থেকে খবর এসেছে` : "");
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
    $("#status").textContent = "ডেটা লোড করা যায়নি। ইন্টারনেট দেখে পাতাটি আবার খুলুন।";
  }

  document.querySelectorAll("[role=tab]").forEach(b => b.addEventListener("click", () => { tab = b.dataset.tab; render(); }));
  $("#q").addEventListener("input", e => { q = e.target.value.trim().toLowerCase(); render(); });
  load();
  setInterval(load, 5 * 60 * 1000);
})();
