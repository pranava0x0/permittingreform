/* The Projects page (tools/project_list.py writes it): status chips, search and three selects filter one list, and
   a row that opens fills in its reviews and steps from data/projects-open.json, fetched once, the first time.
   Every filter is in the URL (?status=&agency=&state=&clock=&q=), and #p-<id> opens one project. */
(function () {
  "use strict";
  var list = document.querySelector(".plist");
  if (!list) return;
  var params = new URLSearchParams(location.search);
  var rows = Array.prototype.slice.call(list.querySelectorAll(".prow"));
  var form = document.querySelector(".filters");
  var chips = Array.prototype.slice.call(document.querySelectorAll(".fchips .chip"));
  var count = document.querySelector("[data-count]");
  var clear = document.querySelector("[data-clear]");
  var showAll = document.querySelector("[data-show-all]");
  var ftoggle = form.querySelector(".f-toggle");
  var expanded = false;
  var keys = ["status", "agency", "state", "clock", "q"];
  var selects = ["agency", "state", "clock"];
  rows.forEach(function (r) {
    r._text = (r.querySelector("summary").textContent + " " + r.dataset.text).toLowerCase();
  });

  function setParam(key, value) {
    if (value) params.set(key, value); else params.delete(key);
    var q = params.toString();
    history.replaceState(null, "", location.pathname + (q ? "?" + q : "") + location.hash);
  }

  function apply() {
    var f = {};
    keys.forEach(function (k) { f[k] = params.get(k) || ""; });
    var active = keys.some(function (k) { return f[k]; });
    var q = f.q.toLowerCase().trim();
    var shown = 0;
    rows.forEach(function (r) {
      var ok = (!f.status || r.dataset.status === f.status) && (!f.agency || r.dataset.agency === f.agency) &&
        (!f.state || r.dataset.state === f.state) && (!f.clock || r.dataset.clock === f.clock) &&
        (!q || r._text.indexOf(q) !== -1);
      if (ok) shown += 1;
      r.hidden = !ok || (!active && !expanded && r.hasAttribute("data-more"));
    });
    count.textContent = shown + " of " + rows.length;
    count.parentNode.hidden = !active;
    showAll.hidden = active || expanded;
    chips.forEach(function (c) {
      if (c.dataset.status === f.status) c.setAttribute("aria-current", "true"); else c.removeAttribute("aria-current");
    });
    if (selects.some(function (k) { return f[k]; })) openFilters(true);
    selects.concat("q").forEach(function (k) { if (form.elements[k].value !== f[k]) form.elements[k].value = f[k]; });
  }

  function openFilters(open) {
    form.classList.toggle("open", open);
    ftoggle.setAttribute("aria-expanded", open ? "true" : "false");
  }

  chips.forEach(function (c) {
    c.addEventListener("click", function (ev) {
      ev.preventDefault();
      setParam("status", params.get("status") === c.dataset.status ? "" : c.dataset.status);
      apply();
    });
  });
  form.addEventListener("input", function (ev) {
    if (keys.indexOf(ev.target.name) < 0) return;
    setParam(ev.target.name, ev.target.value);
    apply();
  });
  form.addEventListener("submit", function (ev) { ev.preventDefault(); });
  ftoggle.hidden = false;
  ftoggle.addEventListener("click", function () { openFilters(!form.classList.contains("open")); });
  clear.addEventListener("click", function () { keys.forEach(function (k) { params.delete(k); }); setParam("q", ""); apply(); });
  showAll.addEventListener("click", function () { expanded = true; apply(); });

  // ------------------------------------------------------------ a row's steps
  var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  var STEP = { d: ["s-ok", "Done"], l: ["s-late", "Overdue"], s: ["s-soon", "Due soon"], u: ["s-idle", "Scheduled"],
    p: ["s-idle", "Paused"], n: ["s-idle", "No date"], r: ["s-idle", "Not recorded"] };
  var CLOCK = { overdue: ["s-late", "Past the limit"], missed: ["s-late", "Limit missed"], running: ["s-idle", "Inside the limit"],
    met: ["s-ok", "Limit met"], ended: ["s-idle", "Review ended"] };
  var REVIEW = { eis: "impact statement", ea: "environmental assessment" };
  var data = null;
  var loading = null;

  function load() {
    if (!loading) {
      loading = fetch("data/projects-open.json").then(function (r) {
        if (!r.ok) throw new Error("projects-open.json: HTTP " + r.status);
        return r.json();
      }).then(function (d) { data = d; return d; });
      loading.catch(function (err) { loading = null; console.error(err); });
    }
    return loading;
  }
  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;" }[c]; });
  }
  function date(iso) {
    var p = iso.split("-");
    return "<time datetime=\"" + iso + "\">" + MONTHS[p[1] - 1] + " " + (+p[2]) + ", " + p[0] + "</time>";
  }
  function render(rec) {
    var out = "";
    if (rec.s) out += "<p class=\"plead\">A state agency leads this review: " + esc(rec.s) + ".</p>";
    if (rec.c) {
      var c = rec.c, w = CLOCK[c[4]] || ["s-idle", c[4]];
      var pct = Math.min(c[3] / c[2] * 100, 100).toFixed(1);
      out += "<div class=\"pclock " + w[0] + "\"><p class=\"pc-h\">2023 limit for the " + (REVIEW[c[0]] || "review") + ": " + esc(c[1]) +
        "</p><div class=\"meter\" role=\"img\" aria-label=\"" + c[3] + " of " + c[2] + " days used\"><i style=\"width:" + pct + "%\"></i></div>" +
        "<p class=\"pc-f\"><b>" + c[3] + " of " + c[2] + " days</b> <span class=\"st\">" + w[1] + "</span></p>" +
        "<p class=\"pc-d\">From " + date(c[5]) + ", due " + date(c[6]) + "</p></div>";
    }
    rec.r.forEach(function (rv) {
      var steps = rv[2].map(function (s) {
        var w = STEP[s[3]] || STEP.n;
        var when = s[2] ? date(s[2]) : "";
        var planned = s[1] ? "<s><span class=\"vh\">Planned </span>" + date(s[1]) + "</s> " : "";
        return "<li class=\"pstep " + w[0] + "\"><span class=\"sn\">" + esc(s[0]) + "</span><span class=\"sd\">" + planned + when +
          "</span><span class=\"st\">" + w[1] + "</span></li>";
      }).join("");
      out += "<section class=\"prev\"><h3>" + esc(rv[0]) + " <span>" + esc(rv[1]) + "</span></h3><ol>" + steps + "</ol></section>";
    });
    if (rec.u && rec.u.length) {
      var unknown = rec.u.map(function (x) {
        var reported = x[4] ? Object.keys(x[4]).map(function (key) {
          return ({datetime: "Reported completion", target: "Agency target", baseline: "Original plan"}[key]) + ": " + esc(x[4][key]);
        }).join("; ") : "";
        return "<li><span>" + esc(x[0]) + "</span>: <strong>" + esc(x[1]) + "</strong>" +
          " <small>Source " + esc(x[2]) + (x[3] ? "; action " + esc(x[3]) : "") + "</small>" + (reported ? "<p>Source also reports: " + reported + "</p>" : "") + "</li>";
      }).join("");
      out += "<details class=\"undated-evidence\"><summary>" + rec.u.length + " source rows outside the dated timeline</summary>" +
        "<p>These rows are outside the scored timeline. Unknown dates do not establish completion, delay or a missed deadline. Not applicable is the source's designation.</p><ul>" + unknown + "</ul></details>";
    }
    if (!rec.r.length) out +=  "<p class=\"empty\">No dated step available for scoring.</p>";
    return out;
  }
  function fill(details) {
    var body = details.querySelector(".pbody");
    if (!body || body.dataset.filled) return;
    var link = body.innerHTML;
    load().then(function (d) {
      var rec = d.projects[body.dataset.pid];
      if (!rec) throw new Error("projects-open.json has no project " + body.dataset.pid);
      body.innerHTML = render(rec) + link;
      body.dataset.filled = "1";
    }).catch(function (err) {
      console.error(err);
      body.innerHTML = "<p class=\"empty\">The steps did not load.</p>" + link;
    });
  }
  list.addEventListener("toggle", function (ev) {
    if (ev.target.open) fill(ev.target);
  }, true);

  function onHash() {
    var el = location.hash.indexOf("#p-") === 0 && document.getElementById(location.hash.slice(1));
    if (!el) return;
    el.parentNode.hidden = false;
    el.open = true;  // site/shell.js may have opened it already, before the toggle listener existed
    fill(el);
    el.scrollIntoView();
  }
  window.addEventListener("hashchange", onHash);
  apply();
  onHash();
})();
