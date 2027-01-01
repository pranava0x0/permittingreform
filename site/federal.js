/* The federal project list (tools/federal_projects.py writes the page and data/federal/*.json). The page holds the
   newest rows. A search, a filter or "Show more" loads the data files and this script draws the list from them.
   Every filter is in the URL (?phase=&agency=&state=&status=&source=&kind=&q=). */
(function () {
  "use strict";
  var list = document.querySelector(".plist");
  var form = document.querySelector(".filters");
  if (!list || !form) return;
  var STEP = 50;
  var params = new URLSearchParams(location.search);
  var chips = Array.prototype.slice.call(document.querySelectorAll(".fchips .chip"));
  var count = document.querySelector("[data-count]");
  var clear = document.querySelector("[data-clear]");
  var more = document.querySelector("[data-more]");
  var toggle = form.querySelector(".f-toggle");
  var selects = ["agency", "state", "status", "source", "kind"];
  var keys = selects.concat("phase", "q");
  var first = list.innerHTML;
  var limit = 0;
  var turn = 0;
  var ix = null;
  var files = {};
  var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

  function get(name) {
    if (!files[name]) {
      files[name] = fetch("data/federal/" + name + ".json").then(function (r) {
        if (!r.ok) throw new Error(name + ".json: HTTP " + r.status);
        return r.json();
      });
      files[name].catch(function () { delete files[name]; });
    }
    return files[name];
  }
  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;" }[c]; });
  }
  function when(d) {
    var p = String(d).split("-");
    return p.length < 3 ? p[0] : MONTHS[p[1] - 1] + " " + (+p[2]) + ", " + p[0];
  }
  function span(p) {
    if (!p[4]) return "No date listed";
    return !p[3] || p[3] === p[4] ? when(p[4]) : when(p[3]) + " to " + when(p[4]);
  }
  function where(p) {
    var s = p[2] ? p[2].split(" ") : [];
    return s.length === 1 ? ix.states[s[0]] : s.length ? s.length + " states" : "No state listed";
  }
  function url(r) {
    return r[4].indexOf("http") === 0 ? r[4] : ix.urls[r[0]] + (r[0] === ix.own ? r[1] : r[4]);
  }
  function records(p) {
    return "<ul class=\"recs\">" + p[8].map(function (r) {
      return "<li><a href=\"" + esc(url(r)) + "\">" + esc(r[5] || ix.kinds[r[2]] + " " + r[1]) + "</a> <span>" + esc(ix.sources[r[0]]) +
        (r[3] ? " · " + when(r[3]) : "") + "</span></li>";
    }).join("") + "</ul>";
  }
  function row(p) {
    return "<li class=\"prow\"><details><summary><span class=\"pt\">" + esc(p[0]) + "</span><span class=\"pm\">" + esc(where(p)) + " · " +
      esc(ix.agencies[p[1]]) + "</span><span class=\"next\">" + span(p) + "</span><span class=\"st\">" + ix.words[p[6]] +
      "</span></summary><div class=\"pbody\">" + records(p) + "</div></details></li>";
  }

  function setParam(key, value) {
    if (value) params.set(key, value); else params.delete(key);
    var q = params.toString();
    history.replaceState(null, "", location.pathname + (q ? "?" + q : "") + location.hash);
  }
  function say(text) { count.textContent = text; count.parentNode.hidden = false; }

  function draw(f, picked, parts) {
    var agency = ix.agencies.indexOf(f.agency), phase = ix.phases.indexOf(f.phase), status = ix.statuses.indexOf(f.status);
    var source = f.source ? form.elements.source.selectedOptions[0].textContent.replace(/ \([\d,]+\)$/, "") : "";
    source = source ? ix.sources.indexOf(source) : -1;
    var words = f.q.toLowerCase().split(/\s+/).filter(Boolean);
    var hits = [];
    parts.forEach(function (part) {
      part.forEach(function (p) {
        if (f.phase && p[5] !== phase || f.agency && p[1] !== agency || f.status && p[6] !== status || f.kind && (f.kind === "plan") !== !!p[7] ||
          f.state && (" " + p[2] + " ").indexOf(" " + f.state + " ") < 0 || f.source && !p[8].some(function (r) { return r[0] === source; })) return;
        if (words.length) {
          var text = p._t || (p._t = (p[0] + " " + ix.agencies[p[1]] + " " + p[8].map(function (r) { return r[1]; }).join(" ")).toLowerCase());
          if (!words.every(function (w) { return text.indexOf(w) >= 0; })) return;
        }
        hits.push(p);
      });
    });
    hits.sort(function (a, b) { var x = String(a[4] || ""), y = String(b[4] || ""); return x < y ? 1 : x > y ? -1 : 0; });
    var chip = chips.filter(function (c) { return c.dataset.phase === f.phase; })[0];
    var total = picked ? hits.length : +chip.dataset.n;  // with only a date chip on, not every file is loaded
    list.innerHTML = hits.slice(0, limit).map(row).join("");
    more.hidden = hits.length <= limit;
    say(total.toLocaleString("en-US") + (total === 1 ? " project" : " projects"));
    if (!picked && !f.phase) count.parentNode.hidden = true;
  }

  function apply() {
    var f = {}, mine = ++turn;
    keys.forEach(function (k) { f[k] = (params.get(k) || "").trim(); });
    if (!chips.some(function (c) { return c.dataset.phase === f.phase; })) f.phase = "";  // an address with an unknown date filter
    chips.forEach(function (c) {
      if (c.dataset.phase === f.phase) c.setAttribute("aria-current", "true"); else c.removeAttribute("aria-current");
    });
    selects.concat("q").forEach(function (k) { if (form.elements[k].value.trim() !== f[k]) form.elements[k].value = f[k]; });
    var picked = selects.concat("q").some(function (k) { return f[k]; });
    if (selects.some(function (k) { return f[k]; })) openFilters(true);
    if (!picked && !f.phase && !limit) {
      list.innerHTML = first;
      count.parentNode.hidden = true;
      more.hidden = false;
      return;
    }
    limit = limit || STEP;
    say("Loading");
    get("index").then(function (d) {
      ix = d;
      var need = f.phase && f.phase !== "before" ? d.files.slice(0, 1) : picked ? d.files : d.files.slice(0, 2);
      return Promise.all(need.map(get));
    }).then(function (parts) {
      if (mine === turn) draw(f, picked, parts);
    }).catch(function (err) {
      console.error(err);
      if (mine === turn) say("The list did not load");
    });
  }

  function openFilters(open) {
    form.classList.toggle("open", open);
    toggle.setAttribute("aria-expanded", open ? "true" : "false");
  }
  chips.forEach(function (c) {
    c.addEventListener("click", function (ev) {
      ev.preventDefault();
      setParam("phase", c.dataset.phase);
      limit = 0;
      apply();
    });
  });
  var wait = 0;
  form.addEventListener("input", function (ev) {
    if (keys.indexOf(ev.target.name) < 0) return;
    setParam(ev.target.name, ev.target.value);
    limit = 0;
    clearTimeout(wait);
    wait = setTimeout(apply, ev.target.name === "q" ? 200 : 0);
  });
  form.addEventListener("submit", function (ev) { ev.preventDefault(); });
  toggle.hidden = false;
  toggle.addEventListener("click", function () { openFilters(!form.classList.contains("open")); });
  clear.addEventListener("click", function () { keys.forEach(function (k) { params.delete(k); }); setParam("q", ""); limit = 0; apply(); });
  more.addEventListener("click", function () { limit = (limit || STEP) + (limit ? STEP : 0); apply(); });
  apply();
})();
