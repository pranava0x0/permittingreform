/* Permitting Reform: views and routing. Data comes from data/core.js (window.PR_DATA)
   and, on demand, data/bill.js (window.PR_BILL). Every data string is set as text, never as HTML. */
(function () {
  "use strict";

  const D = window.PR_DATA;
  const S = window.PRSearch;
  const view = document.getElementById("view");
  if (!D || !S || !view) return;

  const byNum = {};
  D.sections.forEach((s, i) => { byNum[s.n] = s; s.order = i; });

  /* ---------- small helpers ---------- */

  function append(node, child) {
    if (child == null || child === false) return;
    if (Array.isArray(child)) child.forEach((c) => append(node, c));
    else node.appendChild(typeof child === "object" ? child : document.createTextNode(String(child)));
  }

  function el(tag, attrs, ...children) {
    const node = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach((k) => {
        const v = attrs[k];
        if (v == null || v === false) return;
        if (k === "class") node.className = v;
        else if (k.slice(0, 2) === "on") node.addEventListener(k.slice(2), v);
        else node.setAttribute(k, v === true ? "" : v);
      });
    }
    append(node, children);
    return node;
  }

  /* Replace a node's children; unlike replaceChildren, accepts nested arrays. */
  function fill(node, ...children) {
    node.replaceChildren();
    append(node, children);
    return node;
  }

  function safeUrl(u) {
    return /^https?:\/\//i.test(String(u || "")) ? u : null;
  }

  function ext(url, label, cls) {
    const href = safeUrl(url);
    if (!href) return el("span", { class: cls }, label);
    return el("a", { href: href, target: "_blank", rel: "noopener noreferrer", class: cls }, label);
  }

  function pdfHref(page) {
    return D.meta.pdf + "#page=" + page;
  }

  function pdfLink(page, label, cls) {
    return el("a", { href: pdfHref(page), target: "_blank", rel: "noopener", class: cls || "cite" }, label);
  }

  function secHref(n, anchor) {
    return "#/bill/sec/" + n + (anchor ? "/" + anchor : "");
  }

  function secLink(n) {
    const s = byNum[n];
    if (!s) return el("span", null, "Sec. " + n);
    return el("a", { href: secHref(n), class: "sec-link", title: s.h }, "Sec. " + n);
  }

  function secLinks(nums) {
    const out = [];
    nums.forEach((n, i) => { if (i) out.push(", "); out.push(secLink(n)); });
    return out;
  }

  function num(n) {
    return Number(n).toLocaleString("en-US");
  }

  function marked(text, rs) {
    if (!rs || !rs.length) return [text];
    const out = [];
    let at = 0;
    rs.forEach((r) => {
      if (r[0] > at) out.push(text.slice(at, r[0]));
      out.push(el("mark", null, text.slice(r[0], r[1])));
      at = r[1];
    });
    if (at < text.length) out.push(text.slice(at));
    return out;
  }

  function chip(label, pressed, onclick, count) {
    return el("button", { type: "button", class: "chip", "data-chip-label": label, "aria-pressed": pressed ? "true" : "false", onclick: (ev) => {
      const group = ev.currentTarget.closest('[role="group"]');
      const name = group && group.getAttribute("aria-label");
      const comparison = group && group.getAttribute("data-comparison");
      onclick(ev);
      if (!ev.currentTarget.isConnected) {
        const replacement = Array.from(view.querySelectorAll(".chip")).find((b) => {
          const g = b.closest('[role="group"]');
          return b.getAttribute("data-chip-label") === label && g &&
            g.getAttribute("aria-label") === name && g.getAttribute("data-comparison") === comparison;
        });
        if (replacement) replacement.focus({ preventScroll: true });
      }
    } },
      label, count == null ? null : el("span", { class: "chip-count" }, count));
  }

  /* Machine-written text may hold several paragraphs, separated by a blank line. */
  function paras(text, cls) {
    return String(text || "").split(/\n\s*\n/).map((t) => el("p", { class: cls }, t));
  }

  /* A cite for a claim about the bill. It opens the section's text with the
     cited lines marked; the line gutter there links to the PDF page. */
  function claimCite(n, c) {
    const range = c.map((x) => (x == null ? "x" : x)).join("-");
    return el("a", { class: "cite-mark", href: secHref(n, range), title: "Sec. " + n + ", " + S.formatCite(c), "aria-label": "Bill text: Sec. " + n + ", " + S.formatCite(c) }, "p. " + c[0]);
  }

  /* Sentences, each followed by its cite. Row sentences carry their own section (t.n). */
  function citedSentences(items, n) {
    return items.map((t, i) => [i ? " " : null, t.t, t.source_url ? [" ", ext(t.source_url, "Enrolled §" + t.n)] : t.c ? [" ", claimCite(t.n || n, t.c)] : null]);
  }

  function citedText(holder, field) {
    return holder.ts && holder.ts.length ? citedSentences(holder.ts) : holder[field || "text"];
  }

  function firstSentence(text) {
    const m = /^(.*?[.!?])\s/.exec(text + " ");
    return m ? m[1] : text;
  }

  const STANCE = { supports: "Supports", opposes: "Opposes", mixed: "Mixed", neutral: "No position stated", reporting: "Reporting" };
  function stanceTag(stance) {
    if (!STANCE[stance]) return null;
    return el("span", { class: "stance stance-" + stance }, STANCE[stance]);
  }

  function topicTags(topics) {
    const known = (topics || []).filter((t) => D.topics[t]);
    if (!known.length) return null;
    return el("span", { class: "topics" }, known.map((t) => el("span", { class: "topic" }, D.topics[t])));
  }

  const LINK_NOTE = { blocked: "site blocks automated checks", error: "no answer when checked", dead: "dead when checked" };

  function sourceList(sources) {
    const list = (sources || []).filter((s) => safeUrl(s.url));
    if (!list.length) return null;
    const items = [];
    list.forEach((s, i) => {
      if (i) items.push("; ");
      items.push(ext(s.url, s.publisher || s.title || "Source"));
      if (s.lk) items.push(el("span", { class: "unchecked" }, " (" + LINK_NOTE[s.lk] + ")"));
    });
    return el("p", { class: "sources" }, "Source: ", items);
  }

  function searchBox(value) {
    const input = el("input", { type: "search", name: "q", id: "search-input", placeholder: "Search the bill text", enterkeyhint: "search", spellcheck: "false", value: value || "" });
    return el("form", { class: "search", role: "search", autocomplete: "off", onsubmit: (ev) => {
      ev.preventDefault();
      const q = input.value.trim();
      /* An empty box takes the cursor; the same query again returns to the results heading. */
      if (!q) { input.focus(); return; }
      const next = "#/bill/search/" + encodeURIComponent(q);
      if (location.hash === next) {
        const h = view.querySelector("h1");
        if (h) { h.tabIndex = -1; h.scrollIntoView({ block: "start" }); h.focus({ preventScroll: true }); }
        return;
      }
      location.hash = next;
    } },
      el("label", { class: "sr-only", "for": "search-input" }, "Search the bill text"),
      input,
      el("button", { type: "submit" }, "Search"));
  }

  /* ---------- lazy bill text ---------- */

  let billPromise = null;
  function ensureBill() {
    if (window.PR_BILL) return Promise.resolve(window.PR_BILL);
    if (!billPromise) {
      billPromise = new Promise((resolve, reject) => {
        const tag = document.createElement("script");
        tag.src = "data/bill.js?v=" + window.PR_V.bill;
        tag.onload = () => (window.PR_BILL ? resolve(window.PR_BILL) : reject(new Error("bill text did not load")));
        tag.onerror = () => { billPromise = null; reject(new Error("bill text could not be fetched")); };
        document.head.appendChild(tag);
      });
    }
    return billPromise;
  }

  /* Timeline, Positions, the directory and Coverage share the research bundle. */
  const RESEARCH_PAGES = ["timeline", "positions", "votes", "people", "media"];
  let newsPromise = null;
  function ensureNews() {
    if (D.timeline) return Promise.resolve(D);
    if (!newsPromise) {
      newsPromise = new Promise((resolve, reject) => {
        const done = () => { Object.assign(D, window.PR_NEWS); resolve(D); };
        if (window.PR_NEWS) { done(); return; }
        const tag = document.createElement("script");
        tag.src = "data/news.js?v=" + window.PR_V.news;
        tag.onload = () => (window.PR_NEWS ? done() : reject(new Error("news did not load")));
        tag.onerror = () => { newsPromise = null; reject(new Error("news could not be fetched")); };
        document.head.appendChild(tag);
      });
    }
    return newsPromise;
  }

  /* The coverage list is its own bundle: only Coverage and Positions read D.media. */
  const MEDIA_PAGES = ["positions", "media"];
  let mediaPromise = null;
  function ensureMedia() {
    if (D.media) return Promise.resolve(D);
    if (!mediaPromise) {
      mediaPromise = new Promise((resolve, reject) => {
        const tag = document.createElement("script");
        tag.src = "data/media.js?v=" + window.PR_V.media;
        tag.onload = () => (window.PR_MEDIA ? (D.media = window.PR_MEDIA, resolve(D)) : reject(new Error("coverage did not load")));
        tag.onerror = () => { mediaPromise = null; reject(new Error("coverage could not be fetched")); };
        document.head.appendChild(tag);
      });
    }
    return mediaPromise;
  }

  /* Outside readings load with the first section page that needs them. The
     promise is cached so concurrent callers share one fetch. */
  let takesPromise = null;
  function ensureTakes() {
    if (window.PR_TAKES) return Promise.resolve(window.PR_TAKES);
    if (!takesPromise) {
      takesPromise = new Promise((resolve, reject) => {
        const tag = document.createElement("script");
        tag.src = "data/takes.js?v=" + window.PR_V.takes;
        tag.onload = () => (window.PR_TAKES ? resolve(window.PR_TAKES) : reject(new Error("readings did not load")));
        tag.onerror = () => { takesPromise = null; reject(new Error("readings could not be fetched")); };
        document.head.appendChild(tag);
      });
    }
    return takesPromise;
  }

  function loading(text) {
    return el("p", { class: "loading", role: "status" }, text);
  }

  /* Name the resource that failed: the bill text offers the PDF; readings and news offer a reload. */
  function failure(err, what) {
    const bill = !what;
    return el("div", { class: "notice", role: "alert" },
      el("p", null, (what || "The bill text") + " did not load (" + err.message + ")."),
      el("p", null, bill ? el("a", { href: D.meta.pdf }, "Open the PDF")
        : el("button", { type: "button", class: "chip", onclick: () => location.reload() }, "Reload the page")));
  }

  /* The first `n` rows of a long list, then one button for the rest. Focus moves to the first row it adds. */
  function firstRows(list, n, row, attrs, what) {
    const host = el("ul", attrs, list.slice(0, n).map(row));
    if (list.length <= n) return host;
    return [host, el("button", { type: "button", class: "chip show-rest", onclick: (ev) => {
      append(host, list.slice(n).map(row));
      ev.currentTarget.remove();
      const first = host.children[n];
      first.setAttribute("tabindex", "-1");
      first.focus({ preventScroll: true });
    } }, "Show all " + list.length + " " + what)];
  }

  const foldOpen = new Set();
  function foldBlock(block) {
    const heading = block.querySelector("h2");
    heading.remove();
    const key = location.hash.split("/")[1] + ":" + heading.textContent;
    return el("details", { class: "section-fold", "data-fold": key, open: foldOpen.has(key), ontoggle: (ev) => {
      if (ev.currentTarget.open) foldOpen.add(key); else foldOpen.delete(key);
    } }, el("summary", null, heading), block);
  }

  /* A page's secondary filters sit behind one control (DESIGN.md, 2026-10-21). It opens
     on its own while one of them is set, and remembers being opened by hand. */
  function moreFilters(active, rows) {
    const key = "more:" + location.hash.split("/")[1];
    return el("details", { class: "more-filters", open: active > 0 || foldOpen.has(key), ontoggle: (ev) => {
      if (ev.currentTarget.open) foldOpen.add(key); else foldOpen.delete(key);
    } }, el("summary", null, active ? "More filters (" + active + " on)" : "More filters"), rows);
  }

  /* ---------- overview ---------- */

  /* Today in the viewer's time zone as YYYY-MM-DD. toISOString() is UTC, which
     in the Americas turns a still-future date into a past one each evening. */
  function localToday() {
    return new Date().toLocaleDateString("sv"); // Swedish format is YYYY-MM-DD
  }

  /* Where the bill stands, on the Overview and above the roll calls. The latest step is the newest timeline
     milestone, chosen at build time (tools/build.py latest_step), and links to that event and its sources. The
     next vote follows on its own line while its date (or, with no date known, its `until`) is today or later. A
     past "next" is dropped rather than shown as "previously scheduled" with no outcome; the latest step already
     says what happened. Two lines each at 375 px keep four provisions on the first phone screen. */
  function nextStep() {
    const l = D.overview.latest;
    const n = D.overview.next;
    /* A step with no day set (the President's action) stays until a newer milestone retires it in the build. */
    const upcoming = n && (!(n.date || n.until) || (n.date || n.until) >= localToday()) ? n : null;
    if (!l && !upcoming) return null;
    return el("p", { class: "next-step" },
      l ? [el("strong", null, "Latest, " + S.formatDate(l.date).replace(/, \d{4}$/, "") + ": "),
        el("a", { href: "#/timeline/" + monthKey(l) + "/" + l.event }, l.text)] : null,
      l && upcoming ? el("br") : null,
      upcoming ? [el("strong", null, "Next: "), upcoming.text + " ", ext(upcoming.source.url, upcoming.source.label)] : null);
  }

  /* "What others say" links for sections that have outside readings. */
  function readingsLinks(nums) {
    const withTakes = nums.filter((n) => byNum[n] && byNum[n].takes);
    if (!withTakes.length) return null;
    return [" · What others say: ", withTakes.map((n, i) => [i ? ", " : null,
      el("a", { href: secHref(n, "readings") }, "Sec. " + n + " (" + byNum[n].takes + ")")])];
  }

  function renderOverview() {
    const o = D.overview;
    const m = D.meta;
    const pos = D.recent.positions;
    const rv = D.recent.votes || [];
    const rh = D.recent.house;
    const re = D.recent.estimates;
    const ix = D.amend_index;
    // A first-time reader gets the name, what the bill does and the next vote, in that order, before any control.
    const head = el("div", { class: "lede overview-lede" },
      el("h1", null, "BAAJA"),
      el("p", { class: "subtitle" }, m.short_title),
      el("p", { class: "summary" }, o.summary.text),
      o.law ? el("p", { class: "facts" }, o.law.text + " ", ext(o.law.source.url, o.law.source.label)) : null,
      el("p", { class: "facts" }, "Introduced " + S.formatDate(m.released).replace(/, \d{4}$/, "") + " by Sens. " + m.sponsors.map((x) => x.replace(/ \(.*$/, "").split(" ").pop()).join(", ").replace(/, ([^,]*)$/, " and $1") +
        ". ", ext(o.summary.source.url, o.summary.source.label)),

      // A scheduled date in the past says so, rather than reading as upcoming.
      nextStep());
    /* Start here: what agencies must do under the law, one tap each. The debate grid below keeps
       positions on the September bill and reactions to the November substitute apart, never pooled. */
    const card = (href, title, sub) => el("a", { class: "start-card", href: href }, el("span", { class: "start-title" }, title), el("span", { class: "start-sub" }, sub));
    const dated = D.coming_due || [];
    const start = el("nav", { class: "start-grid", "aria-label": "Start here" },
      D.recent.implementation ? card("#/implementation", "Implementation", D.recent.implementation.actions + " agency actions by section") : null,
      dated.length ? card("#/deadlines", "Deadlines", dated.length + " actions with a due date") : null,
      card("#/agencies", "By agency", "What each agency must do"),
      card("#/compare", "Compare with current law", "Current law, SPEED Act, 2024 Senate bill"));
    const debate = el("nav", { class: "start-grid", "aria-label": "The debate and the votes" },
      ix ? card("#/amendments", "What changed on " + S.formatDate(ix.date).replace(/, \d{4}$/, ""), ix.counts.edited + " sections edited, " + ix.counts["new"] + " added") : null,
      pos ? card("#/positions", "Positions on the bill", pos.supports + " support · " + pos.opposes + " oppose") : null,
      ix ? card("#/amendments/reactions", "Reactions to the substitute", ix.reactions.supports + " support · " + ix.reactions.opposes + " oppose") : null,
      (D.recent.house_votes || []).length ? card("#/votes", "House passage", D.recent.house_votes.map((v) => shortDate(v.date) + ": " + v.yeas + " to " + v.nays).join(" · "))
        : rh && rh.tally.length ? card("#/votes", "House vote: what members say", rh.tally.map((t) => t[1] + " " + t[0].toLowerCase()).join(" · ")) : null,
      rv.length ? card("#/votes/senate", "Senate votes", rv.slice().reverse().map((v) => shortDate(v.date) + ": " + v.yeas + " to " + v.nays).join(" · ")) : null,
      re && re.count ? card("#/positions/estimates", "Published estimates", re.count + " figures from " + re.publishers + " publishers") : null);
    /* The next agency deadlines, counted from the signing; past ones drop off on the reader's own date. */
    const today = new Date().toLocaleDateString("sv");
    const ahead = dated.filter((x) => x.date >= today);
    const due = ahead.length ? el("section", { class: "block", "aria-labelledby": "h-due" },
      el("h2", { id: "h-due" }, "Coming due"),
      el("ul", { class: "due-list" }, ahead.slice(0, 4).map((x) => el("li", null,
        el("span", { class: "due-date" }, S.formatDate(x.date)),
        el("span", { class: "due-what" }, el("strong", null, x.agency || "Agency"), ": " + x.action + " ",
          el("a", { href: "#/implementation/" + x.section }, "Sec. " + x.section))))),
      el("p", null, el("a", { href: "#/deadlines" }, "Every action with a due date"), ahead.length < dated.length ? " · " + (dated.length - ahead.length) + " past" : null)) : null;
    const about = el("p", { class: "note overview-note" }, "Law since December 3. Bill pages show the " + S.formatDate(m.released).replace(/, \d{4}$/, "") + " draft; ",
      ix ? ["the signed text is under ", el("a", { href: "#/amendments" }, "Amendments"), ". "] : null,
      pdfLink(1, "Bill PDF", "plain"), " · ", ext(o.summary.source.url, "Senate EPW release"), " · ",
      el("a", { href: "#/method" }, D.checks.inference && (D.checks.inference.stale || D.checks.inference.flagged || D.checks.inference.unchecked) ? "Review incomplete" : "Review status"));

    const status = el("section", { class: "block", "aria-labelledby": "h-status" },
      el("h2", { id: "h-status" }, "The road to the law"),
      el("ul", { class: "status-list" }, o.status.points.map((p) =>
        el("li", null, p.text + " ", el("span", { class: "sources-inline" }, ext(p.source.url, p.source.label))))));

    const guides = {
      deadlines: ["speed", "Research on project delays"],
      datacenters: ["datacenters", "How the bill affects data centers"],
      historic: ["communities/tribes", "Section 106 and tribes"],
    };
    const provisions = el("section", { class: "block", "aria-labelledby": "h-prov" },
      el("h2", { id: "h-prov" }, "Provisions"),
      el("ul", { class: "provisions" }, o.headlines.map((h) =>
        el("li", null,
          el("details", { class: "provision-detail" },
            el("summary", null, el("h3", null, h.title)),
            el("p", null, citedText(h)),
            h.ts && h.ts.some(t => t.source_url) ? null : el("p", { class: "where" }, secLinks(h.sections), readingsLinks(h.sections)),
            guides[h.id] ? el("p", { class: "where" }, el("a", { href: "#/" + guides[h.id][0] }, guides[h.id][1])) : null,
            h.id === "datacenters" && D.compare.bills ? el("p", { class: "where" }, el("a", { href: "#/compare/" + D.compare.bills.id }, "Compare data center bills")) : null)))));

    const clocks = el("section", { class: "block", "aria-labelledby": "h-clocks" },
      el("h2", { id: "h-clocks" }, "Deadlines"),
      el("div", { class: "table-wrap" }, el("table", { class: "data" },
        el("thead", null, el("tr", null, el("th", { scope: "col" }, "Time"), el("th", { scope: "col" }, "For"), el("th", { scope: "col" }, "Text"))),
        el("tbody", null, o.clocks.map((c) => el("tr", null,
          el("td", { class: "figure" }, c.clock),
          el("td", null, c.what),
          el("td", { class: "nowrap" }, secLink(c.section), ", ", pdfLink(c.c[0], S.formatCite(c.c)))))))));

    const money = el("section", { class: "block", "aria-labelledby": "h-money" },
      el("h2", { id: "h-money" }, "Money authorized"),
      el("div", { class: "table-wrap" }, el("table", { class: "data" },
        el("thead", null, el("tr", null, el("th", { scope: "col" }, "Amount"), el("th", { scope: "col" }, "For"), el("th", { scope: "col" }, "Fiscal years"), el("th", { scope: "col" }, "Text"))),
        el("tbody", null, o.money.map((c) => el("tr", null,
          el("td", { class: "figure" }, c.amount),
          el("td", null, c.what),
          el("td", { class: "nowrap", "data-label": "Fiscal years" }, c.years),
          el("td", { class: "nowrap" }, secLink(c.section), ", ", pdfLink(c.c[0], S.formatCite(c.c))))))),
      el("p", { class: "note" }, o.money_note)));

    const cmp = D.compare;
    const changes = el("section", { class: "block", "aria-labelledby": "h-changes" },
      el("h2", { id: "h-changes" }, "Changes from earlier bills"),
      el("div", { class: "two-col" },
        el("div", null,
          el("h3", null, "Added"),
          el("ul", { class: "plain-list" }, cmp.added.slice(0, 5).map((a) => el("li", null, citedText(a), " ", el("span", { class: "where" }, secLinks(a.sections)))))),
        el("div", null,
          el("h3", null, "Left out"),
          el("ul", { class: "plain-list" }, cmp.dropped.slice(0, 5).map((a) =>
            el("li", null, a.text + " ", el("span", { class: "where" }, versionLabel(a.from) + ", ", citeNode(a))))))),
      el("p", null, el("a", { href: "#/compare" }, "Full comparison")));

    // The newest items come baked into core.js; the full lists load with the News pages.
    const recentMedia = D.recent.media;
    const milestones = D.recent.milestones;
    const latest = el("section", { class: "block", "aria-labelledby": "h-latest" },
      el("div", { class: "two-col" },
        el("div", null,
          el("h2", { id: "h-latest" }, "Recent coverage"),
          el("ul", { class: "feed" }, recentMedia.map((it) => el("li", null,
            ext(it.url, it.title, "feed-title"),
            el("span", { class: "feed-meta" }, it.outlet + " · " + S.formatDate(it.date))))),
          el("p", null, el("a", { href: "#/media" }, "All " + D.recent.counts.media + " items"))),
        el("div", null,
          el("h2", null, "Milestones"),
          el("ul", { class: "feed" }, milestones.map((e) => el("li", null,
            el("a", { href: "#/timeline/" + monthKey(e) + "/" + e.id, class: "feed-title" }, e.title),
            el("span", { class: "feed-meta" }, S.formatDate(e.date))))),
          el("p", null, el("a", { href: "#/timeline" }, "All " + D.recent.counts.timeline + " events")))));

    return [head, provisions, due, start,
      el("section", { class: "block", "aria-labelledby": "h-more" }, el("h2", { id: "h-more" }, "More detail"),
        el("div", { class: "rows" }, foldBlock(clocks), foldBlock(money), foldBlock(changes),
          foldBlock(el("section", { class: "block", "aria-labelledby": "h-debate" }, el("h2", { id: "h-debate" }, "The debate and the votes"), debate)),
          foldBlock(status), foldBlock(latest))), about];
  }

  /* ---------- bill: index, section, search ---------- */

  let billTopic = "all";
  /* Who the passed text names to act in a section: the lead agencies from the Implementation map. */
  function ownerLine(n, full) {
    const o = (D.owners || {})[n];
    if (!o) return null;
    const names = o.lead.length ? o.lead : null;
    return el("p", { class: "sec-owner" }, el("strong", null, names ? "Named to act: " : "Names no agency to act"),
      names ? names.join(", ") : null,
      full && o.support.length ? [" · In support: ", o.support.join(", ")] : null,
      full ? [" · ", el("a", { href: "#/implementation/" + n }, o.actions + " " + (o.actions === 1 ? "action" : "actions") + " in Implementation")] : null);
  }

  function structureGroups(list) {
    const groups = [];
    let cur = null;
    list.forEach((s) => {
      const key = s.div + "|" + s.ti;
      if (!cur || cur.key !== key) {
        cur = { key: key, div: s.div, divh: s.divh, ti: s.ti, tih: s.tih, sections: [] };
        groups.push(cur);
      }
      cur.sections.push(s);
    });
    return groups;
  }

  function titleCase(caps) {
    const small = { of: 1, and: 1, the: 1, on: 1, "for": 1, to: 1, "in": 1 };
    return caps.toLowerCase().split(" ").map((w, i) => (i && small[w] ? w : w.charAt(0).toUpperCase() + w.slice(1))).join(" ");
  }

  function groupLabel(g) {
    return titleCase(g.div) + ", " + titleCase(g.ti) + ": " + titleCase(g.tih);
  }

  function renderBillIndex() {
    const counts = {};
    D.sections.forEach((s) => s.topics.forEach((t) => { counts[t] = (counts[t] || 0) + 1; }));
    const topics = Object.keys(D.topics).filter((t) => counts[t]);
    const list = D.sections.filter((s) => (billTopic === "all" || s.topics.indexOf(billTopic) >= 0) );

    const filters = el("div", { class: "filters", role: "group", "aria-label": "Topic" },
      chip("All", billTopic === "all", () => { billTopic = "all"; route(); }, D.sections.length),
      topics.map((t) => chip(D.topics[t], billTopic === t, () => { billTopic = t; route(); }, counts[t])),
      null);

    const fold = billTopic === "all";
    const body = list.length ? structureGroups(list).map((g) => el(fold ? "details" : "section", { class: "index-group" },
      fold ? el("summary", null, el("h2", null, groupLabel(g), el("span", { class: "chip-count" }, g.sections.length))) : el("h2", null, groupLabel(g)),
      el("ul", { class: "index" }, g.sections.map((s) => el("li", null,
        el("a", { href: secHref(s.n), class: "index-head" },
          el("span", { class: "index-num" }, s.n),
          el("span", { class: "index-title" }, s.h)),
        el("span", { class: "index-pages" }, S.formatPages(s.p1, s.p2)),
        el("p", { class: "index-sum" }, firstSentence(s.plain)),
        ownerLine(s.n),
        el("p", { class: "index-tags" }, topicTags(s.topics)))))))
      : el("p", { class: "empty" }, "No sections match.");

    const active = billTopic !== "all";
    const filterBox = el("details", { class: "filter-wrap", open: true },
      el("summary", null, "Topics"), filters);
    return [el("div", { class: "lede" }, el("h1", null, "BAAJA sections"), searchBox("")), filterBox, body];
  }

  function outline(current) {
    const groups = structureGroups(D.sections);
    const nav = el("nav", { class: "outline", "aria-label": "Bill sections" },
      groups.map((g) => {
        const open = g.sections.some((s) => s.n === current);
        return el("details", { open: open },
          el("summary", null, titleCase(g.div).replace("Division ", "Div. ") + ", " + titleCase(g.ti) + ": " + titleCase(g.tih)),
          el("ul", null, g.sections.map((s) => el("li", null,
            el("a", { href: secHref(s.n), "aria-current": s.n === current ? "true" : null, class: s.imp === 3 ? "major" : null },
              s.n + " " + s.h)))));
      }));
    return el("details", { class: "outline-wrap", open: window.matchMedia("(min-width: 1024px)").matches },
      el("summary", { class: "outline-toggle" }, "Sections"), nav);
  }

  function quoteBlock(q) {
    return el("figure", { class: "quote" },
      el("blockquote", null, q.t),
      el("figcaption", null, pdfLink(q.c[0], S.formatCite(q.c)), q.why ? " · " + q.why : null));
  }

  function versusBlock(s) {
    const rows = [["Current law", s.vs.current], ["SPEED Act", s.vs.speed], ["EPRA 2024", s.vs.epra]].filter((r) => r[1]);
    if (!rows.length) return null;
    return foldBlock(el("section", { class: "sec-part machine", "aria-labelledby": "h-vs" },
      el("h2", { id: "h-vs" }, "Earlier versions", el("span", { class: "credit-inline" }, "AI-written")),
      el("dl", { class: "versus" }, rows.map((r) => [el("dt", null, r[0]), el("dd", null, paras(r[1]))]))));
  }

  /* Comparison rows whose BAAJA cell cites section n, as direct links. */
  function compareLinks(n) {
    const c = D.compare;
    const cites = (cell) => cell && (cell.sections || []).indexOf(n) >= 0;
    const links = [];
    c.groups.forEach((g) => g.rows.forEach((r) => {
      if (cites(r.senate)) links.push(el("a", { href: "#/compare/" + g.id + "/" + r.id }, r.topic));
    }));
    if (c.bills && c.bills.rows.some((r) => Object.keys(r).some((k) => cites(r[k])))) {
      links.push(el("a", { href: "#/compare/" + c.bills.id }, c.bills.label));
    }
    (c.focused || []).filter(g => g.section === n).forEach(g => links.push(el("a", { href: "#/compare/" + g.id }, g.label)));
    if (!links.length) return null;
    return el("p", { class: "sec-links" }, "Compare: ", links.map((a, i) => [i ? " · " : null, a]));
  }

  /* "31-4" names the paragraph that starts at page 31, line 4. "31-4-32-2" is a
     cited range: every paragraph it touches, starting with the one it begins in. */
  function anchorTargets(list, nodes, anchor) {
    const r = /^(\d+)-(\d+|x)-(\d+)-(\d+|x)$/.exec(anchor);
    if (!r) {
      const one = document.getElementById("p-" + anchor);
      return one ? [one] : [];
    }
    const at = (page, line) => Number(page) * 10000 + (line == null || line === "x" ? 0 : Number(line));
    const lo = at(r[1], r[2]);
    const hi = at(r[3], r[4] === "x" ? 9999 : r[4]);
    let start = -1;
    list.forEach((p, i) => { if (at(p[0], p[1]) <= lo) start = i; });
    const out = [];
    for (let i = Math.max(start, 0); i < list.length && at(list[i][0], list[i][1]) <= hi; i++) out.push(nodes[i]);
    return out;
  }

  /* What others say a section would do: industry, advocates, lawyers, analysts. */
  const TAKES_BRIEF = 3;
  function takesBlock(s) {
    if (!s.takes) return null;
    const host = el("div", null, loading("Loading readings"));
    ensureTakes().then((T) => fill(host, takesList(T, s))).catch((err) => fill(host, failure(err, "The outside readings")));
    return el("section", { class: "sec-part", "aria-labelledby": "h-takes" },
      el("h2", { id: "h-takes" }, "What others say it would do", el("span", { class: "chip-count" }, s.takes)),
      el("p", { class: "muted" }, "Industry groups, advocates, lawyers and analysts on what this section would do, in their own words."),
      host);
  }

  function takesList(T, s) {
    const mine = T.takes.filter((t) => t.sections.indexOf(s.n) >= 0);
    // Interleave stances so the first few rows show the disagreement. The order
    // is the vocabulary's own (data/takes.json "stances"); a stance missing from
    // it still shows, last.
    const order = Object.keys(T.stances);
    mine.forEach((t) => { if (order.indexOf(t.stance) < 0) order.push(t.stance); });
    const byStance = order.map((k) => mine.filter((t) => t.stance === k));
    const ordered = [];
    const depth = Math.max(0, ...byStance.map((g) => g.length));
    for (let i = 0; i < depth; i++) byStance.forEach((g) => { if (g[i]) ordered.push(g[i]); });
    // Brief by default: who and their claim; the quote, source and bill cite open on tap.
    const row = (t) => el("li", { class: "take" },
      el("details", null,
        el("summary", null,
          el("span", { class: "take-head" },
            el("span", { class: "stance stance-" + t.stance }, T.stances[t.stance]), " ",
            el("strong", null, t.who), el("span", { class: "muted" }, " · " + T.sides[t.side])),
          el("span", { class: "take-claim" }, t.claim)),
        el("blockquote", { class: "take-quote" }, "“" + t.quote + "”"),
        el("p", { class: "where" },
          ext(t.url, t.outlet + ", " + S.formatDate(t.date)), t.speaker && t.speaker !== t.who ? " · " + t.speaker : null,
          t.passage && t.passage.c ? [" · On the bill text at ", claimCite(t.passage.section, t.passage.c)] : null)));
    const list = el("ul", { class: "takes" }, ordered.slice(0, TAKES_BRIEF).map(row));
    const more = ordered.length > TAKES_BRIEF ? el("button", { type: "button", class: "more-toggle show-rest", onclick: (ev) => {
      ordered.slice(TAKES_BRIEF).forEach((t) => list.appendChild(row(t)));
      ev.currentTarget.remove();
      const first = list.children[TAKES_BRIEF];
      first.setAttribute("tabindex", "-1");
      first.focus();
    } }, "More readings (" + (ordered.length - TAKES_BRIEF) + ")") : null;
    return [list, more];
  }

  /* The full text runs to 30 phone screens, so it opens on a tap, from a cite or from a search hit. Opened by
     hand, it stays open from section to section; opened by a link, it does not carry over. */
  let textOpen = false;
  function textFold(s, host, linked) {
    return el("details", { class: "section-fold sec-part text-fold", open: linked || textOpen },
      el("summary", { onclick: (ev) => { textOpen = !ev.currentTarget.parentNode.open; } },
        el("h2", { id: "h-full" }, "Full text"), el("span", { class: "row-count" }, num(s.words) + " words")),
      el("section", { "aria-labelledby": "h-full" }, host));
  }

  function renderSection(n, anchor, query) {
    const s = byNum[n];
    if (!s) return [el("div", { class: "notice" }, el("p", null, "No section " + n + "."), el("p", null, el("a", { href: "#/bill" }, "All sections")))];
    const prev = D.sections[s.order - 1];
    const next = D.sections[s.order + 1];
    const place = [titleCase(s.div), titleCase(s.ti)];
    if (s.su) place.push(s.su);

    const textHost = el("div", { class: "fulltext", id: "fulltext" }, loading("Loading"));
    const article = el("article", { class: "section" },
      el("h1", null, "Sec. " + s.n + ". " + s.h),
      el("p", { class: "sec-meta" },
        el("span", null, place.join(", ")), "·",
        pdfLink(s.p1, S.formatPages(s.p1, s.p2)), "·", el("span", null, num(s.words) + " words"),
        topicTags(s.topics)),
      ownerLine(s.n, true),
      compareLinks(s.n),
      amendNote(s.n),
      pendingNote(s.n),
      el("section", { class: "sec-part machine", "aria-labelledby": "h-sum" },
        el("h2", { id: "h-sum" }, "Summary", el("span", { class: "credit-inline" }, "AI-written")),
        s.ps.map((para) => el("p", { class: "summary" }, citedSentences(para, s.n))),
        s.points.length ? el("ul", { class: "points" }, s.points.map((p) => el("li", null, p.t, p.c ? [" ", claimCite(s.n, p.c)] : null))) : null),
      s.quotes.length ? el("section", { class: "sec-part", "aria-labelledby": "h-key" },
        el("h2", { id: "h-key" }, "Key text"),
        s.quotes.map(quoteBlock)) : null,
      takesBlock(s),
      versusBlock(s),
      textFold(s, textHost, Boolean((anchor && anchor !== "readings") || query)),
      el("nav", { class: "pager", "aria-label": "Neighboring sections" },
        prev ? el("a", { href: secHref(prev.n), rel: "prev" }, "Previous: Sec. " + prev.n + ". " + prev.h) : el("span"),
        next ? el("a", { href: secHref(next.n), rel: "next" }, "Next: Sec. " + next.n + ". " + next.h) : el("span")));

    ensureBill().then((bill) => {
      if (!textHost.isConnected) return;
      const list = bill[n] || [];
      const q = query ? S.parseQuery(query) : null;
      const nodes = list.map((p) => {
        const id = "p-" + p[0] + "-" + (p[1] == null ? "x" : p[1]);
        const rs = q && q.type === "text" ? S.ranges(p[3], q) : null;
        return el("div", { class: "para lvl" + Math.min(p[2], 6), id: id },
          el("a", { class: "gutter", href: pdfHref(p[0]), target: "_blank", rel: "noopener", "aria-label": "Page " + p[0] + (p[1] == null ? "" : ", line " + p[1]) },
            p[0] + (p[1] == null ? "" : ":" + p[1])),
          el("p", null, marked(p[3], rs)));
      });
      fill(textHost, nodes);
      if (anchor === "readings") {
        const h = document.getElementById("h-takes");
        if (h) h.scrollIntoView({ block: "start" });
      } else if (anchor) {
        const targets = anchorTargets(list, nodes, anchor);
        targets.forEach((t) => t.classList.add("target"));
        if (targets.length) targets[0].scrollIntoView({ block: "center" });
      }
    }).catch((err) => fill(textHost, failure(err)));

    return [searchBox(query || ""), el("div", { class: "bill-layout" }, outline(n), article),
      stepDock(sectionArrows(prev && secHref(prev.n), next && secHref(next.n), "section"))];
  }

  function renderSearch(raw) {
    const q = S.parseQuery(raw);
    if (q.type === "empty") return renderBillIndex();
    if (q.type === "section") {
      if (byNum[q.n]) { location.replace(secHref(q.n)); return [loading("Opening section " + q.n)]; }
      return [searchBox(q.raw), el("div", { class: "notice" }, el("p", null, "No section " + q.n + ". Sections run from 1101 to 2302."))];
    }
    const host = el("div", { class: "results" }, loading("Searching"));
    ensureBill().then((bill) => {
      if (!host.isConnected) return;
      if (q.type === "page") {
        const s = S.sectionForPage(D.sections, q.page);
        if (!s) { fill(host, el("div", { class: "notice" }, el("p", null, "The bill has " + D.meta.pages + " pages. Sections start on page 4."))); return; }
        const p = (bill[s.n] || []).find((x) => x[0] >= q.page) || bill[s.n][0];
        location.replace(secHref(s.n, p[0] + "-" + (p[1] == null ? "x" : p[1])));
        return;
      }
      const res = S.searchBill(D.sections, bill, q);
      document.title = "“" + q.raw + "” · Permitting Reform";
      if (!res.sections.length) {
        fill(host,
          el("h1", null, "No matches for “" + q.raw + "”"),
          el("p", null, "The bill says “computational load” for data centers, “claim” for a lawsuit, and “authorization” for a permit."));
        return;
      }
      const enc = encodeURIComponent(q.raw);
      const blocks = res.sections.map((r) => {
        const s = byNum[r.n];
        const shown = r.hits.slice(0, 3);
        const anchorOf = (hit) => hit.page + "-" + (hit.line == null ? "x" : hit.line) + "/" + enc;
        return el("section", { class: "result" },
          el("h2", null, el("a", { href: shown.length ? secHref(s.n, anchorOf(shown[0])) : secHref(s.n) }, "Sec. " + s.n + ". " + s.h)),
          el("p", { class: "result-meta" }, S.formatPages(s.p1, s.p2),
            r.hits.length ? " · " + r.hits.length + (r.hits.length === 1 ? " passage" : " passages") : " · in the summary"),
          !shown.length ? el("p", { class: "result-sum" }, marked(firstSentence(s.plain), S.ranges(firstSentence(s.plain), q))) : null,
          el("ul", { class: "passages" }, shown.map((hit) => {
            const p = bill[s.n][hit.i];
            const sn = S.snippet(p[3], S.ranges(p[3], q), 260);
            return el("li", null,
              el("a", { class: "gutter", href: secHref(s.n, anchorOf(hit)), "aria-label": "Page " + p[0] + ", line " + p[1] }, p[0] + ":" + p[1]),
              el("p", null, sn.lead ? "… " : null, marked(sn.text, sn.ranges), sn.trail ? " …" : null));
          })),
          r.hits.length > shown.length ? el("p", { class: "more" }, el("a", { href: secHref(s.n, anchorOf(shown[0])) }, "All " + r.hits.length + " passages")) : null);
      });
      fill(host,
        el("h1", null, "“" + q.raw + "”"),
        el("p", { class: "facts", role: "status" }, num(res.passages) + (res.passages === 1 ? " passage in " : " passages in ") + res.sections.length + (res.sections.length === 1 ? " section" : " sections")),
        blocks);
    }).catch((err) => fill(host, failure(err)));
    return [searchBox(q.raw), host];
  }

  /* ---------- compare ---------- */

  function versionLabel(key) {
    const v = D.compare.versions.find((x) => x.key === key);
    return v ? v.label : key;
  }

  function citeNode(cell) {
    if (!cell.cite) return null;
    return safeUrl(cell.url) ? ext(cell.url, cell.cite) : cell.cite;
  }

  function compareCell(cell) {
    const kids = [el("span", { class: "cell-text" }, citedText(cell))];
    if (cell.sections && cell.sections.length) kids.push(el("span", { class: "cell-cite" }, secLinks(cell.sections)));
    else if (cell.cite) kids.push(el("span", { class: "cell-cite" }, citeNode(cell)));
    if (cell.quote) kids.push(el("details", { class: "cell-source" },
      el("summary", null, "Source passage"), el("blockquote", null, cell.quote)));
    return kids;
  }

  /* Below 1024px a comparison shows BAAJA beside one chosen version; the chips pick it. */
  const cmpWith = { main: "current", bills: "rpa" };
  const cmpOpen = new Set();
  function withChips(which, versions) {
    return el("div", { class: "filters with-chips", "data-comparison": which, role: "group", "aria-label": "Compare BAAJA with" },
      el("span", { class: "with-label" }, "BAAJA vs."),
      versions.filter((v) => v.key !== "senate").map((v) =>
        chip(v.label, cmpWith[which] === v.key, () => { cmpWith[which] = v.key; route();
          const active = view.querySelector(`[data-comparison="${which}"] .chip[aria-pressed="true"]`);
          if (active) active.focus({ preventScroll: true }); })));
  }
  function phoneClass(which, key) {
    return "col-" + key + (key === "senate" || key === cmpWith[which] ? "" : " off-phone");
  }

  /* A table of other bills on one subject, with its own columns (data centers). */
  /* Below 1024px each comparison row opens on tap; the subject alone says what it covers. */
  const PHONE = window.matchMedia("(max-width: 1023px)"); /* where comparison tables stack */
  function rowHead(topic, id) {
    if (!PHONE.matches) return topic;
    return el("button", { type: "button", class: "row-toggle", "aria-expanded": cmpOpen.has(id) ? "true" : "false", onclick: (ev) => {
      const tr = ev.currentTarget.closest("tr");
      const open = tr.classList.toggle("open");
      if (open) cmpOpen.add(id); else cmpOpen.delete(id);
      const note = tr.nextElementSibling;
      if (note && note.classList.contains("row-note")) note.classList.toggle("open", open);
      ev.currentTarget.setAttribute("aria-expanded", open ? "true" : "false");
    } }, topic);
  }

  function versionList(vs) {
    return el("details", { class: "versions-wrap", open: !PHONE.matches },
      el("summary", null, "Versions compared"),
      el("dl", { class: "versions" }, vs.map((v) => el("div", null,
        el("dt", null, safeUrl(v.url) ? ext(v.url, v.label) : v.label),
        el("dd", null, v.sub)))));
  }

  function renderBills(b) {
    const keys = b.versions.map((v) => v.key);
    return el("section", { class: "block", id: b.id },
      el("h2", null, b.label),
      b.intro ? el("p", { class: "muted" }, b.intro) : null,
      el("p", { class: "note" }, "Proposed laws. Related BAAJA provisions: ", secLinks(["2102", "2107", "2108", "2109", "2110", "2111", "2114"])),
      versionList(b.versions),
      withChips("bills", b.versions),
      el("div", { class: "table-wrap" }, el("table", { class: "compare compare-bills" },
        el("thead", null, el("tr", null, el("th", { scope: "col" }, "Subject"), b.versions.map((v) => el("th", { scope: "col", class: phoneClass("bills", v.key) }, v.label)))),
        el("tbody", null, b.rows.map((r) => el("tr", { id: "row-bills-" + r.id, class: cmpOpen.has("bills-" + r.id) ? "open" : null },
          el("th", { scope: "row" }, rowHead(r.topic, "bills-" + r.id)),
          keys.map((k) => el("td", { class: phoneClass("bills", k), "data-label": b.versions.find((v) => v.key === k).label }, compareCell(r[k]), k === "senate" ? subNote(r[k]) : null))))))),
      b.others && b.others.length ? [el("h3", null, b.others_label),
        el("ul", { class: "plain-list" }, b.others.map((o) => el("li", null, o.text + " ", el("span", { class: "where" }, citeNode(o)))))] : null);
  }

  function focusedComparison(g) {
    return el("section", {class:"block focused-comparison", id:g.id},
      el("h2", null, g.label), el("p", null, g.question),
      el("h3", null, "BAAJA · Sec. " + g.section), el("p", null, citedText(g, "baseline")), subNote({ sections: [g.section] }),
      g.entries.map(e => el("div", null, el("h3", null, e.label), el("p", null, e.text, " ", ext(e.url, e.cite)))));
  }

  /* Under a BAAJA cell: what the November substitute did to the sections it cites. */
  function subNote(cell) {
    const ix = D.amend_index;
    const nums = (cell && cell.sections) || [];
    if (!ix || !nums.length) return null;
    const hits = nums.map((n) => [n, ix.sections[n]]).filter(([, h]) => h && h.status !== "unchanged");
    const date = S.formatDate(ix.date).replace(/, \d{4}$/, "");
    if (!hits.length) return el("p", { class: "sub-note" }, date + " substitute: unchanged");
    return el("p", { class: "sub-note" }, date + " substitute: ", hits.map(([n, h], i) => [i ? ", " : null,
      el("a", { href: "#/amendments/sec/" + h.id }, ({ edited: "edits", dropped: "drops", moved: "renumbers" })[h.status] + " Sec. " + n)]));
  }

  function renderCompare(groupId) {
    const c = D.compare;
    const bills = c.bills || null;
    const billsOnly = bills && groupId === bills.id;
    const focused = c.focused || [];
    const selection = focused.find(g => g.id === groupId);
    const special = billsOnly || selection;
    const groups = special ? [] : groupId && c.groups.some((g) => g.id === groupId) ? c.groups.filter((g) => g.id === groupId) : c.groups;
    const keys = c.versions.map((v) => v.key);
    const filters = el("div", { class: "filters", role: "group", "aria-label": "Subject" },
      el("a", { class: "chip", href: "#/compare", "aria-current": !groupId || (!special && groups.length === c.groups.length) ? "true" : null }, "All"),
      c.groups.map((g) => el("a", { class: "chip", href: "#/compare/" + g.id, "aria-current": groups.length === 1 && groups[0].id === g.id ? "true" : null }, g.label)),
      bills ? el("a", { class: "chip", href: "#/compare/" + bills.id, "aria-current": billsOnly ? "true" : null }, bills.label) : null,
      focused.map(g => el("a", {class:"chip", href:"#/compare/" + g.id, "aria-current":selection === g ? "true" : null}, g.label)));

    const versions = versionList(c.versions);

    const foldGroups = !groupId && !PHONE.matches;
    const tables = groups.map((g) => el("section", { class: "block" },
      el("h2", null, g.label),
      el("div", { class: "table-wrap" }, el("table", { class: "compare" },
        el("thead", null, el("tr", null, el("th", { scope: "col" }, "Subject"), c.versions.map((v) => el("th", { scope: "col", class: phoneClass("main", v.key) }, v.label)))),
        el("tbody", null, g.rows.map((r) => [el("tr", { id: "row-" + r.id, class: cmpOpen.has(r.id) ? "open" : null },
          el("th", { scope: "row" }, rowHead(r.topic, r.id)),
          keys.map((k) => el("td", { class: phoneClass("main", k), "data-label": versionLabel(k) }, compareCell(r[k]), k === "senate" ? subNote(r[k]) : null))),
          r.note ? el("tr", { class: "row-note" + (cmpOpen.has(r.id) ? " open" : "") },
            el("td", { colspan: keys.length + 1 }, el("strong", null, r.note.label + ". "), el("span", { class: "cell-text" }, r.note.text),
              el("span", { class: "cell-cite" }, r.note.sources.map((src, i) => [i ? " · " : null, citeNode(src)])))) : null]))))))
      .map((block) => foldGroups ? foldBlock(block) : block);

    const lists = foldBlock(el("section", { class: "block" },
      el("h2", null, "Added and left out"),
      el("div", { class: "two-col" },
        el("div", null,
          el("h3", null, "Added in BAAJA"),
          el("ul", { class: "plain-list" }, c.added.map((a) => el("li", null, citedText(a), " ", el("span", { class: "where" }, secLinks(a.sections)))))),
        el("div", null,
          el("h3", null, "Left out of BAAJA"),
          ["speed", "epra"].map((k) => [
            el("h4", null, versionLabel(k)),
            el("ul", { class: "plain-list" }, c.dropped.filter((d) => d.from === k).map((d) => el("li", null, d.text + " ", el("span", { class: "where" }, citeNode(d)))))])))));

    return [
      el("div", { class: "lede" }, el("h1", null, "Comparison", el("span", { class: "credit-inline" }, "AI-written"))),
      special ? null : versions, filters, special ? null : withChips("main", c.versions),
      tables, bills && billsOnly ? renderBills(bills) : bills && !groupId ? foldBlock(renderBills(bills)) : null,
      selection ? focusedComparison(selection) : (!groupId || billsOnly) ? el("section", {class:"block"}, el("h2", null, "Related bill comparisons"),
        el("ul", {class:"plain-list"}, focused.filter(g => !billsOnly || g.id.startsWith("data-center-")).map(g =>
          el("li", null, el("a", {href:"#/compare/" + g.id}, g.label), ": " + g.question)))) : null,
      !groupId && c.included ? renderIncluded(c.included) : null, groupId ? null : lists];
  }

  /* House bills BAAJA takes in, from BPC Action's list, with how much of each bill's text the passed text carries
     word for word. The share measures carried-over text, not whether the provisions do the same thing. */
  function renderIncluded(inc) {
    const GROUP = { incorporated: "Incorporated", overlapping: "Overlapping" };
    const pct = (x) => Math.round(x * 100) + "%";
    return el("section", { class: "block", "aria-labelledby": "h-included" },
      el("h2", { id: "h-included" }, "House bills the passed text takes in"),
      el("div", { class: "pos-list" }, openRow("pos-house", "included-bills", el("span", { class: "event-head" },
        el("span", { class: "pos-count" }, String(inc.bills.length)), " ",
        el("span", { class: "event-title" }, "House bills on BPC Action's list"),
        el("span", { class: "pos-tally" }, inc.bills.filter((b) => b.group === "incorporated").length + " incorporated, " + inc.bills.filter((b) => b.group === "overlapping").length + " overlapping")), [
      el("p", { class: "facts" }, "The list, each bill's description and its House status come from ", ext(inc.source.url, inc.source.label),
        ". Text carried: share of the bill's " + inc.phrase_words + "-word phrases found word for word in the passed text."),
      el("div", { class: "table-wrap" }, el("table", { class: "tally included-bills" },
        el("thead", null, el("tr", null, el("th", { scope: "col" }, "Bill"), el("th", { scope: "col" }, "BPC Action's list"),
          el("th", { scope: "col", class: "n" }, "Text carried"), el("th", { scope: "col" }, "Where in BAAJA"))),
        el("tbody", null, inc.bills.map((b) => el("tr", null,
          el("th", { scope: "row" }, ext(b.url, b.bill), " " + b.name, el("p", { class: "facts" }, b.what + " " + b.status + ". Text compared: " + b.version + ".")),
          el("td", null, GROUP[b.group] || b.group),
          el("td", { class: "n" }, pct(b.share)),
          el("td", null, b.sections.slice(0, 3).map((x, i) => [i ? ", " : null, el("a", { href: "#/amendments/sec/" + x.n }, "Sec. " + x.n), " (" + pct(x.share) + ")"])))))))])));
  }

  /* Long lists open brief: two lines of summary, the rest behind More. */
  let brief = true;
  function briefChip() {
    return chip("Full entries", !brief, () => { brief = !brief; route(); });
  }
  function moreButton() {
    if (!brief) return null;
    return el("button", { type: "button", class: "more-toggle", "aria-expanded": "false", onclick: (ev) => {
      const b = ev.currentTarget;
      const open = b.closest(".event, .media-item, .person").classList.toggle("open");
      b.setAttribute("aria-expanded", open ? "true" : "false");
      b.textContent = open ? "Less" : "More";
    } }, "More");
  }

  /* ---------- communities ---------- */

  const EFFECT = { narrows: "Narrows", expands: "Expands", changes: "Changes" };
  let cmWho = "all";
  let cmEffect = "all";
  let cmPart = null;

  /* One change as a card: topic, effect and who it touches stay visible; current law and the
     bill's text open below as two labeled blocks, side by side on wide screens. Shared by
     Communities and Data centers so the two pages cannot drift. */
  function changeCard(r, who, id, bodyId) {
    const head = [el("span", { class: "cm-topic" }, r.topic), " ", el("span", { class: "effect effect-" + r.effect }, EFFECT[r.effect])];
    return el("article", { class: "cm-row", id: id },
      el("h3", null, brief
        ? el("button", { type: "button", class: "event-toggle", "aria-expanded": "false", "aria-controls": bodyId, onclick: (ev) => {
            const open = ev.currentTarget.closest(".cm-row").classList.toggle("open");
            ev.currentTarget.setAttribute("aria-expanded", open ? "true" : "false");
          } }, head)
        : head),
      el("p", { class: "cm-who" }, r.who.map((w) => who[w]).join(" · ")),
      el("div", { class: "cm-body", id: bodyId },
        el("div", { class: "cm-compare" },
          el("div", { class: "cm-now" }, el("h4", null, "Current law"), el("p", null, r.now),
            r.now_cite ? el("p", { class: "where" }, safeUrl(r.now_url) ? ext(r.now_url, r.now_cite) : r.now_cite) : null),
          el("div", { class: "cm-bill" }, el("h4", null, "Under the bill"), el("p", null, citedText(r, "baaja")),
            el("p", { class: "where" }, secLinks(r.sections), readingsLinks(r.sections)))),
        r.quote ? el("figure", { class: "quote small" },
          el("blockquote", null, r.quote),
          r.c ? el("figcaption", null, pdfLink(r.c[0], S.formatCite(r.c))) : null) : null));
  }

  /* Who and Effect chips over a set of rows; the Who row stays in view, the rest sit under More filters. */
  function changeFilters(doc, all, whoLabel, everyone, getWho, setWho, getEffect, setEffect) {
    const whoCount = {};
    all.forEach((r) => r.who.forEach((w) => { whoCount[w] = (whoCount[w] || 0) + 1; }));
    const effCount = {};
    all.forEach((r) => { effCount[r.effect] = (effCount[r.effect] || 0) + 1; });
    const whoChips = el("div", { class: "filters", role: "group", "aria-label": whoLabel },
      chip(everyone, getWho() === "all", () => { setWho("all"); route(); }, all.length),
      Object.keys(doc.who).filter((w) => whoCount[w]).map((w) => chip(doc.who[w], getWho() === w, () => { setWho(w); route(); }, whoCount[w])));
    const effectChips = el("div", { class: "filters", role: "group", "aria-label": "Effect" },
      chip("All changes", getEffect() === "all", () => { setEffect("all"); route(); }),
      Object.keys(EFFECT).filter((k) => effCount[k]).map((k) => chip(EFFECT[k], getEffect() === k, () => { setEffect(k); route(); }, effCount[k])),
      briefChip());
    return [whoChips, moreFilters((getEffect() !== "all") + !brief, effectChips)];
  }

  function changeGroups(doc, rows, headPrefix, idPrefix, bodyPrefix) {
    return doc.groups.map((g) => {
      const list = rows.filter((r) => r.group === g.id);
      if (!list.length) return null;
      return el("section", { class: "block" },
        el("h2", { id: headPrefix + g.id }, g.label, el("span", { class: "chip-count" }, list.length)),
        g.note ? el("p", { class: "muted" }, g.note) : null,
        el("div", { class: "cm-list" + (brief ? " brief" : "") }, list.map((r) => changeCard(r, doc.who, idPrefix + r.id, bodyPrefix + r.id))));
    });
  }

  /* #/communities lists the four parts; #/communities/<part> shows one part's changes. */
  function renderCommunities(partId) {
    const c = D.communities;
    if (!c) return [el("div", { class: "lede" }, el("h1", null, "Communities")), el("p", { class: "empty" }, "Not yet compiled.")];
    const part = c.pages.find((pg) => pg.id === partId);
    const count = (id) => c.rows.filter((r) => r.page === id).length;
    const picker = el("nav", { class: "filters part-picker", "aria-label": "Parts of Communities" },
      el("span", { class: "jumps-label", "aria-hidden": "true" }, "Parts:"),
      el("a", { class: "chip", href: "#/communities", "aria-current": part ? null : "true" }, "All parts"),
      c.pages.map((pg) => el("a", { class: "chip", href: "#/communities/" + pg.id, "aria-current": part === pg ? "true" : null },
        pg.label, el("span", { class: "chip-count" }, count(pg.id)))));
    if (!part) {
      return [
        el("div", { class: "lede" }, el("h1", null, "Communities", el("span", { class: "credit-inline" }, "AI-written")),
          c.intro ? el("p", null, c.intro) : null,
          el("p", { class: "facts" }, c.rows.length + " changes in " + c.pages.length + " parts")),
        el("nav", { class: "part-grid", "aria-label": "Parts of Communities" }, c.pages.map((pg) =>
          el("a", { class: "part-card", href: "#/communities/" + pg.id },
            el("span", { class: "part-title" }, el("span", { class: "part-name" }, pg.label), el("span", { class: "chip-count" }, count(pg.id))),
            el("span", { class: "part-note" }, pg.note))))];
    }
    // Filters belong to one part; opening another part starts from all of its changes.
    if (cmPart !== part.id) { cmPart = part.id; cmWho = "all"; cmEffect = "all"; }
    const all = c.rows.filter((r) => r.page === part.id);
    const rows = all.filter((r) => (cmWho === "all" || r.who.indexOf(cmWho) >= 0) && (cmEffect === "all" || r.effect === cmEffect));
    return [
      picker,
      el("div", { class: "lede" }, el("h1", null, part.label, el("span", { class: "credit-inline" }, "AI-written")),
        el("p", null, part.note),
        el("p", { class: "facts", role: "status" }, rows.length + " of " + all.length + " changes")),
      changeFilters(c, all, "Who", "Everyone", () => cmWho, (v) => { cmWho = v; }, () => cmEffect, (v) => { cmEffect = v; }),
      rows.length ? changeGroups(c, rows, "cg-", "cm-", "cb-") : el("p", { class: "empty" }, "No changes match.")];
  }

  /* ---------- data centers ---------- */

  let dcWho = "all";
  let dcEffect = "all";

  function renderDataCenters() {
    const d = D.datacenters;
    if (!d) return [el("div", { class: "lede" }, el("h1", null, "Data centers")), el("p", { class: "empty" }, "Not yet compiled.")];
    const rows = d.rows.filter((r) => (dcWho === "all" || r.who.indexOf(dcWho) >= 0) && (dcEffect === "all" || r.effect === dcEffect));
    return [
      el("div", { class: "lede" }, el("h1", null, "Data centers and interconnection", el("span", { class: "credit-inline" }, "AI-written")),
        d.intro ? el("p", null, d.intro) : null,
        el("p", { class: "facts", role: "status" }, rows.length + " of " + d.rows.length + " provisions")),
      changeFilters(d, d.rows, "Affected party", "All entities", () => dcWho, (v) => { dcWho = v; }, () => dcEffect, (v) => { dcEffect = v; }),
      rows.length ? changeGroups(d, rows, "dcg-", "dc-", "dcb-") : el("p", { class: "empty" }, "No provisions match.")];
  }

  /* ---------- speed ---------- */

  /* What research found slows projects, row by row. A row's heading carries its
     headline figure, so the collapsed list answers "what slows projects" without a tap.
     The bill appears only as passages the build located; readings load with takes.js. */
  /* One study as a card: what it found, the sentence it was copied from, then who published it.
     The source title goes on its own line so a long title does not bury the finding. */
  function speedEvidence(ev) {
    return el("li", { class: "study" },
      el("p", { class: "study-finding" }, ev.finding),
      el("blockquote", { class: "voice-quote" }, ev.quote),
      el("p", { class: "study-source" }, el("strong", null, ev.org), ", " + ev.date.slice(0, 4) +
        (ev.period ? " · data: " + ev.period : "")),
      el("p", { class: "study-link" }, ext(ev.url, ev.title),
        ev.lk ? el("span", { class: "unchecked" }, " (" + LINK_NOTE[ev.lk] + ")") : null));
  }

  function speedRow(b) {
    const head = el("span", { class: "event-head" },
      el("span", { class: "event-title" }, b.title),
      el("span", { class: "pos-tally" }, b.headline));
    const readings = el("div", null);
    if ((b.readings || []).length) {
      ensureTakes().then((T) => {
        const list = b.readings.map((id) => T.takes.find((t) => t.id === id)).filter(Boolean);
        fill(readings, el("div", { class: "voices" },
          el("h4", null, "Readings of the bill on this", el("span", { class: "chip-count" }, list.length)),
          el("ul", null, list.map((t) => disputeReading(T, t)))));
      }).catch((err) => fill(readings, failure(err, "The outside readings")));
    }
    return openRow("pos-issue speed-row", "speed-" + b.id, head, [
      el("div", { class: "voices" }, el("h4", null, "What research found", el("span", { class: "chip-count" }, b.evidence.length)),
        el("ul", { class: "study-list" }, b.evidence.map(speedEvidence))),
      b.disagreement ? el("div", { class: "study-gap" }, el("h4", null, "About these figures"), el("p", null, b.disagreement)) : null,
      el("div", { class: "dispute-text" }, el("h4", null, "The bill's text"),
        (b.passages || []).map((p) => el("figure", { class: "quote small" },
          el("blockquote", null, p.text),
          el("figcaption", null, "Sec. " + p.section, p.c ? [" · ", claimCite(p.section, p.c)] : null))),
        b.sections.length
          ? el("p", { class: "where" }, secLinks(b.sections), readingsLinks(b.sections))
          : el("p", { class: "muted" }, "No section is aimed at this cause.")),
      readings]);
  }

  function renderSpeed() {
    const d = D.speed;
    if (!d) return [el("div", { class: "lede" }, el("h1", null, "Research on project delays")), el("p", { class: "empty" }, "Not yet compiled.")];
    const studies = new Set();
    d.blockers.forEach((b) => b.evidence.forEach((ev) => studies.add(ev.url)));
    return [
      el("div", { class: "lede" }, el("h1", null, "Research on project delays"),
        el("p", null, d.intro),
        el("p", { class: "facts", role: "status" }, plural(d.blockers.length, "cause", "causes") + " · " + plural(studies.size, "study or dataset", "studies and datasets"))),
      el("div", { class: "pos-list" }, d.blockers.map(speedRow))];
  }

  /* ---------- timeline ---------- */

  const BRANCHES = [["all", "All"], ["executive", "White House"], ["agency", "Agencies"], ["congress_house", "House"], ["congress_senate", "Senate"], ["court", "Courts"], ["states", "States"], ["other", "Other"]];
  let tlBranch = "all";
  let tlMilestones = false;
  let tlTopic = "all";
  const TL_PAGE = 12;
  let tlLimit = TL_PAGE;
  let tlRefocus = null; /* the control to focus after the milestone line re-renders */

  function branchLabel(key) {
    const b = BRANCHES.find((x) => x[0] === key);
    return b ? b[1] : "Other";
  }

  /* The milestone line starts at the administration's first month; earlier background events group as "early". */
  const AXIS_START = "2025-01";
  function monthKey(e) {
    return e.date < AXIS_START ? "early" : e.date.slice(0, 7);
  }
  function monthName(key, short) {
    if (key === "early") return "Before 2025";
    const name = S.months[Number(key.slice(5, 7)) - 1];
    return (short ? name.slice(0, 3) : name) + " " + key.slice(0, 4);
  }
  function shortDate(iso) {
    return S.months[Number(iso.slice(5, 7)) - 1].slice(0, 3) + " " + Number(iso.slice(8, 10));
  }
  function axisKeys() {
    const keys = D.timeline.some((e) => e.date < AXIS_START) ? ["early"] : [];
    const last = D.timeline.reduce((m, e) => (e.date > m ? e.date : m), AXIS_START).slice(0, 7);
    let y = Number(AXIS_START.slice(0, 4));
    let m = Number(AXIS_START.slice(5, 7));
    for (;;) {
      const k = y + "-" + String(m).padStart(2, "0");
      keys.push(k);
      if (k >= last) break;
      m += 1;
      if (m > 12) { m = 1; y += 1; }
    }
    return keys;
  }

  /* Open a listed event. From the milestone line, focus stays on the line and the page stays put. */
  function openEvent(id, fromLine) {
    const node = document.getElementById("ev-" + id);
    if (!node) return;
    node.classList.add("open");
    const t = node.querySelector(".event-toggle");
    if (t) t.setAttribute("aria-expanded", "true");
    if (fromLine) return;
    if (t) t.focus({ preventScroll: true });
    node.scrollIntoView({ block: "start" });
  }

  function renderTimeline(monthParam, picked) {
    const keys = axisKeys();
    const month = keys.indexOf(monthParam) >= 0 ? monthParam : null;
    const all = D.timeline.slice().sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : 0));
    const counts = {};
    all.forEach((e) => { counts[e.branch] = (counts[e.branch] || 0) + 1; });
    const matching = all.filter((e) => (tlBranch === "all" || e.branch === tlBranch) && (!tlMilestones || e.milestone) &&
      (tlTopic === "all" || (e.topics || []).indexOf(tlTopic) >= 0));
    const list = month ? matching.filter((e) => monthKey(e) === month) : matching;
    /* A linked event past the current batch widens this render's batch to reach it, so the link always opens its event.
       tlLimit itself stays put, so leaving the link for the full list starts again at one page. */
    const at = picked ? list.findIndex((e) => e.id === picked) : -1;
    const limit = at >= tlLimit ? Math.ceil((at + 1) / TL_PAGE) * TL_PAGE : tlLimit;
    const filters = el("div", { class: "filters", role: "group", "aria-label": "Branch" },
      BRANCHES.filter((b) => b[0] === "all" || counts[b[0]]).map((b) =>
        chip(b[1], tlBranch === b[0], () => { tlBranch = b[0]; tlLimit = TL_PAGE; route(); }, b[0] === "all" ? all.length : counts[b[0]])));
    const topicCounts = {};
    all.forEach((e) => (e.topics || []).forEach((t) => { topicCounts[t] = (topicCounts[t] || 0) + 1; }));
    const topicSelect = el("select", { class: "chip chip-select", "aria-label": "Topic", onchange: (ev) => {
      tlTopic = ev.currentTarget.value; tlLimit = TL_PAGE; route();
      const again = view.querySelector(".chip-select");
      if (again) again.focus({ preventScroll: true });
    } },
      el("option", { value: "all" }, "All topics"),
      Object.keys(D.topics).filter((t) => topicCounts[t]).map((t) =>
        el("option", { value: t, selected: tlTopic === t }, D.topics[t] + " (" + topicCounts[t] + ")")));
    const more = el("div", { class: "filters", role: "group", "aria-label": "Topic and detail" },
      topicSelect,
      chip("Milestones", tlMilestones, () => { tlMilestones = !tlMilestones; tlLimit = TL_PAGE; route(); }, all.filter((e) => e.milestone).length),
      briefChip());
    const out = [];
    let year = null;
    list.slice(0, limit).forEach((e) => {
      const y = e.date.slice(0, 4);
      if (y !== year) { year = y; out.push(el("h2", { class: "year", id: "y-" + y }, y)); }
      const body = el("div", { class: "event-body", id: "eb-" + e.id },
        el("p", { class: "event-meta" }, S.formatDate(e.date) + " · " + branchLabel(e.branch) + (e.background ? " · before 2025" : "") + (e.milestone ? " · milestone" : "")),
        el("p", null, e.summary),
        e.sections && e.sections.length ? el("p", { class: "where" }, "In the bill: ", secLinks(e.sections)) : null,
        e.quote && e.quote.text ? el("figure", { class: "quote small" },
          el("blockquote", null, e.quote.text),
          el("figcaption", null, safeUrl(e.quote.source_url) ? ext(e.quote.source_url, e.quote.speaker || "Source") : e.quote.speaker)) : null,
        sourceList(e.sources));
      const head = el("span", { class: "event-head" },
        el("span", { class: "event-date" }, shortDate(e.date)), " ", el("span", { class: "event-title" }, e.title));
      out.push(el("article", { class: "event" + (e.milestone ? " milestone" : ""), id: "ev-" + e.id },
        el("h3", null, brief
          ? el("button", { type: "button", class: "event-toggle", "aria-expanded": "false", "aria-controls": "eb-" + e.id, onclick: (ev) => {
              const open = ev.currentTarget.closest(".event").classList.toggle("open");
              ev.currentTarget.setAttribute("aria-expanded", open ? "true" : "false");
            } }, head)
          : head),
        body));
    });
    const status = month
      ? monthName(month, true) + ": " + list.length + (list.length === 1 ? " event" : " events")
      : "Newest " + Math.min(limit, list.length) + " of " + list.length + (list.length === all.length ? " events" : " matching events (" + all.length + " total)");
    return [
      el("div", { class: "lede" }, el("h1", null, "Timeline")),
      timelineLine(month, picked, status),
      el("div", { class: "filter-bar" }, filters), moreFilters((tlTopic !== "all") + tlMilestones + !brief, more),
      list.length ? el("div", { class: "timeline" + (brief ? " brief" : "") }, out) : el("p", { class: "empty" }, "No events match."),
      list.length > limit ? el("button", { type: "button", class: "chip show-rest", onclick: () => {
        const next = list[limit].id; tlLimit = limit + TL_PAGE; route();
        const node = document.getElementById("ev-" + next); node.tabIndex = -1; node.focus();
      } }, "Show " + Math.min(12, list.length - limit) + " more events") : null];
  }

  /* Milestones on one line, placed by date; the shape says who acted. A tap opens the event in its month. */
  const SHAPES = { congress_house: "circle", congress_senate: "circle", executive: "square", agency: "square", court: "diamond" };
  function timelineLine(month, picked, status) {
    const ms = D.timeline.filter((e) => e.milestone).sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0));
    const day = (iso) => Date.UTC(Number(iso.slice(0, 4)), Number(iso.slice(5, 7)) - 1, Number(iso.slice(8, 10)));
    const t0 = day(AXIS_START + "-01");
    const lastDate = D.timeline.reduce((m, e) => (e.date > m ? e.date : m), AXIS_START + "-01");
    const t1 = day(lastDate) + 20 * 864e5;
    const pos = (iso) => ((day(iso) - t0) / (t1 - t0)) * 100;
    const sel = ms.findIndex((e) => e.id === picked);
    const open = (e, refocus) => { tlRefocus = refocus || null; location.hash = "#/timeline/" + monthKey(e) + "/" + e.id; };

    /* Neighbours closer than 4.5% of the width stack upward so each symbol stays tappable. */
    const lanes = [];
    const marks = ms.map((e, i) => {
      const x = pos(e.date);
      let lane = 0;
      while (lanes[lane] != null && x - lanes[lane] < 4.5) lane += 1;
      lanes[lane] = x;
      return el("button", {
        type: "button", class: "tl-mark" + (i === sel ? " sel" : ""),
        style: "left:" + x.toFixed(2) + "%;--lane:" + lane, "data-id": e.id,
        tabindex: i === (sel >= 0 ? sel : ms.length - 1) ? "0" : "-1", "aria-current": i === sel ? "true" : null,
        "aria-label": S.formatDate(e.date) + ": " + e.title, title: S.formatDate(e.date) + ": " + e.title,
        onclick: () => open(e, '.tl-mark[data-id="' + e.id + '"]'),
      }, el("span", { class: "tl-sym " + (SHAPES[e.branch] || "circle"), "aria-hidden": "true" }));
    });
    const ticks = [];
    for (let y = Number(AXIS_START.slice(0, 4)); day(y + "-01-01") < t1; y += 1) {
      for (let m = 1; m <= 12; m += 1) {
        const iso = y + "-" + String(m).padStart(2, "0") + "-01";
        if (day(iso) < t0 || day(iso) >= t1) continue;
        ticks.push(el("span", { class: "tl-tick" + (m === 1 ? " tl-year" : ""), style: "left:" + pos(iso).toFixed(2) + "%", "aria-hidden": "true" },
          m === 1 ? String(y) : S.months[m - 1].charAt(0)));
      }
    }
    /* Clustered symbols are smaller than a fingertip: a pointer on a drawn symbol picks it, and one in a gap
       picks the nearest symbol within 28px.
       The buttons themselves take keyboard and screen reader input. */
    const nearest = (ev) => {
      for (let i = marks.length - 1; i >= 0; i -= 1) {
        const r = marks[i].firstChild.getBoundingClientRect();
        if (ev.clientX >= r.left && ev.clientX <= r.right && ev.clientY >= r.top && ev.clientY <= r.bottom) return i;
      }
      let best = null;
      let bestD = 28;
      marks.forEach((m, i) => {
        const r = m.firstChild.getBoundingClientRect();
        const d = Math.hypot(ev.clientX - (r.left + r.width / 2), ev.clientY - (r.top + r.height / 2));
        if (d < bestD) { bestD = d; best = i; }
      });
      return best;
    };
    const line = el("div", { class: "tl-line", role: "group", "aria-label": "Milestones", style: "--lanes:" + lanes.length,
      onclick: (ev) => {
        if (ev.target.closest(".tl-mark")) return;
        const i = nearest(ev);
        if (i !== null) open(ms[i], '.tl-mark[data-id="' + ms[i].id + '"]');
      },
      onmousemove: (ev) => {
        const i = nearest(ev);
        preview(i === null ? null : ms[i]);
        line.classList.toggle("near", i !== null);
        marks.forEach((m, j) => m.classList.toggle("hover", j === i));
      },
      onmouseleave: () => { preview(null); line.classList.remove("near"); marks.forEach((m) => m.classList.remove("hover")); },
      onkeydown: (ev) => {
        const i = marks.indexOf(document.activeElement);
        if (i < 0) return;
        const j = ev.key === "ArrowLeft" ? i - 1 : ev.key === "ArrowRight" ? i + 1 : ev.key === "Home" ? 0 : ev.key === "End" ? marks.length - 1 : -2;
        if (j === -2 || !marks[j]) return;
        ev.preventDefault();
        marks[i].tabIndex = -1; marks[j].tabIndex = 0; marks[j].focus();
      } }, ticks, marks);

    const prev = sel > 0 ? ms[sel - 1] : sel < 0 ? ms[ms.length - 1] : null;
    const next = sel >= 0 && sel < ms.length - 1 ? ms[sel + 1] : null;
    const stepBtn = (e, label, text) => el("button", { type: "button", class: "chip tl-step", "aria-label": label, disabled: !e,
      onclick: () => open(e, '[aria-label="' + label + '"]:not([disabled])') }, text);
    const current = sel >= 0
      ? el("p", { class: "tl-pick" }, el("span", { class: "event-date" }, S.formatDate(ms[sel].date)), " ", ms[sel].title)
      : el("p", { class: "tl-pick muted" }, status);
    /* Hovering a symbol shows its title where the picked one would be. */
    function preview(e) {
      const shown = e || (sel >= 0 ? ms[sel] : null);
      if (shown) fill(current, el("span", { class: "event-date" }, S.formatDate(shown.date)), " ", shown.title);
      else fill(current, status);
      current.classList.toggle("muted", !shown);
    }
    return el("section", { class: "tl-overview", "aria-label": "Milestones by date" },
      line,
      el("p", { class: "tl-key", "aria-hidden": "true" },
        el("span", { class: "tl-sym circle" }), " Congress ", el("span", { class: "tl-sym square" }), " White House and agencies ",
        el("span", { class: "tl-sym diamond" }), " Courts"),
      el("div", { class: "tl-caption" }, stepBtn(prev, "Earlier milestone", "‹"), current, stepBtn(next, "Later milestone", "›")),
      month || sel >= 0 ? el("p", { class: "tl-status-row" }, el("span", { class: "tl-status", role: "status" }, status),
        el("button", { type: "button", class: "chip tl-all", onclick: () => { tlRefocus = ".tl-mark[tabindex=\"0\"]"; location.hash = "#/timeline"; } }, "All events"))
        : el("span", { class: "sr-only", role: "status" }, status));
  }

  /* ---------- people ---------- */

  const SECTORS = {
    congress: "Congress", white_house: "White House", agency: "Agencies", court: "Courts", industry: "Industry",
    trade_association: "Trade associations", think_tank: "Think tanks", environmental_group: "Environmental groups",
    labor: "Labor", state_local: "States and localities", academic: "Academics", media: "Reporters",
    former: "Former officials"
  };
  let pplSide = "inside";
  let pplStance = "all";
  let pplSector = "all";
  const PEOPLE_PAGE = 8;
  let pplLimit = PEOPLE_PAGE;

  /* "2026-01-28: Chaired the hearing" -> "January 28, 2026: Chaired the hearing" */

  function renderPeople() {
    const all = D.people;
    const inside = all.filter((p) => p.inside_government);
    const outside = all.filter((p) => !p.inside_government);
    const pool = pplSide === "inside" ? inside : outside;
    const list = pool.filter((p) => (pplStance === "all" || p.stance === pplStance) && (pplSector === "all" || sectorKey(p) === pplSector));
    const stanceCounts = {};
    pool.filter((p) => pplSector === "all" || sectorKey(p) === pplSector)
      .forEach((p) => { stanceCounts[p.stance] = (stanceCounts[p.stance] || 0) + 1; });
    const filters = el("div", { class: "filters", role: "group", "aria-label": "Group and position" },
      chip("In government", pplSide === "inside", () => { pplSide = "inside"; pplStance = "all"; pplSector = "all"; pplLimit = PEOPLE_PAGE; route(); }, inside.length),
      chip("Outside government", pplSide === "outside", () => { pplSide = "outside"; pplStance = "all"; pplSector = "all"; pplLimit = PEOPLE_PAGE; route(); }, outside.length),
      el("span", { class: "filter-gap" }),
      chip("All positions", pplStance === "all", () => { pplStance = "all"; pplLimit = PEOPLE_PAGE; route(); }),
      ["supports", "mixed", "opposes", "neutral"].filter((k) => stanceCounts[k]).map((k) =>
        chip(STANCE[k], pplStance === k, () => { pplStance = k; pplLimit = PEOPLE_PAGE; route(); }, stanceCounts[k])),
      /* Set only by a Positions sector-table link; one chip shows it and clears it. */
      pplSector !== "all" ? chip(SECTORS[pplSector] + " only", true, () => { pplSector = "all"; pplLimit = PEOPLE_PAGE; route(); }) : null,
      briefChip());
    const groups = {};
    list.slice(0, pplLimit).forEach((p) => {
      (groups[sectorKey(p)] = groups[sectorKey(p)] || []).push(p);
    });
    const order = Object.keys(SECTORS).filter((k) => groups[k]);
    const body = order.map((k) => el("section", { class: "block" },
      el("h2", null, SECTORS[k]),
      el("div", { class: "people" + (brief ? " brief" : "") }, groups[k].map((p) => el("article", { class: "person", id: "person-" + p.id },
        el("h3", null, p.name, p.party ? el("span", { class: "party" }, " (" + p.party + ")") : null),
        el("p", { class: "role" }, [p.role, p.affiliation].filter(Boolean).join(", ")),
        el("p", { class: "person-stance" }, p.stance !== "neutral" ? stanceTag(p.stance)
          : el("span", { class: "muted" }, p.general_stance === "supports" ? "Supports permitting reform; no statement on this bill found" : "No clear public position found")),
        p.quote && p.quote.text ? el("figure", { class: "quote small" },
          el("blockquote", null, p.quote.text),
          // More sits where the clamped quote ends, on its date line; the sources it reveals follow.
          el("figcaption", null, safeUrl(p.quote.source_url) ? ext(p.quote.source_url, p.quote.date ? S.formatDate(p.quote.date) : "Source") : null, moreButton())) : null,
        p.social && (safeUrl(p.social.x) || safeUrl(p.social.bluesky)) ? el("p", { class: "social" },
          safeUrl(p.social.x) ? ext(p.social.x, "X") : null,
          safeUrl(p.social.x) && safeUrl(p.social.bluesky) ? " · " : null,
          safeUrl(p.social.bluesky) ? ext(p.social.bluesky, "Bluesky") : null) : null,
        sourceList(p.sources),
        p.quote && p.quote.text ? null : el("p", { class: "person-more" }, moreButton()))))));
    return [
      el("div", { class: "lede" }, el("h1", null, "People and groups"), el("p", { class: "facts", role: "status" }, "Showing " + Math.min(pplLimit, list.length) + " of " + list.length + " people · " + S.formatDate(D.meta.as_of))),
      filters,
      list.length ? body : el("p", { class: "empty" }, "No entries match."),
      list.length > pplLimit ? el("button", { type: "button", class: "chip show-rest", onclick: () => {
        const next = list[pplLimit].id; pplLimit += PEOPLE_PAGE; route();
        const node = document.getElementById("person-" + next); node.tabIndex = -1; node.focus();
      } }, "Show " + Math.min(PEOPLE_PAGE, list.length - pplLimit) + " more people") : null];
  }

  /* ---------- media ---------- */

  const MEDIA_TYPES = [
    ["all", "All", null],
    ["gov", "Government", ["gov_press_release", "gov_document", "court_filing"]],
    ["news", "News", ["news"]],
    ["commentary", "Commentary", ["analysis", "org_statement"]],
    ["x", "X", ["social_x"]],
    ["bluesky", "Bluesky", ["social_bluesky"]],
    ["reddit", "Reddit", ["reddit"]],
    ["av", "Video and audio", ["youtube", "podcast", "conference"]]
  ];
  let mediaType = "all";
  let mediaStance = "all";
  let mediaTopic = "all";
  let mediaVisual = false;
  let mediaClaims = false;
  let mediaText = "";
  const MEDIA_PAGE = 8;
  let mediaMore = false;
  let mediaLimit = MEDIA_PAGE;

  function mediaGroup(type) {
    const g = MEDIA_TYPES.find((t) => t[2] && t[2].indexOf(type) >= 0);
    return g ? g[0] : "news";
  }

  function mediaList() {
    const needle = mediaText.trim().toLowerCase();
    return D.media.filter((it) =>
      (mediaType === "all" || mediaGroup(it.type) === mediaType) &&
      (mediaStance === "all" || it.stance === mediaStance) &&
      (mediaTopic === "all" || (it.topics || []).indexOf(mediaTopic) >= 0) &&
      (!mediaVisual || (it.visuals && it.visuals.length)) &&
      (!mediaClaims || (it.claims && it.claims.length)) &&
      (!needle || (it.title + " " + it.outlet + " " + (it.summary || "") + " " + (it.author || "")).toLowerCase().indexOf(needle) >= 0))
      .sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : 0));
  }

  function mediaItems(list) {
    if (!list.length) return el("p", { class: "empty" }, "No items match.");
    return el("ul", { class: "media-list" + (brief ? " brief" : "") + (mediaClaims ? " claims-on" : "") }, list.map((it) => {
      const g = MEDIA_TYPES.find((t) => t[0] === mediaGroup(it.type));
      return el("li", { class: "media-item" },
        el("h2", null, ext(it.url, it.title)),
        /* One meta line: source, date, type, position, and More when there is more to show. */
        el("p", { class: "feed-meta media-meta" }, it.outlet + " · " + shortDate(it.date) + ", " + it.date.slice(0, 4) + " · " + g[1],
          it.stance && STANCE[it.stance] ? [" · ", stanceTag(it.stance)] : null,
          it.lk ? [" · ", el("span", { class: "unchecked" }, LINK_NOTE[it.lk])] : null,
          moreButton()),
        /* The summary and the source's own words read as one block; the quote is marked by its quotation marks and speaker. */
        it.summary || (it.quote && it.quote.text) ? el("p", { class: "lead" }, it.summary || null,
          it.quote && it.quote.text ? [it.summary ? " " : null, el("q", { class: "inline-quote" }, it.quote.text), it.quote.speaker ? " (" + it.quote.speaker + ")" : null] : null) : null,
        it.visuals && it.visuals.length ? el("ul", { class: "visuals" }, it.visuals.map((v) => el("li", null,
          el("strong", null, "Cheat sheet: " + v.title + ". "), v.text + " ", ext(v.url, "View image")))) : null,
        it.secs && it.secs.length ? secRefs(it.secs) : null,
        it.claims && it.claims.length ? claimChecks(it.claims) : null,
        null);
    }));
  }

  /* The sections of the Senate-passed text an item discusses, each linked to where the site
     shows it; with More open, the item's own words about each (data/section_refs.json). */
  function secRefs(list) {
    return el("div", { class: "secs" },
      el("p", null, "Sections: ", list.map((x, i) => [i ? ", " : null,
        el("a", { href: x.href, title: x.h }, (i ? "" : "Sec. ") + x.n)])),
      el("ul", { class: "sec-quotes" }, list.map((x) => el("li", null,
        el("a", { href: x.href }, "Sec. " + x.n), " " + x.h, x.q ? [": ", el("q", null, x.q)] : null))));
  }

  /* Commentary and statements, folded by the item's position on the bill. */
  const COMMENTARY_GROUPS = [["Supports the bill", ["supports"]], ["Opposes the bill", ["opposes"]],
    ["Mixed", ["mixed"]], ["Explains, takes no side", ["neutral", "reporting"]]];

  function commentaryGroups(list) {
    if (!list.length) return el("p", { class: "empty" }, "No items match.");
    /* A position is on this bill only once its text was public; earlier pieces are on permitting reform in general. */
    const after = list.filter((it) => it.date >= D.meta.released);
    const before = list.filter((it) => it.date < D.meta.released);
    const fold = (label, items) => items.length ? el("details", { class: "section-fold media-fold" },
      el("summary", null, label, el("span", { class: "chip-count" }, items.length)), mediaItems(items)) : null;
    return el("div", { class: "rows media-groups" },
      COMMENTARY_GROUPS.map(([label, keys]) => fold(label, after.filter((it) => keys.indexOf(it.stance) >= 0))),
      fold("Before the text was public (" + S.formatDate(D.meta.released) + ")", before));
  }

  /* Claims an item makes about the bill, each with the passages of the Senate-passed text to read
     against it. The site points at the text; it does not say whether the claim holds (data/claims.json). */
  function claimChecks(list) {
    return el("div", { class: "claims" },
      el("p", { class: "claims-note" }, "Where to check " + (list.length > 1 ? "these claims" : "this claim") + " in the passed text."),
      list.map((c) => el("div", { class: "claim" },
        el("p", null, el("strong", null, c.about + ": "), el("q", null, c.quote), " (" + c.speaker + ")"),
        el("ul", null, c.review.map((r) => el("li", null,
          el("a", { href: r.href }, "Sec. " + r.n + r.at), ", " + r.h + " (", ext(r.pdf, "p. " + r.c[0] + ", line " + r.c[1]), "): ",
          el("q", null, r.t), r.look ? " Check " + r.look + "." : null))))));
  }

  /* A More that would reveal nothing is hidden once the list is laid out, and measured again when the width changes (Codex, PR 17). */
  function pruneMore(host) {
    host.querySelectorAll(".media-item:not(.open), .person:not(.open), .event:not(.open)").forEach((li) => {
      const b = li.querySelector(":scope > * .more-toggle, :scope > .more-toggle");
      if (!b) return;
      const lead = li.querySelector(":scope > .lead");
      const hidden = li.querySelector(":scope > .visuals, :scope > .claims, :scope > .secs > .sec-quotes, :scope > .quote, :scope > .actions, :scope > .social, :scope > .sources");
      // The title and the role clamp too (styles.css), so a cut one also needs its More.
      const cut = [lead, li.querySelector(":scope > h2"), li.querySelector(":scope > .role")].some((e) => e && e.scrollHeight > e.clientHeight + 1);
      b.hidden = !hidden && !cut;
    });
  }

  function renderMedia() {
    const counts = { all: D.media.length };
    D.media.forEach((it) => { const g = mediaGroup(it.type); counts[g] = (counts[g] || 0) + 1; });
    const listHost = el("div", { id: "media-host" });
    const countHost = el("p", { class: "facts", role: "status" });
    const refresh = () => {
      const list = mediaList();
      if (mediaType === "commentary" && mediaStance === "all") {
        fill(listHost, commentaryGroups(list));
        pruneMore(listHost);
        listHost.querySelectorAll("details.media-fold").forEach((d) => d.addEventListener("toggle", () => pruneMore(d)));
        countHost.textContent = list.length + " matching items, grouped by position (" + D.media.length + " total)";
        return;
      }
      const rest = Math.max(0, list.length - mediaLimit);
      fill(listHost, mediaItems(rest > 0 ? list.slice(0, mediaLimit) : list),
        rest > 0 ? el("button", { type: "button", class: "chip show-rest", onclick: () => {
          const next = mediaLimit; mediaLimit += MEDIA_PAGE; refresh();
          const node = listHost.querySelectorAll(".media-item")[next]; node.tabIndex = -1; node.focus();
        } }, "Show " + Math.min(MEDIA_PAGE, rest) + " more items") : null);
      pruneMore(listHost);
      countHost.textContent = "Showing " + Math.min(mediaLimit, list.length) + " of " + list.length + " matching items (" + D.media.length + " total)";
    };
    const visualCount = D.media.filter((it) => it.visuals && it.visuals.length).length;
    const claimCount = D.media.filter((it) => it.claims && it.claims.length).length;
    const typeChips = el("div", { class: "filters", role: "group", "aria-label": "Source type" },
      MEDIA_TYPES.filter((t) => counts[t[0]]).map((t) => chip(t[1], mediaType === t[0], () => { mediaType = t[0]; mediaLimit = MEDIA_PAGE; route(); }, counts[t[0]])),
      visualCount ? [el("span", { class: "filter-gap" }),
        chip("Cheat sheets", mediaVisual, () => { mediaVisual = !mediaVisual; mediaLimit = MEDIA_PAGE; route(); }, visualCount)] : null,
      claimCount ? [el("span", { class: "filter-gap" }),
        chip("Claims to check", mediaClaims, () => { mediaClaims = !mediaClaims; mediaLimit = MEDIA_PAGE; route(); }, claimCount)] : null,
      briefChip());
    const wordFilter = el("div", { class: "word-filter" },
      el("label", { class: "sr-only", "for": "media-filter" }, "Filter by word"),
      el("input", { id: "media-filter", type: "search", class: "inline-filter", placeholder: "Filter by word", value: mediaText,
        oninput: (ev) => { mediaText = ev.target.value; mediaLimit = MEDIA_PAGE; refresh(); } }));
    const stanceChips = el("div", { class: "filters", role: "group", "aria-label": "Position" },
      chip("All positions", mediaStance === "all", () => { mediaStance = "all"; mediaLimit = MEDIA_PAGE; route(); }),
      ["supports", "mixed", "opposes", "reporting", "neutral"].filter((k) => D.media.some((it) => it.stance === k)).map((k) =>
        chip(STANCE[k], mediaStance === k, () => { mediaStance = k; mediaLimit = MEDIA_PAGE; route(); })));
    const topicCounts = {};
    D.media.forEach((it) => (it.topics || []).forEach((t) => { topicCounts[t] = (topicCounts[t] || 0) + 1; }));
    const topicChips = el("div", { class: "filters", role: "group", "aria-label": "Topic" },
      chip("All topics", mediaTopic === "all", () => { mediaTopic = "all"; mediaLimit = MEDIA_PAGE; route(); }),
      Object.keys(D.topics).filter((t) => topicCounts[t]).map((t) =>
        chip(D.topics[t], mediaTopic === t, () => { mediaTopic = t; mediaLimit = MEDIA_PAGE; route(); }, topicCounts[t])));
    refresh();
    const active = mediaVisual + mediaClaims + (mediaStance !== "all") + (mediaTopic !== "all") + !brief;
    /* Search, a Filters toggle and the source-type chips stay pinned while the list scrolls. */
    const panel = el("div", { class: "filter-panel", hidden: !(mediaMore || active) }, stanceChips, topicChips);
    const toggle = el("button", { type: "button", class: "chip filter-toggle", "aria-expanded": panel.hidden ? "false" : "true", onclick: (ev) => {
      panel.hidden = !panel.hidden; mediaMore = !panel.hidden; ev.currentTarget.setAttribute("aria-expanded", panel.hidden ? "false" : "true");
    } }, active ? "Filters (" + active + ")" : "Filters");
    return [el("div", { class: "lede" }, el("h1", null, "Coverage"), countHost),
      el("div", { class: "filter-bar" }, el("div", { class: "filter-line" }, wordFilter, toggle), typeChips, panel), listHost];
  }

  /* ---------- positions ---------- */

  const POSITION_SIDES = [["supports", "For"], ["opposes", "Against"], ["mixed", "Mixed"]];
  const VOICES_SHOWN = 4;
  const LETTERS_SHOWN = 6;

  function plural(n, one, many) {
    return n + " " + (n === 1 ? one : many);
  }

  function datedShort(iso) {
    return shortDate(iso) + ", " + iso.slice(0, 4);
  }

  /* A row that opens in place: a button in the heading toggles .open on the row. */
  function openRow(cls, id, head, body) {
    return el("article", { class: "pos-row " + cls, id: id },
      el("h3", null, el("button", { type: "button", class: "event-toggle", "aria-expanded": "false", "aria-controls": id + "-body", onclick: (ev) => {
        const open = ev.currentTarget.closest(".pos-row").classList.toggle("open");
        ev.currentTarget.setAttribute("aria-expanded", open ? "true" : "false");
      } }, head)),
      el("div", { class: "pos-body", id: id + "-body" }, body));
  }

  function letterRow(it) {
    const l = it.letter;
    const shown = l.signers_sample ? l.signers_sample.length : 0;
    const signers = shown ? l.signers_sample.join(", ") +
      (l.at_least ? " and others" : l.signer_count > shown ? " and " + num(l.signer_count - shown) + " others" : "") : null;
    const countLabel = l.signer_count ? (l.at_least ? num(l.signer_count) + "+ signers" : l.signer_count === 1 ? "1 signer" : num(l.signer_count) + " signers") : it.outlet;
    const head = el("span", { class: "event-head" },
      el("span", { class: "event-date" }, datedShort(it.date)), " ", stanceTag(it.stance), " ",
      el("span", { class: "pos-count" }, countLabel), " ",
      el("span", { class: "event-title" }, it.title));
    return openRow("pos-letter", "letter-" + it.id, head, [
      el("p", null, el("strong", null, "To: "), l.to),
      el("p", null, el("strong", null, "Asks: "), l.ask),
      signers ? el("p", null, el("strong", null, "Signers include: "), signers) : null,
      it.quote && it.quote.text ? el("figure", { class: "quote small" },
        el("blockquote", null, it.quote.text),
        it.quote.speaker ? el("figcaption", null, it.quote.speaker) : null) : null,
      el("p", { class: "sources" }, "Source: ", ext(it.url, it.outlet),
        it.lk ? el("span", { class: "unchecked" }, " (" + LINK_NOTE[it.lk] + ")") : null)]);
  }

  /* Media items with a stance and a quote on any of the issue's topics, newest first, one per link.
     Only items dated on or after the bill text's release count: earlier statements were about prior bills or reform in general. */
  function issueVoices(issue) {
    const seen = new Set();
    return D.media
      .filter((it) => it.date >= D.meta.released && POSITION_SIDES.some((s) => s[0] === it.stance) && it.quote && it.quote.text &&
        (it.topics || []).some((t) => issue.topics.indexOf(t) >= 0))
      .sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : 0))
      .filter((it) => { if (seen.has(it.url)) return false; seen.add(it.url); return true; });
  }

  function voiceItem(it, hidden) {
    const who = (it.quote && it.quote.speaker) || it.author || it.outlet;
    return el("li", { class: "voice", hidden: hidden },
      el("p", { class: "voice-who" }, who === it.outlet
        ? [el("strong", null, ext(it.url, who)), ", " + datedShort(it.date)]
        : [el("strong", null, who), " · ", ext(it.url, it.outlet), ", " + datedShort(it.date)]),
      el("blockquote", { class: "voice-quote" }, it.quote.text));
  }

  function voiceList(label, list) {
    if (!list.length) return null;
    const items = list.map((it, i) => voiceItem(it, i >= VOICES_SHOWN));
    const rest = list.length - VOICES_SHOWN;
    return el("div", { class: "voices" },
      el("h4", null, label, el("span", { class: "chip-count" }, list.length)),
      el("ul", null, items),
      rest > 0 ? el("button", { type: "button", class: "chip show-rest", onclick: (ev) => {
        items.forEach((n) => { n.hidden = false; });
        ev.currentTarget.remove();
        items[VOICES_SHOWN].tabIndex = -1;
        items[VOICES_SHOWN].focus();
      } }, "Show " + rest + " more") : null);
  }

  function issueRow(issue) {
    const voices = issueVoices(issue);
    const by = {};
    POSITION_SIDES.forEach((s) => { by[s[0]] = voices.filter((it) => it.stance === s[0]); });
    const h = issue.headline ? D.overview.headlines.find((x) => x.id === issue.headline) : null;
    const sections = issue.sections || (h ? h.sections : []);
    const head = el("span", { class: "event-head" },
      el("span", { class: "event-title" }, issue.title),
      el("span", { class: "pos-tally" }, by.supports.length + " for · " + by.opposes.length + " against · " + by.mixed.length + " mixed"));
    return openRow("pos-issue", "issue-" + issue.id, head, [
      h ? el("p", null, citedText(h)) : null,
      sections.length ? el("p", { class: "where" }, secLinks(sections), readingsLinks(sections)) : null,
      issue.link ? el("p", { class: "sec-links" }, el("a", { href: issue.link }, "Related changes in Communities")) : null,
      POSITION_SIDES.map((s) => voiceList(s[1], by[s[0]])),
      voices.length ? null : el("p", { class: "empty" }, "No quoted voices on this issue yet.")]);
  }

  /* Disputed readings: the bill's words first, then each side's reading in its
     own words. Readings come from takes.js, loaded when the section renders. */
  const DISPUTE_SIDES = [["against", "Critics"], ["for", "Supporters"]];

  function disputeReading(T, t) {
    return el("li", { class: "voice dispute-reading" },
      el("p", { class: "dispute-who" }, el("strong", null, t.who)),
      el("p", { class: "dispute-meta" }, el("span", { class: "stance stance-" + t.stance }, T.stances[t.stance]), " · " + T.sides[t.side] + " · ", ext(t.url, t.outlet), ", " + datedShort(t.date)),
      el("blockquote", { class: "voice-quote dispute-quote" }, t.quote));
  }

  function disputeRow(T, issue, d) {
    // Tally by each reading's own stance: a "concerns" take sits in the critics column but is not
    // counted as opposition (Codex, PR 8: NRDC's concern read as "against").
    const stanceOf = (id) => (T.takes.find((t) => t.id === id) || {}).stance;
    const against = (d.readings.against || []).map(stanceOf);
    const opp = against.filter((x) => x === "opposes").length;
    const con = against.filter((x) => x === "concerns").length;
    const head = el("span", { class: "event-head" },
      el("span", { class: "event-title" }, d.question),
      el("span", { class: "pos-tally" },
        el("span", { class: "stance-opposes" }, opp + " against"),
        con ? [" · ", el("span", { class: "stance-concerns" }, con + " concerned")] : null,
        " · ", el("span", { class: "stance-supports" }, (d.readings.for || []).length + " for")));
    return openRow("pos-dispute", "dispute-" + issue.id + "-" + d.id, head, [
      d.passages.length
        ? el("div", { class: "dispute-text" }, el("h4", null, "The bill says"),
          d.passages.map((p) => el("figure", { class: "quote small" },
            el("blockquote", null, p.text),
            el("figcaption", null, "Sec. " + p.section, p.c ? [" · ", claimCite(p.section, p.c)] : null))))
        : el("p", { class: "muted" }, d.note),
      el("div", { class: "dispute-sides" }, DISPUTE_SIDES.map((s) => {
        const list = (d.readings[s[0]] || []).map((id) => T.takes.find((t) => t.id === id)).filter(Boolean);
        return el("div", { class: "voices dispute-side side-" + s[0] },
          el("h4", null, s[1] + " (" + list.length + ")"),
          list.length ? el("ul", null, list.map((t) => disputeReading(T, t))) : el("p", { class: "empty" }, "None found yet."));
      }))]);
  }

  function disputesBlock() {
    const issues = ((D.positions && D.positions.issues) || []).filter((i) => i.disputes && i.disputes.length);
    if (!issues.length) return null;
    /* One folded row per issue, then four questions and a chip for the rest, as with the voices below:
       the 375px budget held two issues open but not four (2026-10-26). The folded heads need only core data,
       so they draw at once and the readings fill each body when they arrive; nothing on screen moves (2026-11-18). */
    const bodies = issues.map(() => el("div", null, loading("Loading readings")));
    const list = el("div", { class: "pos-list" }, issues.map((i, k) => openRow("dispute-group", "disputes-" + i.id,
      el("span", { class: "event-head" },
        el("span", { class: "event-title" }, i.title),
        el("span", { class: "pos-tally" }, plural(i.disputes.length, "disputed question", "disputed questions"))),
      [bodies[k]])));
    ensureTakes().then((T) => issues.forEach((i, k) => {
      const rows = i.disputes.map((d, n) => {
        const row = disputeRow(T, i, d);
        row.hidden = n >= VOICES_SHOWN;
        return row;
      });
      const rest = rows.length - VOICES_SHOWN;
      fill(bodies[k], [el("div", { class: "pos-list" }, rows),
        rest > 0 ? el("button", { type: "button", class: "chip show-rest", onclick: (ev) => {
          rows.forEach((r) => { r.hidden = false; });
          ev.currentTarget.remove();
          rows[VOICES_SHOWN].querySelector(".event-toggle").focus();
        } }, "Show " + rest + " more questions") : null]);
    })).catch((err) => bodies.forEach((b) => fill(b, failure(err, "The outside readings"))));
    return el("section", { class: "block", "aria-labelledby": "h-disputes" },
      el("h2", { id: "h-disputes" }, "Contested provisions"),
      el("p", { class: "facts" }, "The bill's words, then how each side reads them."),
      list);
  }


  /* ---------- Senate votes and published estimates ---------- */

  const PARTY = { R: "Republicans", D: "Democrats", I: "Independents" };
  const CAST = [["Yea", "Yea"], ["Nay", "Nay"], ["Not Voting", "Not voting"]];

  /* One roll call: the tally and threshold, the party split, then every name under the vote cast. */
  function voteRow(rc) {
    const head = el("span", { class: "event-head" },
      el("span", { class: "event-date" }, datedShort(rc.date)), " ",
      el("span", { class: "pos-count" }, rc.yeas + " to " + rc.nays), " ",
      el("span", { class: "event-title" }, rc.question));
    return openRow("pos-vote", "vote-" + rc.number, head, [
      el("p", null, rc.yeas + " yea, " + rc.nays + " nay, " + rc.not_voting + " not voting. Needed: " + rc.required_text + ". ",
        ext(rc.url, "Senate roll call " + rc.number)),
      el("p", { class: "facts" }, "The Senate's wording: " + rc.official_question + ". Result: " + rc.result + "."),
      CAST.map((c) => {
        const names = rc.members.filter((m) => m[3] === c[0]);
        return names.length ? el("div", { class: "vote-names" }, el("h4", null, c[1] + " (" + names.length + ")"),
          el("p", null, names.map((m) => m[0] + " (" + m[1] + "-" + m[2] + ")").join(", "))) : null;
      })]);
  }

  /* What senators said about one roll call, in its own row so the vote's name lists stay one tap away. */
  function saidRow(rc) {
    if (!(rc.said || []).length) return null;
    const head = el("span", { class: "event-head" },
      el("span", { class: "pos-count" }, String(rc.said.length)), " ",
      el("span", { class: "event-title" }, "What senators said about vote " + rc.number),
      el("span", { class: "pos-tally" }, CAST.map((c) => [c[1].toLowerCase(), rc.said.filter((st) => st.vote === c[0]).length]).filter((x) => x[1]).map((x) => x[1] + " voted " + x[0]).join(", ")));
    return openRow("pos-house", "said-" + rc.number, head,
      el("ul", { class: "house-list" }, rc.said.slice().sort((a, b) => CAST.findIndex((c) => c[0] === a.vote) - CAST.findIndex((c) => c[0] === b.vote)).map((st) => el("li", { class: "voice" },
        el("p", { class: "voice-who" }, el("strong", null, st.name), " (" + st.party + "-" + st.state + ") · voted " + (CAST.filter((c) => c[0] === st.vote)[0] || ["", st.vote])[1].toLowerCase() + " · " + shortDate(st.date) + " · ",
          st.basis === "reported" ? "as reported by " + st.speaker + ", " : null, ext(st.url, st.outlet)),
        el("blockquote", { class: "voice-quote" }, st.quote)))));
  }

  /* Senators the People page holds a stated position for, beside how each voted. A stated position and a
     procedural vote are separate facts, so they sit in separate columns and nothing is inferred from either. */
  function statedRow(v) {
    const people = {};
    D.people.forEach((p) => { people[p.id] = p; });
    const cast = v.roll_calls.map((rc) => {
      const by = {};
      rc.members.forEach((m) => { by[m[0] + "|" + m[2]] = m[3]; });
      return by;
    });
    const held = v.roll_calls[0].members.filter((m) => m[4] && people[m[4]]);
    if (!held.length) return null;
    const head = el("span", { class: "event-head" },
      el("span", { class: "event-title" }, "Senators with a stated position, and what they said"),
      el("span", { class: "pos-tally" }, held.length + " senators, with each one's vote on " + plural(v.roll_calls.length, "question", "questions")));
    return openRow("pos-stated", "votes-stated", head, [
      el("p", { class: "facts" }, "Stated positions are the ones on the ", el("a", { href: "#/people" }, "People"), " page. Some were stated before the " +
        (D.amend_index ? S.formatDate(D.amend_index.date) + " " : "") + "substitute."),
      el("div", { class: "table-wrap" }, el("table", { class: "tally vote-stated" },
        el("thead", null, el("tr", null, el("th", { scope: "col" }, "Senator"), el("th", { scope: "col" }, "Stated position"),
          v.roll_calls.map((rc) => el("th", { scope: "col" }, "Vote " + rc.number + ", " + shortDate(rc.date))))),
        el("tbody", null, held.map((m) => el("tr", null,
          el("th", { scope: "row" }, people[m[4]].name + " (" + m[1] + "-" + m[2] + ")"),
          el("td", null, STANCE[people[m[4]].stance] || "No position stated"),
          cast.map((by) => el("td", null, (CAST.filter((c) => c[0] === by[m[0] + "|" + m[2]])[0] || ["", "No record"])[1]))))))),
      el("ul", { class: "house-list" }, held.filter((m) => people[m[4]].quote).map((m) => {
        const p = people[m[4]];
        return el("li", { class: "voice" },
          el("p", { class: "voice-who" }, el("strong", null, p.name), " (" + m[1] + "-" + m[2] + ") · " + (STANCE[p.stance] || "").toLowerCase() + (p.quote.date ? " · " + shortDate(p.quote.date) : "") + " · ", ext(p.quote.source_url, "Source")),
          el("blockquote", { class: "voice-quote" }, p.quote.text));
      }))]);
  }

  /* ---------- House: what members have said about the vote ---------- */

  const seat = (m) => m.party + "-" + m.state + (m.district === "AL" ? "" : "-" + m.district);

  /* One member: the sentence the row rests on, who said it and where. A reported row quotes the outlet, and says so. */
  function houseMember(m, says) {
    return el("li", { class: "voice", id: "house-" + m.id },
      el("p", { class: "voice-who" }, el("strong", null, m.name), " (" + seat(m) + ") · " + (says && says[m.says] ? says[m.says].toLowerCase() + " · " : "") + shortDate(m.date) + " · ",
        m.basis === "reported" ? "as reported by " + m.speaker + ", " : m.basis === "signed" ? "with other members, " : null, ext(m.url, m.outlet)),
      el("blockquote", { class: "voice-quote" }, m.quote),
      m.condition ? el("p", { class: "facts" }, "What they ask for: “" + m.condition + "”") : null);
  }

  function houseGroup(g, says) {
    return el("li", { class: "voice", id: "house-" + g.id },
      el("p", { class: "voice-who" }, el("strong", null, g.name), " · " + says[g.says] + (g.key_vote ? " · scores the vote" : "") + " · " + shortDate(g.date) + " · ", g.speaker ? "as reported by " : null, ext(g.url, g.outlet || "Source")),
      el("blockquote", { class: "voice-quote" }, g.quote));
  }

  /* The House block: a count by answer and party, the members under each answer, what the Rules Committee has
     posted, groups asking for a yes or a no, and counts other sites publish. A member with no row has said nothing
     this page holds; nothing is filled in from party, caucus or an earlier vote. */
  function houseBlock(h) {
    const says = {};
    h.says.forEach((s) => { says[s[0]] = s[1]; });
    const used = h.summary.filter((g) => g[3]);
    const said = h.voting - h.silent;
    /* Four groups. Support and Oppose each hold a stated vote and plain speech for or against; every row keeps its exact answer as a tag. */
    const rows = used.map((g) => {
      const list = h.members.filter((m) => g[5].indexOf(m.says) >= 0);
      const stated = g[5].length > 1 ? g[5].map((k) => [k, list.filter((m) => m.says === k).length]).filter((x) => x[1]).map((x) => x[1] + " " + says[x[0]].toLowerCase()).join(", ") : "";
      const head = el("span", { class: "event-head" },
        el("span", { class: "pos-count" }, String(list.length)), " ",
        el("span", { class: "event-title" }, g[2]),
        el("span", { class: "pos-tally" }, stated));
      return openRow("pos-house", "house-" + g[0], head, el("ul", { class: "house-list" }, list.map((m) => houseMember(m, says))));
    });
    const silentList = h.silent_members || [];
    const states = [...new Set(silentList.map((m) => m[2]))];
    const silent = silentList.length ? openRow("pos-house", "house-silent", el("span", { class: "event-head" },
      el("span", { class: "pos-count" }, String(silentList.length)), " ",
      el("span", { class: "event-title" }, "Nothing on record"),
      el("span", { class: "pos-tally" }, "No statement found")),
      el("ul", { class: "plain-list silent-list" }, states.map((st) => el("li", null, el("strong", null, st + ": "),
        silentList.filter((m) => m[2] === st).map((m) => m[0] + " (" + m[1] + (m[3] === "AL" ? "" : "-" + m[3]) + ")").join(", "))))) : null;
    const r = h.rules;
    const rules = r ? openRow("pos-house", "house-rules", el("span", { class: "event-head" },
      el("span", { class: "pos-count" }, String(r.amendments.length)), " ",
      el("span", { class: "event-title" }, "Amendments sent to the Rules Committee"),
      el("span", { class: "pos-tally" }, "The committee decides which, if any, get a vote")), [
      el("p", null, r.text + " ", ext(r.url, r.label)),
      el("ul", { class: "house-list" }, r.amendments.map((a) => el("li", { class: "voice" },
        el("p", { class: "voice-who" }, el("strong", null, "No. " + a.n + ", " + a.sponsors), " (" + a.party + ")"),
        el("blockquote", { class: "voice-quote" }, a.summary))))]) : null;
    const groups = (h.groups || []).length ? openRow("pos-house", "house-groups", el("span", { class: "event-head" },
      el("span", { class: "pos-count" }, String(h.groups.length)), " ",
      el("span", { class: "event-title" }, "Caucuses and groups on the House vote"),
      el("span", { class: "pos-tally" }, h.summary.map((s) => [s[1], h.groups.filter((g) => s[5].indexOf(g.says) >= 0).length]).filter((x) => x[1]).map((x) => x[1] + " " + x[0].toLowerCase()).join(", "))),
      el("ul", { class: "house-list" }, h.groups.map((g) => houseGroup(g, says)))) : null;
    /* Outside whip counts answered "how will the House vote"; once the roll call exists they are history, kept in llms-full.txt. */
    const counts = (h.counts || []).length && !((D.votes || {}).house_roll_calls || []).length ? openRow("pos-house", "house-counts", el("span", { class: "event-head" },
      el("span", { class: "pos-count" }, String(h.counts.length)), " ",
      el("span", { class: "event-title" }, "Counts published elsewhere"),
      el("span", { class: "pos-tally" }, "Who runs each one and what it counts")), [
      el("ul", { class: "house-list" }, h.counts.map((c) => el("li", { class: "voice", id: "house-" + c.id },
        el("p", { class: "voice-who" }, ext(c.url, c.title), " · " + c.publisher + ", " + c.about + " · read " + shortDate(c.read)),
        el("p", null, c.text),
        el("blockquote", { class: "voice-quote" }, c.quote))))]) : null;
    return el("section", { class: "block", "aria-labelledby": "h-house" },
      el("h2", { id: "h-house" }, "House: what members said before the vote"),
      el("p", { class: "facts", role: "status" }, said + " of " + h.voting + " voting members had a statement on record; " + h.vote_stated + " said how they would vote. " + h.note),
      el("div", { class: "pos-list" }, rows, silent, rules, groups, counts));
  }

  /* ---------- House roll calls: who voted how, and what each said ---------- */

  const HCAST = [["Yea", "Yea"], ["Nay", "Nay"], ["Present", "Present"], ["Not Voting", "Not voting"]];
  const hseat = (m) => m[2] + "-" + m[3] + (m[5] && m[5] !== "AL" ? "-" + m[5] : "");

  /* What one member said: after the vote when the page holds that, else before it. Nothing is inferred from party. */
  function rollVoice(m, rc, h) {
    const after = (h.after_vote || []).filter((a) => a.roll === rc.number && a.id === m[0])[0];
    const before = h.members.filter((x) => x.id === m[0])[0];
    const s = after || before;
    const says = {};
    h.says.forEach((x) => { says[x[0]] = x[1]; });
    return el("li", { class: "voice", id: "roll" + rc.number + "-" + m[0] },
      el("p", { class: "voice-who" }, el("strong", null, m[1]), " (" + hseat(m) + ") · voted " + (HCAST.filter((c) => c[0] === m[4])[0] || ["", m[4]])[1].toLowerCase() + " · ",
        after ? "after the vote, " + shortDate(after.date) + " · " : "before the vote" + (says[before.says] ? " (" + says[before.says].toLowerCase() + ")" : "") + ", " + shortDate(before.date) + " · ",
        s.basis === "reported" ? "as reported by " + s.speaker + ", " : s.basis === "signed" ? "with other members, " : null, ext(s.url, s.outlet)),
      el("blockquote", { class: "voice-quote" }, s.quote));
  }

  /* One group of members: those with a statement first, quoted, then the rest by name. */
  function rollGroup(rc, h, id, title, list) {
    if (!list.length) return null;
    const held = new Set((h.after_vote || []).filter((a) => a.roll === rc.number).map((a) => a.id).concat(h.members.map((m) => m.id)));
    const said = list.filter((m) => held.has(m[0]));
    const rest = list.filter((m) => !held.has(m[0]));
    const head = el("span", { class: "event-head" },
      el("span", { class: "pos-count" }, String(list.length)), " ",
      el("span", { class: "event-title" }, title),
      el("span", { class: "pos-tally" }, said.length + " with a statement here"));
    return openRow("pos-house", id, head, [
      said.length ? el("ul", { class: "house-list" }, said.map((m) => rollVoice(m, rc, h))) : null,
      rest.length ? el("div", { class: "vote-names" }, el("h4", null, said.length ? "No statement held here (" + rest.length + ")" : "Members"),
        el("p", null, rest.map((m) => m[1] + " (" + hseat(m) + ")").join(", "))) : null]);
  }

  /* The tally by vote cast. The bill is not treated as a party matter, so no split by party is drawn. */
  function partyTable(rc, cast) {
    return el("p", { class: "facts" }, cast.map((c) => [c[1], rc.members.filter((m) => m[4] === c[0]).length]).filter((x) => x[1]).map((x) => x[1] + " " + x[0].toLowerCase()).join(" · "));
  }

  /* The passage vote in full: the party split, members who voted against most of their party, then everyone by
     vote cast. A procedural vote (the rule) shows its split and names only. */
  function houseRollBlock(v, h) {
    const rolls = (v.house_roll_calls || []).slice().reverse();
    if (!rolls.length) return null;
    const pass = rolls.filter((rc) => rc.measure === "H.R. 2347")[0] || rolls[0];
    /* Yes votes first, then no, then the rest; every member is treated the same whatever their party. */
    const byCast = HCAST.map((c) => rollGroup(pass, h, "roll" + pass.number + "-" + c[0].toLowerCase().replace(" ", "-"), c[0] === "Not Voting" ? "Did not vote" : "Voted " + c[1].toLowerCase(), pass.members.filter((m) => m[4] === c[0])));
    const rules = rolls.filter((rc) => rc !== pass).reverse();
    const others = rules.length ? openRow("pos-house pos-hvote", "hvote-rule", el("span", { class: "event-head" },
        el("span", { class: "event-date" }, datedShort(rules[0].date)), " ",
        el("span", { class: "pos-count" }, rules.map((rc) => rc.yeas + " to " + rc.nays).join(", ")), " ",
        el("span", { class: "event-title" }, "The rule for the vote (" + rules[0].measure + ")")),
      rules.map((rc) => el("div", { id: "hvote-" + rc.number },
        el("h4", null, rc.question),
        el("p", null, rc.yeas + " yea, " + rc.nays + " nay, " + rc.not_voting + " not voting. The Clerk's wording: " + rc.official_question + ". ", ext(rc.url, "Roll call " + rc.number)),
        partyTable(rc, HCAST),
        HCAST.map((c) => {
          const names = rc.members.filter((m) => m[4] === c[0]);
          return names.length ? el("div", { class: "vote-names" }, el("h4", null, c[1] + " (" + names.length + ")"),
            el("p", null, names.map((m) => m[1] + " (" + hseat(m) + ")").join(", "))) : null;
        })))) : null;
    return el("section", { class: "block", "aria-labelledby": "h-house-roll" },
      el("h2", { id: "h-house-roll" }, "House passage"),
      el("p", { class: "facts", role: "status" }, datedShort(pass.date) + " · " + pass.official_question + ": " + pass.result.toLowerCase() + ", " + pass.yeas + " to " + pass.nays + ", " + pass.not_voting + " not voting · ", ext(pass.url, "Roll call " + pass.number)),
      el("div", { class: "house-roll-tally" }, partyTable(pass, HCAST)),
      el("div", { class: "pos-list" }, byCast, others));
  }

  /* The Votes page: what House members say about the vote ahead, then every Senate roll call on the bill, newest
     first, with stated positions beside each senator's votes. It sits beside Amendments under Bill, since each vote
     is a step in the bill's progress (moved off Debate 2026-11-18; the House block was added 2026-11-30). */
  function renderVotes() {
    const v = D.votes;
    const h = D.house;
    const lede = el("div", { class: "lede" }, el("h1", null, "Votes"), nextStep());
    return [lede, v && h ? houseRollBlock(v, h) : null, h && h.members.length ? houseBlock(h) : null,
      v && v.roll_calls.length ? el("section", { class: "block", "aria-labelledby": "h-votes" },
        el("h2", { id: "h-votes" }, "Senate roll calls"),
        el("p", { class: "facts", role: "status" }, plural(v.roll_calls.length, "roll call", "roll calls") + " on H.R. 2347 · as of " + S.formatDate(v.as_of)),
        v.note ? el("p", { class: "facts" }, v.note) : null,
        el("div", { class: "pos-list" }, v.roll_calls.slice().reverse().map(voteRow), v.roll_calls.slice().reverse().map(saidRow), statedRow(v))) : null];
  }

  const PUB_STANCE = { supports: "Supports the bill", opposes: "Opposes the bill", mixed: "Mixed on the bill" };

  function estimateItem(E, e) {
    const p = E.publishers[e.publisher];
    return el("article", { class: "estimate", id: "est-" + e.id },
      el("h4", null, p.name),
      el("p", { class: "facts" }, p.kind.charAt(0).toUpperCase() + p.kind.slice(1) + " · " + (PUB_STANCE[p.stance] || "No stated position on the bill") + " · " + S.formatDate(e.date)),
      el("p", null, e.text),
      el("p", null, el("strong", null, "Measured against: "), e.scenario),
      el("p", null, el("strong", null, "Covers: "), e.covers),
      el("blockquote", { class: "take-quote" }, "“" + e.quote + "”"),
      el("p", { class: "facts" }, ext(e.url, "Source"), e.method_url ? [" · ", ext(e.method_url, "Method")] : null));
  }

  /* Published figures on what the bill would do, one folded row per thing measured. Headings name the
     measure only; whether a figure goes up or down is in the publisher's own sentence. */
  function estimatesBlock() {
    const E = D.estimates;
    if (!E || !E.estimates.length) return null;
    return el("section", { class: "block", "aria-labelledby": "h-estimates" },
      el("h2", { id: "h-estimates" }, "Published estimates"),
      el("p", { class: "facts" }, E.intro),
      (E.absent || []).map((a) => el("p", { class: "facts" }, a)),
      el("div", { class: "pos-list" }, E.metrics.map((m) => {
        const rows = E.estimates.filter((e) => e.metric === m.id);
        const pubs = {};
        rows.forEach((e) => { pubs[e.publisher] = 1; });
        const head = el("span", { class: "event-head" },
          el("span", { class: "event-title" }, m.title),
          el("span", { class: "pos-tally" }, plural(rows.length, "figure", "figures") + " from " + plural(Object.keys(pubs).length, "publisher", "publishers")));
        return openRow("pos-estimate", "estimates-" + m.id, head, rows.map((e) => estimateItem(E, e)));
      })));
  }

  const GOV_SECTORS = { congress: 1, white_house: 1, agency: 1, court: 1 };
  function sectorKey(p) {
    return !p.inside_government && GOV_SECTORS[p.sector] ? "former" : p.sector;
  }

  function sectorTable() {
    const rows = {};
    D.people.forEach((p) => {
      const k = sectorKey(p);
      const r = rows[k] = rows[k] || { supports: 0, opposes: 0, mixed: 0, neutral: 0, inside: p.inside_government };
      if (r[p.stance] != null) r[p.stance] += 1;
    });
    const cols = [["supports", "Supports"], ["opposes", "Opposes"], ["mixed", "Mixed"], ["neutral", "No position"]];
    return el("div", { class: "table-wrap" }, el("table", { class: "tally" },
      el("thead", null, el("tr", null, el("th", { scope: "col" }, "Sector"), cols.map((c) => el("th", { scope: "col", class: "n" }, c[1])))),
      el("tbody", null, Object.keys(SECTORS).filter((k) => rows[k]).map((k) => el("tr", null,
        el("th", { scope: "row" }, SECTORS[k]),
        cols.map((c) => {
          const n = rows[k][c[0]];
          return el("td", { class: "n" }, n ? el("a", { href: "#/people/" + (rows[k].inside ? "inside" : "outside") + "/" + c[0] + "/" + k,
            "aria-label": SECTORS[k] + ", " + STANCE[c[0]] + ": " + n }, String(n)) : "0");
        }))))));
  }

  function renderPositions() {
    const count = (k) => D.people.filter((p) => p.stance === k).length;
    /* Same cutoff as issueVoices: a letter before the text's release was about an earlier bill or reform in general. */
    const letters = D.media.filter((it) => it.letter && it.date >= D.meta.released).sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : 0));
    const issues = (D.positions && D.positions.issues) || [];
    /* Newest letters first; the rest sit behind one chip so the page stays inside its phone budget (2026-11-15). */
    const letterRows = letters.map((it, n) => {
      const row = letterRow(it);
      row.hidden = n >= LETTERS_SHOWN;
      return row;
    });
    return [
      el("div", { class: "lede" }, el("h1", null, "Positions on the bill"),
        el("p", { class: "facts", role: "status" }, count("supports") + " support · " + count("opposes") + " oppose · " + count("mixed") + " mixed, of " +
          D.people.length + " tracked · as of " + S.formatDate(D.meta.as_of))),
      disputesBlock(),
      el("section", { class: "block", "aria-labelledby": "h-letters" },
        el("h2", { id: "h-letters" }, "Letters and joint statements"),
        letters.length ? el("div", { class: "pos-list" }, letterRows) : el("p", { class: "empty" }, "No letters recorded yet."),
        letterRows.length > LETTERS_SHOWN ? el("button", { type: "button", class: "chip show-rest", onclick: (ev) => {
          letterRows.forEach((r) => { r.hidden = false; });
          ev.currentTarget.remove();
          letterRows[LETTERS_SHOWN].querySelector(".event-toggle").focus();
        } }, "Show " + (letterRows.length - LETTERS_SHOWN) + " earlier letters") : null),
      estimatesBlock(),
      el("section", { class: "block", "aria-labelledby": "h-issues" },
        el("h2", { id: "h-issues" }, "By issue"),
        el("p", { class: "facts" }, "Statements since " + S.formatDate(D.meta.released) + "."),
        el("div", { class: "pos-list" }, issues.map(issueRow))),
      el("section", { class: "block", "aria-labelledby": "h-sectors" },
        el("h2", { id: "h-sectors" }, "By sector"),
        sectorTable())];
  }

  /* ---------- method ---------- */

  function renderMethod() {
    const m = D.meta;
    const ck = D.checks || {};
    const billTotal = ck.quotes ? ck.quotes.bill_total : m.quotes;
    const billVerified = ck.quotes ? ck.quotes.bill_verified : m.quotes;
    const rows = [["Bill quotes", billVerified + " of " + billTotal + " match the PDF word for word."]];
    if (ck.points) rows.push(["Key points", ck.points.cited + " of " + ck.points.total + " cite a passage from the bill."]);
    if (ck.cites) rows.push(["Claim cites", ck.cites.summary.cited + " of " + ck.cites.summary.total + " summary sentences and " + ck.cites.rows.cited + " of " + ck.cites.rows.total +
      " other claims cite a passage from the section they describe. The build stops on a claim without one."]);
    if (D.amend_index) rows.push(["Amendment notes", "Each change note cites a passage found word for word in the September or November text."]);
    if (ck.claims && ck.claims.claims) rows.push(["Claims to check", ck.claims.claims + " claims in " + ck.claims.items + " coverage items point to " + ck.claims.passages +
      " passages of the Senate-passed text, each found there word for word. The site lists where to read; it does not rate the claims."]);
    if (ck.takes) rows.push(["Outside readings", ck.takes.total + " readings of specific sections, quoted from their sources. They are the sources' claims, not checked findings."]);
    if (ck.inference) {
      const i = ck.inference;
      rows.push(["Summary review", i.stale ? "Out of date: wording changed after the last review, and a rerun is pending." :
        "A Sonnet model checked " + i.total + " statements against the bill text: " + i.supported + " supported, " + i.flagged + " flagged, " + (i.unchecked || 0) + " unchecked. It does not establish legal accuracy."]);
    }
    if (ck.quotes) {
      const q = ck.quotes;
      rows.push(["Web quotes", q.verified + " of " + q.total + " found on the cited page by script" + (q.browser ? ", " + q.browser + " more in a browser" : "") +
        (q.unreachable ? ", " + q.unreachable + " on pages that would not open" : "") + (q.near ? ", " + q.near + " with small differences" : "") + ". Checked " + S.formatDate(q.checked) + "."]);
    }
    if (ck.links) {
      const l = ck.links;
      rows.push(["Links", l.ok + " of " + l.total + " answered" + (l.blocked ? ", " + l.blocked + " refuse scripts" : "") + (l.error ? ", " + l.error + " gave no answer" : "") +
        ", " + l.dead + " dead. Checked " + S.formatDate(l.checked) + "."]);
    }
    return [
      el("div", { class: "lede" }, el("h1", null, "Method"), el("p", { class: "facts" }, "Data as of " + S.formatDate(m.as_of))),
      el("section", { class: "block prose" },
        el("h2", null, "Bill text"),
        el("p", null, "Draft " + m.draft_id + ", " + m.pages + " pages, posted " + S.formatDate(m.released) + ": ",
          ext(m.source_pdf, "EPW copy"), ", ", ext(m.mirror_pdfs[0], "Energy Committee copy"), ". A cite such as 44:6 means page 44, line 6 of that PDF."),
        D.amend_index ? el("p", null, "The " + S.formatDate(D.amend_index.date) + " substitute (" + D.amend_index.pages + " pages) is compared section by section on ", el("a", { href: "#/amendments" }, "Amendments"), ".") : null),
      el("section", { class: "block prose" },
        el("h2", null, "How it was built"),
        el("p", null, "Two coding-agent systems built this site. Claude Code (Anthropic) wrote the parsers, build and pages, drafted the summaries and ran the research agents on Claude Opus, Sonnet, Haiku and Fable models. Codex (OpenAI) reviewed each pull request on GitHub. The site's author directed the work and decided what shipped."),
        el("p", null, "Text under a green rule is AI-written and checked against the bill as described below. It is not legal advice.")),
      el("section", { class: "block prose" },
        el("h2", null, "Research"),
        el("p", null, "Coverage runs through " + S.formatDate(m.as_of) + ". A position comes from the person's or group's own statement. Reddit refuses scripts and browsers, so it has no entries. Earlier bills compared: ",
          m.prior_bills.map((b, i) => [i ? "; " : "", ext(b.url, b.label)]), ".")),
      el("section", { class: "block" },
        el("h2", null, "Checks"),
        el("dl", { class: "versus" }, rows.map((r) => [el("dt", null, r[0]), el("dd", null, r[1])]))),
      el("section", { class: "block prose" },
        el("h2", null, "Data"),
        el("p", null, ext(m.repo_url, "Data and scripts on GitHub"), " · ", el("a", { href: "llms.txt" }, "Plain-text digest")))];
  }

  /* A row of jumps to the page's h2 headings, inserted after `after`. */
  function jumpRow(after, extra) {
    if (!after) return;
    const heads = Array.prototype.slice.call(view.querySelectorAll("h2"));
    if (heads.length < 3) return;
    after.after(el("nav", { class: "jumps", "aria-label": "On this page" },
      el("span", { class: "jumps-label", "aria-hidden": "true" }, "On this page:"),
      heads.map((h) => el("button", { type: "button", onclick: () => {
        const fold = h.closest("details.section-fold");
        if (fold) fold.open = true;
        h.setAttribute("tabindex", "-1");
        h.scrollIntoView({ block: "start" });
        h.focus({ preventScroll: true });
      } }, h.firstChild.textContent)), extra || null));
  }

  /* ---------- agencies: what the passed text asks of each one ---------- */

  let agenciesPromise = null;
  function ensureAgencies() {
    if (window.PR_AGENCIES) return Promise.resolve(window.PR_AGENCIES);
    if (!agenciesPromise) {
      agenciesPromise = new Promise((resolve, reject) => {
        const tag = document.createElement("script");
        tag.src = "data/agencies.js?v=" + window.PR_V.agencies;
        tag.onload = () => (window.PR_AGENCIES ? resolve(window.PR_AGENCIES) : reject(new Error("agencies did not load")));
        tag.onerror = () => { agenciesPromise = null; reject(new Error("agencies could not be fetched")); };
        document.head.appendChild(tag);
      });
    }
    return agenciesPromise;
  }

  const AG_KIND = { rule: "Rule", report: "Report", decision: "Decision", program: "Program", funding: "Funding", deadline: "Deadline", consultation: "Consultation", study: "Study", data: "Data", staffing: "Staffing", other: "Other" };
  const AG_ROLE = { consulted: "consulted", concurs: "concurs", coordinates: "coordinates", jointly: "acts jointly", receives: "receives it", provides: "provides input", reviews: "reviews", other: "named" };

  /* ---------- implementation tracker ---------- */

  const UNIT = { day: ["day", "days"], month: ["month", "months"], year: ["year", "years"] };
  function clockText(x) {
    const c = x.clock;
    if (!c) return "No deadline";
    if (c.type === "enactment") return c.n + " " + UNIT[c.unit][c.n === 1 ? 0 : 1] + " after enactment" + (x.due ? " (" + S.formatDate(x.due) + ")" : "");
    if (c.type === "date") return "By " + S.formatDate(c.date);
    if (c.type === "recurring") return "Recurring: " + x.deadline;
    if (c.type === "after_event") return "Counted from an earlier step: " + x.deadline;
    if (c.type === "sunset") return "Authority runs through " + S.formatDate(c.date);
    return "Each time: " + x.deadline;
  }
  function statusOf(A, x) {
    const st = A.implementation.status[x.id];
    if (st) return { key: st.status, text: st.status === "done" ? "Done" : "In progress", st: st };
    if (!A.implementation.enacted) return { key: "waiting", text: "Awaiting enactment" };
    const today = new Date().toLocaleDateString("sv");
    const due = x.due || (x.clock && x.clock.type === "date" ? x.clock.date : null);
    return due && due < today ? { key: "overdue", text: "Overdue" } : { key: "not_started", text: "Not started" };
  }
  function statusLine(A, x) {
    const s = statusOf(A, x);
    return el("p", { class: "facts ag-status" }, el("span", { class: "am-tag ag-" + s.key }, s.text), " · " + clockText(x),
      s.st ? [" · " + S.formatDate(s.st.date) + ": “" + s.st.quote + "” ", ext(s.st.source.url, s.st.source.label || "Source")] : null);
  }
  function lead(A, x) {
    return (x.lead || []).map((p) => A.registry[p.agency].short).filter((v, i, a) => a.indexOf(v) === i).join(", ");
  }

  /* Implementation as one table: a row per provision, sortable by column and filtered by agency, deadline and
     text. "By section" shows every provision in bill order; "Deadlines" starts filtered to provisions with a
     deadline, sorted by when they come due. */
  const impState = { agency: "all", band: "all", q: "", sort: "sec", dir: 1 };
  const BANDS = [["all", "Any deadline"], ["90", "Within 90 days"], ["180", "Within 180 days"], ["365", "Within 1 year"], ["more", "More than 1 year"], ["has", "Has a deadline"], ["none", "No deadline"]];
  function dueDays(x) {
    const c = x.clock;
    if (!c) return null;
    if (c.type === "enactment") return Math.round(c.n * ({ day: 1, month: 30.4, year: 365 })[c.unit]);
    if (c.type === "date") return 9000;
    return null;
  }
  function inBand(x, band) {
    const d = dueDays(x);
    if (band === "all") return true;
    if (band === "none") return d === null;
    if (d === null) return false;
    return band === "has" || (band === "90" && d <= 90) || (band === "180" && d > 90 && d <= 183) || (band === "365" && d > 183 && d <= 366) || (band === "more" && d > 366);
  }
  function shortClock(x) {
    const c = x.clock;
    if (!c) return "";
    if (c.type === "enactment") return c.n + " " + UNIT[c.unit][c.n === 1 ? 0 : 1] + (x.due ? " (" + S.formatDate(x.due) + ")" : "");
    if (c.type === "date") return "By " + S.formatDate(c.date);
    return x.deadline || "";
  }

  /* The CSV and Excel links carry a hash of the rows, so a browser that cached an earlier file fetches the new one. */
  function downloads(A) {
    const v = "?v=" + A.downloads_version;
    return [el("a", { href: "data/implementation.csv" + v, download: "baaja-implementation.csv" }, "CSV"), " · ",
      el("a", { href: "data/implementation.xlsx" + v, download: "baaja-implementation.xlsx" }, "Excel")];
  }

  function renderImplTable(A, preset) {
    const reg = A.registry;
    const top = (k) => reg[k].parent || k;
    const short = (k) => reg[top(k)].short;
    const uniq = (xs) => xs.filter((v, i, a) => a.indexOf(v) === i);
    if (preset && impState.preset !== preset) {
      impState.preset = preset;
      impState.agency = "all";
      if (!impState.fromLink) impState.q = "";
      if (preset === "deadlines") { impState.band = "has"; impState.sort = "due"; impState.dir = 1; }
      else { impState.band = "all"; impState.sort = "sec"; impState.dir = 1; }
    }
    /* The workbook's rows, from the same rows the CSV is built from (A.workbook). The page shows the four
       columns a reader scans; the rest of DOE's workbook columns are in the CSV and Excel downloads. The
       Deadlines page adds the deadline, since that is what it sorts by. */
    const byId = {};
    A.sections.forEach((sec) => sec.actions.forEach((x) => { byId[x.id] = [sec, x]; }));
    /* A workbook row holds one action, or several actions in one bill section led by the same agency. Its
       deadline is the earliest of them; the agency filter matches any agency any of them names. */
    const rows = A.workbook.map((w) => {
      const xs = w.ids.map((id) => byId[id][1]);
      const sec = byId[w.ids[0]][0];
      const dues = xs.map(dueDays);
      const soonest = xs.reduce((b, x, i) => dues[i] !== null && (dues[b] === null || dues[i] < dues[b]) ? i : b, 0);
      return {
        sec: sec.section, heading: sec.heading, x: xs[soonest], xs: xs, w: w,
        lead: uniq(xs.flatMap((x) => (x.lead || []).map((p) => short(p.agency)))),
        other: uniq(xs.flatMap((x) => (x.support || []).filter((p) => reg[p.agency].kind !== "other").map((p) => short(p.agency)))),
        due: dues[soonest],
        text: (w.bill_section + " " + sec.heading + " " + xs.map((x) => x.action).join(" ") + " " + w.statute_description).toLowerCase()};
    });
    const agencies = uniq(rows.flatMap((r) => r.lead.concat(r.other))).sort((a, b) => a.localeCompare(b));
    const withDue = impState.preset === "deadlines";
    const cols = [["sec", "Bill section"], ["action", "Action Summary"], ["statute", "Statute Description"],
      ["agency", "Lead agency"]].concat(withDue ? [["due", "Deadline"]] : []);
    const text = (f) => (r) => r.w[f] || "~";
    const key = { sec: (r) => +r.sec + r.xs[0].id.split("-")[1] / 1000, action: (r) => r.xs[0].action, statute: text("statute_description"),
      agency: text("agency_statute"), due: (r) => r.due === null ? 1e9 : r.due };
    const statute = (t) => {
      if (!t) return "";
      const first = t.split("\n")[0];
      if (t.length <= 160) return el("span", { class: "imp-statute" }, t);
      return el("details", { class: "imp-statute" }, el("summary", null, first.length > 140 ? first.slice(0, 140).replace(/\s+\S*$/, "") + "…" : first + " …"), el("p", null, t));
    };
    /* A row lists its first two actions; the rest open in place. */
    const IMP_ACTS = 2;
    const acts = (xs) => {
      const ul = (list) => el("ul", { class: "imp-acts" }, list.map((x) => el("li", null, x.action)));
      if (xs.length === 1) return xs[0].action;
      if (xs.length <= IMP_ACTS + 1) return ul(xs);
      return [ul(xs.slice(0, IMP_ACTS)), el("details", { class: "imp-more" }, el("summary", null, (xs.length - IMP_ACTS) + " more actions"), ul(xs.slice(IMP_ACTS)))];
    };
    const IMP_ROWS = 15;
    let shown = IMP_ROWS;
    const rest = el("button", { type: "button", class: "chip show-rest", onclick: () => {
      const from = shown; shown = Infinity; draw();
      const row = body.children[from];
      if (row) { row.tabIndex = -1; row.focus({ preventScroll: true }); }
    } });
    const body = el("tbody");
    const count = el("p", { class: "facts", role: "status" });
    const draw = () => {
      const q = impState.q.trim().toLowerCase();
      const list = rows.filter((r) => (impState.agency === "all" || r.lead.indexOf(impState.agency) >= 0 || r.other.indexOf(impState.agency) >= 0)
        && inBand(r.x, impState.band) && (!q || r.text.indexOf(q) >= 0));
      const k = key[impState.sort];
      list.sort((a, b) => { const va = k(a), vb = k(b); return (va < vb ? -1 : va > vb ? 1 : 0) * impState.dir || key.sec(a) - key.sec(b); });
      fill(count, list.length + " of " + rows.length + " rows");
      fill(rest, "Show all " + list.length + " rows");
      rest.hidden = list.length <= shown;
      fill(body, list.slice(0, shown).map((r) => el("tr", { "data-action": r.w.ids.join(" "), id: "imp-row-" + r.w.ids[0] },
        el("td", { class: "imp-sec" }, el("a", { href: "#/amendments/sec/" + r.sec, title: r.heading }, r.w.bill_section)),
        el("td", null, acts(r.xs)),
        el("td", null, statute(r.w.statute_description)),
        el("td", { class: "imp-agency" }, r.w.agency_statute),
        withDue ? el("td", { class: "imp-due", title: shortClock(r.x) || null }, r.w.deadline) : null)));
      head.querySelectorAll("th button").forEach((b) => {
        const on = b.dataset.col === impState.sort;
        b.parentNode.setAttribute("aria-sort", on ? (impState.dir > 0 ? "ascending" : "descending") : "none");
      });
    };
    const head = el("thead", null, el("tr", null, cols.map(([c, label]) => el("th", { scope: "col", "aria-sort": "none" },
      el("button", { type: "button", class: "sort", "data-col": c, onclick: () => {
        if (impState.sort === c) impState.dir = -impState.dir; else { impState.sort = c; impState.dir = 1; }
        draw();
      } }, label)))));
    const select = (label, value, opts, on) => el("label", { class: "imp-filter" }, label + " ",
      el("select", { onchange: (ev) => { on(ev.target.value); shown = IMP_ROWS; draw(); } }, opts.map(([v, t]) => el("option", { value: v, selected: v === value ? "selected" : null }, t))));
    const controls = el("div", { class: "imp-controls" },
      select("Agency", impState.agency, [["all", "All agencies"]].concat(agencies.map((a) => [a, a])), (v) => { impState.agency = v; }),
      select("Deadline", impState.band, BANDS, (v) => { impState.band = v; }),
      el("label", { class: "imp-filter" }, "Search ", el("input", { type: "search", value: impState.q, placeholder: "Section or words", oninput: (ev) => { impState.q = ev.target.value; shown = IMP_ROWS; draw(); } })),
      ...downloads(A));
    const table = el("div", { class: "table-wrap imp-wrap" }, el("table", { class: "imp-table" }, head, body));
    draw();
    const enacted = A.implementation.enacted;
    return [
      el("div", { class: "lede" }, el("h1", null, preset === "deadlines" ? "Deadlines" : "Implementation"),
        preset === "deadlines" ? el("p", null, enacted ? "Clocks started " + S.formatDate(enacted.date) + "." : "Clocks start when the President signs.") : null),
      el("section", { class: "block" }, controls, count, table, rest)];
  }

  function agencyOrder(A) {
    const reg = A.registry;
    return Object.keys(A.index).filter((k) => !reg[k].parent && reg[k].kind !== "other" && reg[k].kind !== "role")
      .sort((a, b) => (A.index[b].lead.length - A.index[a].lead.length) || (A.index[b].support.length - A.index[a].support.length) || (A.index[b].equity.length - A.index[a].equity.length) || a.localeCompare(b));
  }

  function agencyIndex(A) {
    const reg = A.registry;
    const order = agencyOrder(A);
    const n = A.sections.reduce((t, s) => t + s.actions.length, 0);
    return [
      el("div", { class: "lede" }, el("h1", null, "By agency"),
        el("p", null, n + " agency actions in the passed text. ", ...downloads(A)),),
      el("section", { class: "block", "aria-labelledby": "h-ag-list" },
        el("div", { class: "table-wrap" }, el("table", { class: "tally agency-table" },
          el("thead", null, el("tr", null, el("th", { scope: "col" }, "Agency"), el("th", { scope: "col", class: "n" }, "Leads"),
            el("th", { scope: "col", class: "n" }, "Supports"), el("th", { scope: "col", class: "n" }, "Has a stake"))),
          el("tbody", null, order.map((k) => el("tr", null,
            el("th", { scope: "row" }, el("a", { href: "#/agencies/" + k }, reg[k].name), null),
            el("td", { class: "n" }, String(A.index[k].lead.length)),
            el("td", { class: "n" }, String(A.index[k].support.length)),
            el("td", { class: "n" }, String(A.index[k].equity.length)))))))),
      el("p", { class: "facts" }, "Where the text names a role instead of an agency: ",
        ["acting_agency", "lead_agency", "all_agencies", "no_agency"].filter((k) => A.index[k]).map((k, i) => [i ? " · " : null,
          el("a", { href: "#/agencies/" + k }, reg[k].short + " (" + A.index[k].lead.length + ")")]))];
  }

  /* One action on an agency's page: section, kind, deadline, the words that name this agency, others named. */
  function agencyAction(A, sec, x, ag, role) {
    const reg = A.registry;
    const fam = (k) => k === ag || reg[k].parent === ag;
    const mine = role === "equity" ? (x.equities || []).filter((e) => fam(e.agency)) : (x[role] || []).filter((p) => fam(p.agency));
    const others = (x.lead || []).concat(x.support || []).filter((p) => !fam(p.agency));
    const bureau = mine.map((p) => p.agency).filter((k) => k !== ag);
    return el("li", { class: "voice ag-action", id: "ag-" + role + "-" + x.id, "data-action": x.id },
      el("p", { class: "voice-who" }, el("a", { href: "#/amendments/sec/" + sec.section }, "Sec. " + sec.section), " · " + (AG_KIND[x.kind] || x.kind),
        bureau.length ? " · " + [...new Set(bureau)].map((k) => reg[k].short).join(", ") : null,
        role === "support" ? " · " + [...new Set(mine.map((p) => AG_ROLE[p.role] || p.role))].join(", ") : null),
      el("p", null, x.action),
      role === "equity" ? mine.map((e) => el("p", { class: "facts" }, "Stake: " + e.why))
        : mine.map((p) => el("blockquote", { class: "voice-quote" }, p.span)),
      x.tracked ? statusLine(A, x) : x.deadline ? el("p", { class: "facts" }, "Deadline: “" + x.deadline + "”") : null,
      others.length ? el("p", { class: "facts" }, "Also named: " + others.map((p) => reg[p.agency].short + (!p.role ? " (leads)" : p.role === "other" ? "" : " (" + (AG_ROLE[p.role] || p.role) + ")")).join(", ")) : null);
  }

  function agencyPage(A, ag) {
    const reg = A.registry;
    const ix = A.index[ag];
    if (!ix) return [el("div", { class: "lede" }, el("h1", null, "Implementation"), el("p", null, "No agency with that name. "), el("a", { href: "#/implementation" }, "All of implementation"))];
    const acts = {};
    A.sections.forEach((s) => s.actions.forEach((x) => { acts[x.id] = [s, x]; }));
    const kids = Object.keys(reg).filter((k) => reg[k].parent === ag && A.index[k]);
    const lists = { lead: ix.lead, support: ix.support, equity: ix.equity };
    const group = (role, title, open) => {
      if (!lists[role].length) return null;
      const row = openRow("pos-house", "ag-" + ag + "-" + role, el("span", { class: "event-head" },
        el("span", { class: "pos-count" }, String(lists[role].length)), " ", el("span", { class: "event-title" }, title)),
        firstRows(lists[role], 8, (id) => agencyAction(A, acts[id][0], acts[id][1], ag, role), { class: "house-list" }, "actions"));
      if (open) { row.classList.add("open"); row.querySelector(".event-toggle").setAttribute("aria-expanded", "true"); }
      return row;
    };
    return [
      el("div", { class: "lede" }, el("h1", null, reg[ag].name),
        el("p", null, "Leads " + ix.lead.length + " · supports " + ix.support.length + " · stake in " + ix.equity.length),
        el("p", { class: "facts" }, el("a", { href: "#/agencies" }, "All agencies"), kids.length ? " · Includes " + kids.map((k) => reg[k].short).join(", ") : null,
          " · ", ...downloads(A))),
      el("section", { class: "block", "aria-labelledby": "h-ag-acts" },
        el("h2", { id: "h-ag-acts" }, "Actions"),
        el("div", { class: "pos-list" }, group("lead", "Named to lead", true), group("support", "Named in support"), group("equity", "Has a stake")))];
  }

  function renderAgencies(ag) {
    const A = window.PR_AGENCIES;
    return ag ? agencyPage(A, ag) : agencyIndex(A);
  }

  /* ---------- amendments ---------- */

  /* The substitute's comparison loads with the first Amendments page; the promise is shared. */
  let amendPromise = null;
  function ensureAmend() {
    if (window.PR_AMEND) return Promise.resolve(window.PR_AMEND);
    if (!amendPromise) {
      amendPromise = new Promise((resolve, reject) => {
        const tag = document.createElement("script");
        tag.src = "data/amend.js?v=" + window.PR_V.amend;
        tag.onload = () => (window.PR_AMEND ? resolve(window.PR_AMEND) : reject(new Error("amendments did not load")));
        tag.onerror = () => { amendPromise = null; reject(new Error("amendments could not be fetched")); };
        document.head.appendChild(tag);
      });
    }
    return amendPromise;
  }

  const AM_STATUS = { edited: "Edited", "new": "New", dropped: "Dropped", moved: "Renumbered", unchanged: "Unchanged" };
  const AM_TAG = Object.assign({ technical: "Technical edit" }, AM_STATUS);
  const AM_FILTERS = [["all", "All changes"], ["substantive", "Substantive"], ["new", "New sections"], ["technical", "Technical"]];
  const AM_STANCE = [["supports", "Support"], ["opposes", "Oppose"], ["mixed", "Mixed"], ["undecided", "Undecided"], ["comments", "Comment on a section"]];
  let amFilter = "all";

  function amTag(status) {
    return el("span", { class: "am-tag am-" + status }, AM_TAG[status]);
  }

  /* A cite into either print: September cites open bill.pdf, November cites open the substitute. */
  function amCite(A, side, c) {
    const pdf = side === "new" ? A.new.pdf : D.meta.pdf;
    const label = (side === "new" ? "Nov. 7" : "Sept. 30") + " p. " + c[0] + (c[1] == null ? "" : ", line " + c[1]);
    return el("a", { class: "cite-mark", href: pdf + "#page=" + c[0], target: "_blank", rel: "noopener", "aria-label": label }, label);
  }

  function amRowMatches(r) {
    if (r.status === "unchanged") return false;
    if (amFilter === "new") return r.status === "new";
    if (amFilter === "substantive" || amFilter === "technical") return r.kind === amFilter;
    return true;
  }

  function reactionItem(A, x, withSections) {
    const src = x.sources[0];
    return el("li", { class: "am-reaction" },
      el("p", { class: "am-who" }, el("strong", null, x.who), " ", el("span", { class: "where" }, x.role + " · " + S.formatDate(x.date))),
      el("blockquote", null, "“" + src.quote + "”"),
      el("p", { class: "where" }, ext(src.url, src.publisher),
        withSections && x.sections.length ? [" · On ", x.sections.map((n, i) => [i ? ", " : null, el("a", { href: "#/amendments/sec/" + n }, "Sec. " + n)])] : null));
  }

  function renderAmendments() {
    const A = window.PR_AMEND;
    const sub = A.substitute;
    const c = A.counts;
    const shown = A.rows.filter(amRowMatches);
    const count = (k) => A.rows.filter((r) => r.status !== "unchanged" && (k === "all" || (k === "new" ? r.status === "new" : r.kind === k))).length;
    /* Sections fold by title, so the page is a dozen rows long until the reader opens one. */
    const groups = [];
    shown.forEach((r) => {
      const key = r.div + "|" + r.ti;
      if (!groups.length || groups[groups.length - 1].key !== key) {
        groups.push({ key: key, label: r.ti ? titleCase(r.div) + ", " + titleCase(r.ti) + ": " + titleCase(r.tih) : titleCase(r.div) + ": " + titleCase(r.divh), rows: [] });
      }
      groups[groups.length - 1].rows.push(r);
    });
    const unchanged = A.rows.filter((r) => r.status === "unchanged");
    const vote = A.vote;
    const byStance = AM_STANCE.map(([k, label]) => [label, A.reactions.filter((x) => x.stance === k)]).filter((g) => g[1].length);
    return [
      el("div", { class: "lede" },
        el("h1", null, "Amendments"),
        el("p", null, sub.summary),
        el("p", { class: "facts" }, S.formatDate(sub.date) + " · " + num(A.old.pages) + " → " + num(A.new.pages) + " pages · " +
          c.edited + " sections edited, " + c["new"] + " new, " + c.dropped + " dropped, " + c.moved + " renumbered, " + c.unchanged + " unchanged · ",
          sub.links.map((l, i) => [i ? " · " : null, ext(l.url, l.label)]))),
      passedBlock(),
      el("section", { class: "block", "aria-labelledby": "h-am-key" },
        el("h2", { id: "h-am-key" }, "Key changes", el("span", { class: "credit-inline" }, "AI-written")),
        el("ul", { class: "am-keys" }, A.highlights.map((h) => el("li", null,
          el("a", { class: "am-key", href: "#/amendments/sec/" + h.id },
            el("span", { class: "am-key-label" }, h.label, el("span", { class: "row-count" }, "Sec. " + h.n)),
            el("span", { class: "am-key-text" }, h.t)),
          el("span", { class: "am-key-cite" }, amCite(A, h.side, h.c)))))),
      el("section", { class: "block", "aria-labelledby": "h-am-react" },
        el("h2", { id: "h-am-react" }, "Reactions to the substitute"),
        el("p", { class: "facts" }, byStance.map(([label, items], i) => [i ? " · " : null, items.length + " " + label.toLowerCase()]), " · since " + S.formatDate(sub.date).replace(/, \d{4}$/, "") + " · ",
          el("a", { href: "#/positions" }, "Positions on the bill as introduced")),
        el("div", { class: "rows am-stances" }, byStance.map(([label, items]) => el("details", { class: "section-fold am-stance" },
          el("summary", null, el("h3", null, label), el("span", { class: "row-count" }, items.length)),
          el("ul", { class: "am-reactions" }, items.map((x) => reactionItem(A, x, true))))))),
      el("section", { class: "block", id: "am-list", "aria-labelledby": "h-am-list" },
        el("h2", { id: "h-am-list" }, "All changes by section"),
        el("div", { class: "filters", role: "group", "aria-label": "Change" },
          AM_FILTERS.map(([k, label]) => chip(label, amFilter === k, () => { amFilter = k; route(); }, count(k)))),
        el("div", { class: "rows" }, groups.map((g) => el("details", { class: "section-fold am-title", open: amFilter !== "all" || null },
          el("summary", null, el("h3", null, g.label), el("span", { class: "row-count" }, g.rows.length)),
          el("div", { class: "am-list" }, g.rows.map((r) => el("a", { class: "link-row am-row", href: "#/amendments/sec/" + r.id },
            el("span", { class: "am-row-main" },
              el("span", { class: "am-row-title" }, "Sec. " + r.n + " ", amTag(r.status)),
              el("span", { class: "am-row-head" }, r.h)),
            el("span", { class: "row-count" }, r.points.length + (r.points.length === 1 ? " change" : " changes")))))))),
        el("details", { class: "am-unchanged" },
          el("summary", null, unchanged.length + " sections unchanged"),
          el("p", { class: "where" }, unchanged.map((r, i) => [i ? ", " : null, secLink(r.n)])))),
      foldBlock(el("section", { class: "block", "aria-labelledby": "h-am-floor" },
        el("h2", { id: "h-am-floor" }, "Other amendments and votes"),
        A.floor.length ? el("ul", { class: "am-reactions" }, A.floor.map(floorItem)) : el("p", null, A.floor_note),
        vote ? el("p", null, el("strong", null, S.formatDate(vote.date) + ": "), vote.question + ". ",
          (vote.result || vote.when) + ". ", ext(vote.url, vote.label || "Senate floor log")) : null,
        (D.recent.votes || []).length ? el("p", null, el("a", { href: "#/votes/senate" }, "Senate roll calls on the bill, with each senator's vote")) : null)),
      A.filed ? foldBlock(filedSection(A.filed)) : null];
  }

  const FLOOR_STATUS = { announced: "Announced", submitted: "Submitted", filed: "Filed", pending: "Pending", adopted: "Adopted", rejected: "Rejected", withdrawn: "Withdrawn", tabled: "Tabled", waived: "Waived", blocked: "Blocked, no vote", passed_senate: "Passed the Senate", passed_congress: "Passed both chambers" };

  function floorItem(f) {
    return el("li", { class: "am-reaction", id: "floor-" + f.id },
      el("p", { class: "am-who" }, el("strong", null, (f.number || "Unnumbered") + " · " + f.sponsor), " ",
        el("span", { class: "where" }, (FLOOR_STATUS[f.status] || f.status) + " · " + S.formatDate(f.date))),
      el("p", null, f.summary),
      el("p", { class: "where" }, f.sources.map((s, i) => [i ? " · " : null, ext(s.url, s.publisher)])));
  }

  /* The Record prints quotation marks as `` and ''; show them as the printed bill does. */
  function recordQuotes(t) {
    return t.replace(/``/g, "‘").replace(/''/g, "’");
  }

  /* Every amendment filed to the substitute or the bill, by sponsor, each linked to its text in the Congressional Record. */
  function filedSection(F) {
    const bySponsor = new Map();
    F.items.forEach((a) => { if (!bySponsor.has(a.sponsor)) bySponsor.set(a.sponsor, []); bySponsor.get(a.sponsor).push(a); });
    const groups = Array.from(bySponsor.entries()).sort((x, y) => y[1].length - x[1].length || x[0].localeCompare(y[0]));
    const toSub = F.items.filter((a) => a.to === "SA 6883").length;
    return el("section", { class: "block", id: "am-filed", "aria-labelledby": "h-am-filed" },
      el("h2", { id: "h-am-filed" }, "Filed amendments", el("span", { class: "credit-inline" }, "Descriptions AI-written")),
      el("p", { class: "facts" }, F.items.length + " filed " + S.formatDate(F.from).replace(/, \d{4}$/, "") + " to " + S.formatDate(F.to) + " · " +
        toSub + " to the substitute, " + (F.items.length - toSub) + " to H.R. 2347 · " + groups.length + " sponsors · ", F.source),
      el("p", { class: "sub-note" }, F.note),
      el("div", { class: "rows am-stances" }, groups.map(([who, items]) => el("details", { class: "section-fold am-stance" },
        el("summary", null, el("h3", null, who), el("span", { class: "row-count" }, items.length)),
        el("ul", { class: "am-reactions" }, items.map((a) => el("li", { class: "am-reaction", id: "filed-" + a.number.replace(/\D/g, "") },
          el("p", { class: "am-who" }, el("strong", null, a.number), " ", el("span", { class: "where" }, S.formatDate(a.date) + " · to " + (a.to === "SA 6883" ? "the substitute" : a.to))),
          a.subject ? el("p", null, a.subject) : null,
          el("blockquote", null, "“" + recordQuotes(a.quote) + "”"),
          el("p", { class: "where" }, ext(a.url, "Text in the Congressional Record")))))))));
  }

  function hunkNode(A, h) {
    return el("li", { class: "hunk" },
      el("p", { class: "hunk-cite" }, amCite(A, "old", h.a), " → ", amCite(A, "new", h.b)),
      el("p", { class: "hunk-text" },
        h.before ? "…" + h.before + " " : null,
        h.del ? el("del", null, h.del) : null, h.del && h.ins ? " " : null,
        h.ins ? el("ins", null, h.ins) : null,
        h.after ? " " + h.after + "…" : null));
  }

  const HUNK_PAGE = 12;

  /* Desktop sidebar: every changed section, grouped by title, with the current one marked. */
  function amendOutline(A, current) {
    const groups = [];
    A.rows.filter((r) => r.status !== "unchanged").forEach((r) => {
      const key = r.div + "|" + r.ti;
      if (!groups.length || groups[groups.length - 1].key !== key) {
        groups.push({ key: key, label: titleCase(r.div).replace("Division ", "Div. ") + (r.ti ? ", " + titleCase(r.ti) + ": " + titleCase(r.tih) : ": " + titleCase(r.divh)), rows: [] });
      }
      groups[groups.length - 1].rows.push(r);
    });
    const nav = el("nav", { class: "outline", "aria-label": "Changed sections" },
      el("p", { class: "outline-head" }, el("a", { href: "#/amendments" }, "All amendments")),
      groups.map((g) => el("details", { open: g.rows.some((r) => r.id === current) },
        el("summary", null, g.label),
        el("ul", null, g.rows.map((r) => el("li", null,
          el("a", { href: "#/amendments/sec/" + r.id, "aria-current": r.id === current ? "true" : null },
            r.n + " " + r.h + (r.status === "edited" ? "" : " (" + AM_STATUS[r.status].toLowerCase() + ")"))))))));
    return el("details", { class: "outline-wrap", open: window.matchMedia("(min-width: 1024px)").matches },
      el("summary", { class: "outline-toggle" }, "Changed sections"), nav);
  }

  /* The whole text of a new or dropped section, marked inserted or struck, in pages. */
  function wholeRedline(paras, pdf, tag) {
    const item = (p) => el("li", { class: "hunk hunk-whole" },
      el("p", { class: "hunk-cite" }, el("a", { href: pdf + "#page=" + p[0], target: "_blank", rel: "noopener" }, "p. " + p[0] + (p[1] == null ? "" : ", line " + p[1]))),
      el("p", { class: "hunk-text lvl" + Math.min(p[2], 6) }, el(tag, null, p[3])));
    const list = el("ol", { class: "hunks" }, paras.slice(0, HUNK_PAGE).map(item));
    const more = paras.length > HUNK_PAGE ? el("button", { type: "button", class: "chip", onclick: (ev) => {
      append(list, paras.slice(HUNK_PAGE).map(item)); ev.currentTarget.remove();
    } }, "Show all " + paras.length + " paragraphs") : null;
    return [list, more];
  }

  /* Floating arrows that step through a long redline's edits. */
  function hunkArrows(expand) {
    const counter = el("span", { class: "hunk-count", "aria-live": "polite" });
    const hunks = () => Array.from(view.querySelectorAll(".hunks .hunk:not(.hunk-whole)"));
    const top = () => parseInt(getComputedStyle(document.documentElement).getPropertyValue("--pinned"), 10) + 16 || 64;
    /* Step from the edit last jumped to; after the reader scrolls on their own, step from what is on screen. */
    let cur = -1;
    let landed = null;
    const go = (dir) => {
      expand();
      const list = hunks();
      const t = top();
      let at;
      if (landed !== null && Math.abs(window.scrollY - landed) < 2) at = cur + dir;
      else {
        const below = list.findIndex((h) => h.getBoundingClientRect().top > t + 4);
        at = dir > 0 ? (below < 0 ? list.length : below) : (below < 0 ? list.length : below) - 1;
        if (dir < 0 && at >= 0 && Math.abs(list[at].getBoundingClientRect().top - t) <= 4) at -= 1;
      }
      if (at < 0 || at >= list.length) return;
      cur = at;
      window.scrollTo({ top: list[at].getBoundingClientRect().top + window.scrollY - t, behavior: "instant" });
      landed = window.scrollY;
      counter.textContent = "Edit " + (at + 1) + " of " + list.length;
    };
    return el("div", { class: "step-row", role: "group", "aria-label": "Step through edits" },
      el("span", { class: "step-label" }, "Edit"), counter,
      el("button", { type: "button", "aria-label": "Previous edit", onclick: () => go(-1) }, "▲"),
      el("button", { type: "button", "aria-label": "Next edit", onclick: () => go(1) }, "▼"));
  }

  /* Previous and next section, as arrows; an end of the list shows a dimmed arrow. */
  function sectionArrows(prevHref, nextHref, what) {
    const arrow = (href, label, glyph) => href
      ? el("a", { href: href, "aria-label": label + " " + what }, glyph)
      : el("span", { class: "step-off", "aria-hidden": "true" }, glyph);
    return el("div", { class: "step-row", role: "group", "aria-label": "Step through " + what + "s" },
      el("span", { class: "step-label" }, "Section"),
      arrow(prevHref, "Previous", "▲"), arrow(nextHref, "Next", "▼"));
  }

  /* The floating dock that holds the step arrows, bottom right. */
  function stepDock(...rows) {
    return el("nav", { class: "step-dock", "aria-label": "Step through the page" }, rows);
  }
  /* The text both chambers passed differs from the November 7 substitute in a few places. Each change is
     quoted from both prints; the passed print is the official one. */
  function passedChange(P, c) {
    return el("li", null, el("a", { href: "#/amendments/sec/" + c.section }, "Sec. " + c.section), ": " + c.note + " ",
      c.page ? el("a", { href: P.pdf + "#page=" + c.page, target: "_blank", rel: "noopener" }, "Passed text p. " + c.page) : null);
  }
  function passedBlock(id) {
    const P = D.passed;
    if (!P) return null;
    const list = P.changes.filter((c) => !id || c.section === id);
    if (id && !list.length) return null;
    if (id) return el("section", { class: "block", "aria-labelledby": "h-am-passed" + id },
      el("h2", { id: "h-am-passed" + id }, "Changed before passage"),
      el("ul", { class: "plain-list" }, list.map((c) => passedChange(P, c))));
    /* One folded row on the index, so the November 7 key changes stay on the first screen. */
    return el("div", { class: "pos-list am-passed" }, openRow("pos-house", "am-passed", el("span", { class: "event-head" },
        el("span", { class: "pos-count" }, String(P.changes.length)), " ",
        el("span", { class: "event-title" }, "Changes in the text that passed"),
        el("span", { class: "pos-tally" }, "Where the official print differs from the November 7 substitute")), [
      el("p", { class: "facts" }, "The Senate passed, and the House agreed to, this text. Official print: ", ext(P.source.url, P.source.label), "."),
      el("ul", { class: "plain-list" }, list.map((c) => passedChange(P, c)))]));
  }

  function renderAmendSection(id) {
    const A = window.PR_AMEND;
    const changed = A.rows.filter((r) => r.status !== "unchanged");
    const r = changed.find((x) => x.id === id);
    const pp = D.passed && D.passed.pages[id];
    if (!r) return [el("div", { class: "notice" }, el("p", null, "The November 7 substitute does not change section " + id + "."),
      el("p", null, byNum[id] ? [secLink(id), " · "] : null, pp ? [el("a", { href: D.passed.pdf + "#page=" + pp[0], target: "_blank", rel: "noopener" }, "Passed text " + S.formatPages(pp[0], pp[1])), " · "] : null,
        el("a", { href: "#/amendments" }, "All amendments"))), ownerLine(id, true), passedBlock(id)];
    const at = changed.indexOf(r);
    const prev = changed[at - 1];
    const next = changed[at + 1];
    const o = r.old;
    const n = r["new"];
    const renamed = o && n && (o.n !== n.n || o.h !== n.h);
    const reactions = (r.reactions || []).map((rid) => A.reactions.find((x) => x.id === rid));
    const hunks = r.hunks || [];
    const redline = el("ol", { class: "hunks" }, hunks.slice(0, HUNK_PAGE).map((h) => hunkNode(A, h)));
    const more = hunks.length > HUNK_PAGE ? el("button", { type: "button", class: "chip", onclick: (ev) => {
      append(redline, hunks.slice(HUNK_PAGE).map((h) => hunkNode(A, h)));
      ev.currentTarget.remove();
    } }, "Show all " + hunks.length) : null;
    const origin = r.origin;
    return [
      el("div", { class: "bill-layout" }, amendOutline(A, r.id), el("article", { class: "section am-section" },
        el("h1", null, "Sec. " + r.n + ". " + r.h),
        /* One line: what happened, where it sits in each print, and the September page. A rename shows in the redline. */
        el("p", { class: "sec-meta" }, amTag(r.kind === "technical" && r.status === "edited" ? "technical" : r.status),
          o ? el("a", { href: D.meta.pdf + "#page=" + o.p1, target: "_blank", rel: "noopener" }, "Sept. 30 " + S.formatPages(o.p1, o.p2)) : null,
          n ? el("a", { href: A["new"].pdf + "#page=" + n.p1, target: "_blank", rel: "noopener" }, "Nov. 7 " + S.formatPages(n.p1, n.p2)) : null,
          D.passed && D.passed.pages[r.id] ? el("a", { href: D.passed.pdf + "#page=" + D.passed.pages[r.id][0], target: "_blank", rel: "noopener" }, "Passed " + S.formatPages(D.passed.pages[r.id][0], D.passed.pages[r.id][1])) : null,
          o ? el("a", { href: secHref(o.n) }, "September version") : null),
        o ? compareLinks(o.n) : null,
        r.status !== "dropped" ? pendingNote(null, r.n) : null,
        origin ? el("section", { class: "sec-part", "aria-labelledby": "h-am-origin" },
          el("h2", { id: "h-am-origin" }, "Source bill"),
          el("p", null, ext(origin.url, origin.bill + ", " + origin.name), ". Introduced " + S.formatDate(origin.introduced) + " by " + origin.sponsor +
            (origin.cosponsors.length ? " with " + origin.cosponsors.join(", ") : "") + "."),
          origin.note ? el("p", { class: "note" }, origin.note) : null,
          origin.related ? el("p", { class: "where" }, "Senate companion: ", ext(origin.related.url, origin.related.bill), ", " + origin.related.sponsor +
            (origin.related.cosponsors.length ? " with " + origin.related.cosponsors.join(", ") : "") + ", introduced " + S.formatDate(origin.related.introduced) + ".") : null) : null,
        el("section", { class: "sec-part machine", "aria-labelledby": "h-am-what" },
          el("h2", { id: "h-am-what" }, r.status === "new" ? "What it does" : "What changed", el("span", { class: "credit-inline" }, "AI-written")),
          el("ul", { class: "points" }, r.points.map((p) => el("li", null, p.t, " ", amCite(A, p.side, p.c))))),
        ownerLine(r.id, true),
        passedBlock(r.id),
        r.sponsor_summary ? el("section", { class: "sec-part", "aria-labelledby": "h-am-spon" },
          el("h2", { id: "h-am-spon" }, "Sponsors' description"),
          el("ul", { class: "plain-list" }, r.sponsor_summary.map((b) => el("li", null, b))),
          el("p", { class: "where" }, ext(A.summary_source.url, A.summary_source.publisher + ", summary of changes"), ", " + S.formatDate(A.summary_source.date))) : null,
        reactions.length ? el("section", { class: "sec-part", "aria-labelledby": "h-am-react" },
          el("h2", { id: "h-am-react" }, "Reactions"),
          el("ul", { class: "am-reactions" }, reactions.map((x) => reactionItem(A, x, false)))) : null,
        el("section", { class: "sec-part", "aria-labelledby": "h-am-red" },
          el("h2", { id: "h-am-red" }, "Redline", el("span", { class: "row-count" },
            hunks.length ? hunks.length + (hunks.length === 1 ? " edit · " : " edits · ") : null, el("del", null, "struck"), " ", el("ins", null, "inserted"))),
          renamed ? el("p", { class: "hunk-text am-heading-red" }, "Sec. ",
            o.n !== n.n ? [el("del", null, o.n), " ", el("ins", null, n.n)] : n.n, ". ",
            o.h !== n.h ? [el("del", null, o.h), " ", el("ins", null, n.h)] : n.h) : null,
          hunks.length ? [redline, more] : null,
          r.text ? wholeRedline(r.text, A["new"].pdf, "ins") : null,
          r.old_text ? wholeRedline(r.old_text, D.meta.pdf, "del") : null,
          !hunks.length && !r.text && !r.old_text ? el("p", null, "Only the heading or number changed.") : null),
        stepDock(sectionArrows(prev && "#/amendments/sec/" + prev.id, next && "#/amendments/sec/" + next.id, "changed section"),
          hunks.length > 1 ? hunkArrows(() => { if (more && more.isConnected) more.click(); }) : null),
        el("nav", { class: "pager", "aria-label": "Neighboring changes" },
          prev ? el("a", { href: "#/amendments/sec/" + prev.id, rel: "prev" }, "Previous: Sec. " + prev.n + ". " + prev.h) : el("span"),
          next ? el("a", { href: "#/amendments/sec/" + next.id, rel: "next" }, "Next: Sec. " + next.n + ". " + next.h) : el("span"))))];
  }

  /* On a September section page: what the substitute did to it. */
  function amendNote(n) {
    const ix = D.amend_index;
    const hit = ix && ix.sections[n];
    if (!hit) return null;
    if (hit.status === "unchanged") return el("p", { class: "am-note" }, "Unchanged in the " + S.formatDate(ix.date) + " substitute.");
    const verb = { edited: "edits", dropped: "drops", moved: "renumbers" }[hit.status];
    return el("p", { class: "am-note" }, "The " + S.formatDate(ix.date) + " substitute " + verb + " this section" + (hit.status === "moved" ? " as Sec. " + hit.n : "") + ". ",
      el("a", { href: "#/amendments/sec/" + hit.id }, "See the changes"));
  }

  /* S. 5848 amends the law; on a section page, what it would change there and its text. */
  function pendingFor(law) {
    return D.s5848 ? D.s5848.changes.filter((c) => c.sections.indexOf(law) >= 0) : [];
  }
  function pendingChanges(n) {
    const hit = D.amend_index && D.amend_index.sections[n];
    return pendingFor(hit && hit.n ? hit.n : n);
  }
  const subId = (id) => id.replace(/^([a-z])/, "($1)");
  function pendingNote(n, law) {
    const list = law ? pendingFor(law) : pendingChanges(n);
    if (!list.length) return null;
    const P = D.s5848;
    return el("details", { class: "am-note pending" },
      el("summary", null, P.status_text + " It " + P.verb + " this section: " + list.map((c) => "section 1" + subId(c.id)).join(", ") + "."),
      list.map((c) => el("div", { class: "pending-change" },
        el("p", null, el("strong", null, subId(c.id) + " " + c.heading + ". "), c.note, el("span", { class: "credit-inline" }, "AI-written")),
        el("blockquote", { class: "pending-text" }, c.text))),
      el("p", null, ext(P.source.url, P.source.label)));
  }

  /* ---------- router ---------- */

  const TITLES = { overview: "Overview", issues: "Key issues", bill: "BAAJA", compare: "Compare", amendments: "Amendments", communities: "Communities", datacenters: "Data centers", speed: "Research on project delays", timeline: "Timeline", positions: "Positions", votes: "Votes", agencies: "Agencies", implementation: "Implementation", deadlines: "Deadlines", people: "People", media: "Coverage", method: "Method" };
  // Page URLs stay independent of the navigation groups. Keep sibling links in
  // the DOM while switching pages so keyboard focus survives content updates.
  // Defined in index.html, which draws the menu before first paint.
  const GROUPS = window.PR_GROUPS;
  const sectionNav = document.getElementById("section-nav");
  // Ordinary links work without JavaScript; enhance them with the interactive routes.
  // A grouped tab opens its first page; Key issues has no page of its own.
  document.querySelectorAll(".tabs [data-tab]").forEach(a => { a.href = "#/" + (GROUPS[a.dataset.tab] ? GROUPS[a.dataset.tab][0][0] : a.dataset.tab); });
  function markTab(tab) {
    const parent = tab;
    const group = Object.keys(GROUPS).find(k => GROUPS[k].some(([page]) => page === parent));
    document.querySelectorAll(".masthead [data-tab]").forEach(a => {
      if (a.dataset.tab === (group || tab)) a.setAttribute("aria-current", group ? "location" : "page");
      else a.removeAttribute("aria-current");
    });
    const wasHidden = sectionNav.hidden;
    sectionNav.hidden = !group;
    if (!group) { if (!wasHidden) pinMasthead(); return; }
    sectionNav.setAttribute("aria-label", document.querySelector('.tabs [data-tab="' + group + '"]').textContent + " pages");
    if (sectionNav.dataset.group !== group) {
      sectionNav.dataset.group = group;
      fill(sectionNav, GROUPS[group].map(([key, name]) => el("a", { href: "#/" + key }, name)));
    }
    // Measure once the row is filled, or the pinned height misses it until the next resize (Codex, PR 16).
    if (wasHidden) pinMasthead();
    for (const a of sectionNav.querySelectorAll("a")) {
      if (a.hash === "#/" + parent) a.setAttribute("aria-current", parent === tab ? "page" : "location");
      else a.removeAttribute("aria-current");
    }
  }
  let lastPath = null;

  function route() {
    const hash = location.hash.replace(/^#\/?/, "");
    const parts = hash.split("/").map((p) => { try { return decodeURIComponent(p); } catch (e) { return p; } });
    const tab = TITLES[parts[0]] ? parts[0] : "overview";
    markTab(tab);
    let nodes;
    let keepScroll = false;
    const needMedia = MEDIA_PAGES.indexOf(tab) >= 0 && !D.media;
    if ((RESEARCH_PAGES.indexOf(tab) >= 0 && !D.timeline) || needMedia) {
      // Render once the data arrives; lastPath stays unset so a linked event still opens.
      fill(view, loading("Loading"));
      Promise.all([ensureNews(), needMedia ? ensureMedia() : null]).then(() => { if (location.hash.replace(/^#\/?/, "").split("/")[0] === tab) route(); })
        .catch((err) => { if (location.hash.replace(/^#\/?/, "").split("/")[0] === tab) fill(view, failure(err, "The timeline, people and coverage")); });
      return;
    }
    if (tab === "amendments" && !window.PR_AMEND) {
      fill(view, loading("Loading"));
      ensureAmend().then(() => { if (location.hash.replace(/^#\/?/, "").split("/")[0] === tab) route(); })
        .catch((err) => { if (location.hash.replace(/^#\/?/, "").split("/")[0] === tab) fill(view, failure(err, "The amendments")); });
      return;
    }
    const impl = tab === "implementation" || tab === "deadlines" || tab === "agencies";
    // An agency page used to live at #/implementation/<agency>; section numbers are digits.
    if (tab === "implementation" && parts[1] && !/^\d+$/.test(parts[1])) { location.replace("#/agencies/" + parts[1]); return; }
    if (impl && !window.PR_AGENCIES) {
      fill(view, loading("Loading"));
      ensureAgencies().then(() => { if (location.hash.replace(/^#\/?/, "").split("/")[0] === tab) route(); })
        .catch((err) => { if (location.hash.replace(/^#\/?/, "").split("/")[0] === tab) fill(view, failure(err, "The agencies")); });
      return;
    }
    if (tab === "implementation") { if (parts[1]) { impState.q = parts[1]; impState.preset = null; impState.fromLink = true; } else if (impState.fromLink) { impState.q = ""; impState.fromLink = false; } nodes = renderImplTable(window.PR_AGENCIES, "sections"); }
    else if (tab === "deadlines") nodes = renderImplTable(window.PR_AGENCIES, "deadlines");
    else if (tab === "agencies") nodes = renderAgencies(parts[1]);
    else if (tab === "amendments") { nodes = parts[1] === "sec" ? renderAmendSection(parts[2]) : renderAmendments(); keepScroll = parts[1] === "reactions"; }
    else if (tab === "bill" && parts[1] === "sec") { nodes = renderSection(parts[2], parts[3], parts[4]); keepScroll = Boolean(parts[3]); }
    else if (tab === "bill" && parts[1] === "search") nodes = renderSearch(parts.slice(2).join("/"));
    else if (tab === "bill") nodes = renderBillIndex();
    else if (tab === "compare") { nodes = renderCompare(parts[1]); keepScroll = Boolean(parts[2]); }
    else if (tab === "communities") nodes = renderCommunities(parts[1]);
    else if (tab === "issues") { location.replace("#/datacenters"); return; }
    else if (tab === "datacenters") nodes = renderDataCenters();
    else if (tab === "speed") nodes = renderSpeed();
    else if (tab === "timeline") {
      /* Arriving at a linked event clears filters that could hide it; later filter changes still apply. */
      if (parts[2] && location.hash !== lastPath) { tlBranch = "all"; tlTopic = "all"; tlMilestones = false; }
      nodes = renderTimeline(parts[1], parts[2]); keepScroll = Boolean(lastPath && lastPath.indexOf("#/timeline") === 0); }
    else if (tab === "people") {
      /* #/people/<inside|outside>/<stance>/<sector>, linked from the Positions sector table, sets the filters on arrival. */
      if (parts[1] && location.hash !== lastPath) {
        pplSide = parts[1] === "outside" ? "outside" : "inside";
        pplStance = STANCE[parts[2]] ? parts[2] : "all";
        pplSector = SECTORS[parts[3]] ? parts[3] : "all";
        pplLimit = PEOPLE_PAGE;
      }
      nodes = renderPeople(); }
    else if (tab === "positions" && parts[1] === "votes") { location.replace("#/votes"); return; }
    else if (tab === "positions") { nodes = renderPositions(); keepScroll = parts[1] === "estimates"; }
    else if (tab === "votes") { nodes = renderVotes(); keepScroll = parts[1] === "senate"; }
    else if (tab === "media") nodes = renderMedia();
    else if (tab === "method") nodes = renderMethod();
    else nodes = renderOverview();
    fill(view, nodes);
    view.className = "view view-" + tab;
    pruneMore(view);
    if (tab === "bill" && parts[1] === "sec") jumpRow(view.querySelector(".sec-links") || view.querySelector(".sec-meta"));
    else if (tab === "positions") jumpRow(view.querySelector(".lede"), [
      D.amend_index ? el("a", { href: "#/amendments/reactions" }, "Substitute reactions") : null,
      D.votes && D.votes.roll_calls.length ? el("a", { href: "#/votes/senate" }, "Senate votes") : null]);
    else if (tab === "people" || tab === "timeline" || tab === "communities" || (tab === "amendments" && parts[1] !== "sec")) jumpRow(view.querySelector(".lede"));
    if (tab === "timeline") {
      const target = tlRefocus && view.querySelector(tlRefocus);
      if (target && lastPath && lastPath.indexOf("#/timeline") === 0) target.focus({ preventScroll: true });
    }
    if (tab === "amendments" && parts[1] === "reactions" && location.hash !== lastPath) {
      const h = document.getElementById("h-am-react");
      if (h) requestAnimationFrame(() => h.scrollIntoView({ block: "start" }));
    }
    /* #/votes/senate, linked from the Overview and the Amendments page, lands on the roll calls below the House block. */
    if (tab === "votes" && parts[1] === "senate" && location.hash !== lastPath) {
      const h = document.getElementById("h-votes");
      if (h) requestAnimationFrame(() => h.scrollIntoView({ block: "start" }));
    }
    /* #/positions/estimates, linked from the Overview, lands on that section. (#/positions/votes redirects to #/votes.) */
    if (tab === "positions" && parts[1] === "estimates" && location.hash !== lastPath) {
      const h = document.getElementById("h-" + parts[1]);
      if (h) requestAnimationFrame(() => h.scrollIntoView({ block: "start" }));
    }
    if (tab === "compare" && parts[2]) {
      const row = document.getElementById("row-" + parts[2]);
      if (row) {
        row.classList.add("target");
        const t = row.querySelector(".row-toggle");
        if (t && t.getAttribute("aria-expanded") !== "true") t.click();
        const bar = view.querySelector(".filters");
        const cover = masthead.offsetHeight + parseInt(masthead.style.top || "0", 10) + (bar ? bar.offsetHeight : 0);
        window.scrollTo(0, row.getBoundingClientRect().top + window.scrollY - cover - 8);
      }
    }
    const h1 = view.querySelector("h1");
    document.title = (h1 && tab !== "overview" ? h1.firstChild.textContent + " · " : "") + "Permitting Reform";
    const path = location.hash;
    if (path !== lastPath && !keepScroll) window.scrollTo(0, 0);
    if (tab === "timeline" && parts[2] && path !== lastPath) openEvent(parts[2], Boolean(tlRefocus));
    tlRefocus = null;
    lastPath = path;
  }

  /* The shared header (shell.css) scrolls away; the tabs stay pinned. --pinned is the height left on screen. */
  const masthead = document.querySelector(".masthead");
  function pinMasthead() {
    const row = masthead.querySelector(".masthead-top");
    const top = row ? row.offsetHeight : 0;
    masthead.style.top = -top + "px";
    document.documentElement.style.setProperty("--pinned", (masthead.offsetHeight - top) + "px");
  }
  PHONE.addEventListener("change", () => {
    route();
  });
  let resizeFrame = 0;
  window.addEventListener("resize", () => {
    pinMasthead();
    clearTimeout(resizeFrame);
    resizeFrame = setTimeout(() => pruneMore(view), 120);
  });
  pinMasthead();
  document.querySelectorAll(".tabs a").forEach((a) => a.addEventListener("click", () => {
    if (a.getAttribute("href") === location.hash) window.scrollTo(0, 0);
  }));

  document.addEventListener("keydown", (ev) => {
    const tag = (ev.target.tagName || "").toLowerCase();
    const input = document.getElementById("search-input");
    if (ev.key === "/" && input && tag !== "input" && tag !== "textarea" && !ev.metaKey && !ev.ctrlKey) {
      ev.preventDefault();
      input.focus();
    }
  });

  /* Theme: the system's unless the reader picks one; the choice lasts for the session. */
  const toggle = document.getElementById("theme-toggle");
  function paintToggle() {
    toggle.textContent = document.documentElement.getAttribute("data-theme") === "dark" ? "Light theme" : "Dark theme";
  }
  toggle.addEventListener("click", () => {
    const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    try { sessionStorage.setItem("pr-theme", next); } catch (e) { /* not persisted */ }
    paintToggle();
  });
  paintToggle();

  const asof = document.getElementById("footer-asof");
  if (asof) asof.textContent = "Data as of " + S.formatDate(D.meta.as_of);

  window.addEventListener("hashchange", route);
  route();
})();
