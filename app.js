(() => {
  const DATA_URL = "https://raw.githubusercontent.com/NEX-ORA01/khobor-setu/data/data.json";
  const FALLBACK_URL = "sample-data.json";
  const TYPES = { paper: "দৈনিক পত্রিকা", portal: "অনলাইন পোর্টাল", tv: "টিভি চ্যানেল" };
  const bn = n => Number(n).toLocaleString("bn-BD");
  const safe = u => (/^https?:\/\//i.test(u) ? u : "#");
  const $ = s => document.querySelector(s);
  let data = null, q = "";

  function h(tag, props = {}, ...kids) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(props)) k === "class" ? (el.className = v) : el.setAttribute(k, v);
    for (const kid of kids.flat()) if (kid != null) el.append(kid);
    return el;
  }
  const ext = (href, text, title) =>
    h("a", { href: safe(href), target: "_blank", rel: "noopener noreferrer", ...(title && { title }) }, text);
  const commas = list => list.flatMap((el, i) => [i ? ", " : null, el]);
  const hit = s => !q || (s || "").toLowerCase().includes(q);
  const empty = msg => h("p", { class: "empty" }, msg);

  function ago(iso) {
    if (!iso) return "";
    const m = Math.max(0, Math.round((Date.now() - new Date(iso)) / 60000));
    if (m < 1) return "এইমাত্র";
    if (m < 60) return bn(m) + " মিনিট আগে";
    const hr = Math.floor(m / 60);
    return hr < 24 ? bn(hr) + " ঘণ্টা আগে" : bn(Math.floor(hr / 24)) + " দিন আগে";
  }

  function strip(t) {
    const on = new Set(t.sources.map(s => s.name));
    return h("div", { class: "strip", role: "img", "aria-label": bn(t.count) + "টি সংবাদমাধ্যমে" },
      data.sites.map(s => h("i", { class: on.has(s.name) ? "on" : "", title: s.name })));
  }

  function renderTrending() {
    const list = data.trending.filter(t => hit(t.title) || t.sources.some(s => hit(s.title)));
    if (!list.length) return $("#trend").replaceChildren(empty(q ? "এই শব্দে কোনো আলোচিত বিষয় পাওয়া যায়নি।" : "এখনো কোনো বিষয় একাধিক সাইটে আসেনি। কিছুক্ষণ পর আবার দেখুন।"));
    $("#trend").replaceChildren(...list.map((t, i) =>
      h("article", { class: i === 0 && !q ? "topic lead" : "topic" },
        h("h3", {}, t.title),
        h("div", { class: "cover" }, strip(t), h("span", {}, h("b", {}, bn(t.count)), "টি সংবাদমাধ্যমে"), h("span", {}, ago(t.time))),
        h("p", { class: "from" }, commas(t.sources.map(s => ext(s.url, s.name, s.title)))))));
  }

  function renderLatest() {
    const list = data.latest.filter(i => hit(i.title) || hit(i.source)).slice(0, 30);
    $("#latest").replaceChildren(...(list.length ? list.map(i =>
      h("li", {}, ext(i.url, i.title), h("small", {}, h("span", {}, i.source), h("span", {}, ago(i.time))))) : [h("li", {}, empty("কিছু পাওয়া যায়নি।"))]));
  }

  function renderSites() {
    const box = [];
    for (const [type, label] of Object.entries(TYPES)) {
      const list = data.sites.filter(s => s.type === type && hit(s.name));
      if (list.length) box.push(h("p", {}, h("b", {}, label), list.map(s => ext(s.url, s.name))));
    }
    $("#sites").replaceChildren(...box);
  }

  function render() {
    if (!data) return;
    renderTrending(); renderLatest(); renderSites();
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

  $("#q").addEventListener("input", e => { q = e.target.value.trim().toLowerCase(); render(); });
  load();
  setInterval(load, 5 * 60 * 1000);
})();
