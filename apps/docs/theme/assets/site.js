/* ResearchVC docs: search dialog, code panels, copy, scroll-spy, drawer, command filter, diagrams. */
(() => {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const base = (document.body.dataset.base || ".").replace(/\/$/, "");
  const isMac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);
  if (!isMac) $$("[data-kbd]").forEach((k) => (k.textContent = "Ctrl K"));

  /* ---------------- copy */
  async function copyText(text, btn) {
    try {
      await navigator.clipboard.writeText(text);
      btn.textContent = "copied";
      btn.classList.add("done");
      setTimeout(() => { btn.textContent = "copy"; btn.classList.remove("done"); }, 1400);
    } catch {
      btn.textContent = "select + copy";
    }
  }
  $$("[data-copy]").forEach((b) => b.addEventListener("click", () => copyText(b.dataset.copy, b)));

  /* ---------------- code panels: header bar with language + copy */
  $$(".prose div.highlight").forEach((hl) => {
    if (hl.closest(".code-panel")) return;
    const lang = (hl.className.match(/language-(\w+)/) || [])[1] || "";
    const label = { console: "shell", bash: "bash", sh: "bash", python: "python", toml: "toml", json: "json",
      yaml: "yaml", text: "text", sql: "sql", http: "http" }[lang] || lang || "code";
    const panel = document.createElement("div");
    panel.className = "code-panel";
    const head = document.createElement("div");
    head.className = "code-head";
    const span = document.createElement("span");
    span.textContent = label;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "copy-btn";
    btn.textContent = "copy";
    btn.setAttribute("aria-label", "Copy code");
    btn.addEventListener("click", () => {
      const code = hl.querySelector("code");
      let text = code ? code.innerText : hl.innerText;
      if (lang === "console") text = text.split("\n").filter((l) => l.startsWith("$ ")).map((l) => l.slice(2)).join("\n");
      copyText(text.replace(/\n$/, ""), btn);
    });
    head.append(span, btn);
    hl.parentNode.insertBefore(panel, hl);
    panel.append(head, hl);
  });

  /* ---------------- scroll-spy for "on this page" */
  const tocLinks = $$("[data-toc]");
  const heads = Array.from(new Set(tocLinks.map((a) => a.dataset.toc))).map((id) => document.getElementById(id)).filter(Boolean);
  const mobileT = $("[data-mtoc-t]");
  function spy() {
    let current = heads[0];
    for (const h of heads) if (h.getBoundingClientRect().top < 120) current = h;
    if (!current) return;
    tocLinks.forEach((a) => a.classList.toggle("active", a.dataset.toc === current.id));
    if (mobileT) {
      const a = tocLinks.find((x) => x.dataset.toc === current.id);
      mobileT.textContent = a ? a.textContent.replace(/^\s*(\d+|·)\s*/, (m) => m.trim() + "  ") : "";
    }
  }
  if (heads.length) { spy(); addEventListener("scroll", spy, { passive: true }); }
  $$(".mobile-toc a").forEach((a) => a.addEventListener("click", () => a.closest("details").removeAttribute("open")));

  /* ---------------- drawer */
  const drawer = $("#drawer");
  function setDrawer(open) {
    if (!drawer) return;
    drawer.classList.toggle("open", open);
    drawer.setAttribute("aria-hidden", String(!open));
    document.body.style.overflow = open ? "hidden" : "";
    if (open) $(".close", drawer).focus();
  }
  $$("[data-open-drawer]").forEach((b) => b.addEventListener("click", () => setDrawer(true)));
  $$("[data-close-drawer]").forEach((b) => b.addEventListener("click", () => setDrawer(false)));

  /* ---------------- command filter (CLI reference) */
  const filter = $("#cmdfilter");
  if (filter) {
    filter.addEventListener("input", () => {
      const q = filter.value.trim().toLowerCase();
      $$(".cmd-list a[data-cmd]").forEach((a) => { a.hidden = !!q && !a.dataset.cmd.includes(q); });
    });
    const cur = $(".cmd-list a[aria-current]");
    const side = filter.closest(".sidenav");
    if (cur && side) side.scrollTop = Math.max(0, cur.offsetTop - side.clientHeight / 2);  // only the sidebar scrolls
  }

  /* ---------------- diagrams (loaded only when a page has one) */
  if ($(".mermaid")) {
    import("https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs").then(({ default: mermaid }) => {
      mermaid.initialize({
        startOnLoad: false, theme: "base", securityLevel: "strict",
        themeVariables: { background: "#0C0E11", primaryColor: "#0F120A", primaryBorderColor: "#C6F432",
          primaryTextColor: "#ECEDEE", lineColor: "#8A9099", secondaryColor: "#16191E", tertiaryColor: "#0C0E11",
          fontFamily: "Inter, system-ui, sans-serif", fontSize: "14px", edgeLabelBackground: "#0C0E11",
          clusterBkg: "#0C0E11", clusterBorder: "#2A2E35", nodeTextColor: "#ECEDEE" },
      });
      mermaid.run({ querySelector: ".mermaid" });
    }).catch(() => {});
  }

  /* ---------------- search */
  const dlg = $("#search");
  const input = $("#search-q");
  const results = $("#search-results");
  let index = null, loading = null, cat = "all", sel = 0, flat = [], lastFocus = null;

  function category(loc) {
    if (loc.startsWith("reference/cli/")) return "cli";
    if (loc.startsWith("api/")) return "api";
    if (/^(protocol|architecture|adr)\//.test(loc) || /^(security|ai-privacy|performance)\//.test(loc)) return "specs";
    return "guides";
  }
  const KIND = { cli: "CMD", api: "API", specs: "SPEC", guides: "GUIDE" };
  const GROUP = { guides: "GUIDES · CONCEPTS", cli: "CLI", api: "REST API", specs: "SPECS · ARCHITECTURE" };

  function load() {
    if (index) return Promise.resolve(index);
    if (!loading) {
      loading = fetch(base + "/search/search_index.json").then((r) => r.json()).then((d) => {
        const pages = {};
        index = d.docs.filter((x) => x.location !== "404.html").map((x) => {
          const page = x.location.split("#")[0];
          if (!x.location.includes("#")) pages[page] = x.title;
          return { ...x, page, cat: category(x.location), tl: x.title.toLowerCase(),
            xl: (x.text || "").replace(/<[^>]+>/g, " ").replace(/(^|\s)[#¶](?=\s|$)/g, " ").replace(/\s+/g, " ").trim() };
        });
        index.forEach((x) => (x.pageTitle = pages[x.page] || ""));
        return index;
      });
    }
    return loading;
  }
  const escapeHtml = (s) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  function mark(text, terms) {
    let h = escapeHtml(text);
    for (const t of terms) {
      if (t.length < 2) continue;
      h = h.replace(new RegExp("(" + t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + ")", "ig"), "<mark>$1</mark>");
    }
    return h;
  }
  function snippet(text, terms) {
    const low = text.toLowerCase();
    let at = -1;
    for (const t of terms) { const i = low.indexOf(t); if (i >= 0 && (at < 0 || i < at)) at = i; }
    if (at < 0) return text.slice(0, 160);
    let start = Math.max(0, at - 60);
    if (start) { const sp = text.indexOf(" ", start); if (sp > 0 && sp < at) start = sp + 1; }  // start on a word
    return (start ? "…" : "") + text.slice(start, start + 170) + (text.length > start + 170 ? "…" : "");
  }
  function search(q) {
    const terms = q.toLowerCase().split(/\s+/).filter(Boolean);
    if (!terms.length) return [];
    const out = [];
    for (const d of index) {
      if (cat !== "all" && d.cat !== cat) continue;
      let score = 0, all = true;
      const tl = d.tl, xl = d.xl.toLowerCase();
      for (const t of terms) {
        const inT = tl.includes(t), inX = xl.includes(t);
        if (!inT && !inX) { all = false; break; }
        score += (inT ? 12 : 0) + (tl.startsWith(t) ? 6 : 0) + (inX ? 2 + Math.min(xl.split(t).length - 1, 6) : 0);
      }
      if (!all) continue;
      if (tl === q.toLowerCase() || tl === "rvc " + q.toLowerCase()) score += 40;
      if (!d.location.includes("#")) score += 3;
      out.push({ d, score });
    }
    out.sort((a, b) => b.score - a.score);
    const seen = new Set();  // one hit per (page, title): the page itself and its h1 anchor are the same thing
    return out.filter(({ d }) => { const k = d.page + "|" + d.title; return !seen.has(k) && seen.add(k); })
      .slice(0, 24).map((x) => { x.d.score = x.score; return x.d; });
  }
  function render() {
    const q = input.value.trim();
    if (!index) { results.innerHTML = '<div class="sr-empty">Loading the index…</div>'; return; }  // load() re-renders
    if (!q) {
      results.innerHTML = '<div class="sr-empty">Type to search guides, commands, API endpoints and specs.</div>';
      flat = [];
      return;
    }
    const terms = q.toLowerCase().split(/\s+/).filter(Boolean);
    const hits = search(q);
    flat = [];
    if (!hits.length) {
      results.innerHTML = '<div class="sr-empty">No results for “' + escapeHtml(q) + '”.</div>';
      return;
    }
    // groups ordered by their best hit, so an exact command match outranks a guide that mentions it
    const best = (c) => Math.max(0, ...hits.filter((h) => h.cat === c).map((h) => h.score));
    const order = ["guides", "cli", "api", "specs"].sort((a, b) => best(b) - best(a));
    let html = "";
    for (const c of order) {
      const group = hits.filter((h) => h.cat === c);
      if (!group.length) continue;
      html += '<p class="grp">' + GROUP[c] + "</p>";
      for (const h of group) {
        const i = flat.length;
        flat.push(h);
        const sub = h.location.includes("#") && h.pageTitle && h.pageTitle !== h.title ? h.pageTitle + " › " : "";
        html += '<a class="sr-item" role="option" id="sr-' + i + '" data-i="' + i + '" href="' + base + "/" + h.location + '">' +
          '<span class="sr-kind">' + KIND[c] + '</span><span class="sr-body"><span class="sr-title' + (c === "cli" ? " mono" : "") + '">' +
          mark(h.title, terms) + '</span><span class="sr-text">' + escapeHtml(sub) + mark(snippet(h.xl, terms), terms) +
          '</span></span><span class="sr-enter" aria-hidden="true">↵</span></a>';
      }
    }
    results.innerHTML = html;
    select(0);
  }
  function select(i) {
    if (!flat.length) return;
    sel = (i + flat.length) % flat.length;
    $$(".sr-item", results).forEach((el) => el.classList.toggle("sel", Number(el.dataset.i) === sel));
    const el = $("#sr-" + sel);
    if (el) { el.scrollIntoView({ block: "nearest" }); input.setAttribute("aria-activedescendant", el.id); }
  }
  function setCat(c) {
    cat = c;
    $$(".search-chips button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.cat === c)));
    render();
  }
  function openSearch() {
    lastFocus = document.activeElement;
    setDrawer(false);
    dlg.classList.add("open");
    dlg.setAttribute("aria-hidden", "false");
    document.body.style.overflow = "hidden";
    input.focus();
    input.select();
    load().then(render).catch(() => { results.innerHTML = '<div class="sr-empty">Search index unavailable.</div>'; });
  }
  function closeSearch() {
    dlg.classList.remove("open");
    dlg.setAttribute("aria-hidden", "true");
    document.body.style.overflow = "";
    if (lastFocus) lastFocus.focus();
  }
  if (dlg) {
    $$("[data-open-search]").forEach((b) => b.addEventListener("click", openSearch));
    $$("[data-close-search]").forEach((b) => b.addEventListener("click", closeSearch));
    $$(".search-chips button").forEach((b) => b.addEventListener("click", () => { setCat(b.dataset.cat); input.focus(); }));
    input.addEventListener("input", () => (index ? render() : load().then(render)));
    dlg.addEventListener("keydown", (e) => {
      if (e.key === "Escape") { e.preventDefault(); closeSearch(); }
      else if (e.key === "ArrowDown") { e.preventDefault(); select(sel + 1); }
      else if (e.key === "ArrowUp") { e.preventDefault(); select(sel - 1); }
      else if (e.key === "Enter" && flat[sel] && document.activeElement === input) { e.preventDefault(); location.href = $("#sr-" + sel).href; }
      else if (e.key === "Tab" && document.activeElement === input && !e.shiftKey) {
        e.preventDefault();
        const cats = ["all", "guides", "cli", "api", "specs"];
        setCat(cats[(cats.indexOf(cat) + 1) % cats.length]);
      }
    });
    document.addEventListener("keydown", (e) => {
      const typing = /^(INPUT|TEXTAREA|SELECT)$/.test((e.target && e.target.tagName) || "") || (e.target && e.target.isContentEditable);
      if ((e.key === "k" || e.key === "K") && (e.metaKey || e.ctrlKey)) { e.preventDefault(); dlg.classList.contains("open") ? closeSearch() : openSearch(); }
      else if (e.key === "/" && !typing && !dlg.classList.contains("open")) { e.preventDefault(); openSearch(); }
      else if (e.key === "Escape" && drawer && drawer.classList.contains("open")) setDrawer(false);
    });
  }
})();
