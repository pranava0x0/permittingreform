// Mockup behaviour, shared by the three directions: theme switch, the Agencies arrangement, project filters.
// Every view is a URL: ?theme=, ?by=, ?status=&agency=&state=&sector=&q=
(function () {
  "use strict";
  var root = document.documentElement;
  var params = new URLSearchParams(location.search);

  function setParam(key, value) {
    if (value) params.set(key, value); else params.delete(key);
    var q = params.toString();
    history.replaceState(null, "", location.pathname + (q ? "?" + q : "") + location.hash);
  }

  // Theme: follows the system until the reader picks one.
  var toggle = document.querySelector("[data-theme-toggle]");
  function isDark() {
    if (root.dataset.theme) return root.dataset.theme === "dark";
    // Board is drawn dark first, so it stays dark until the reader picks light.
    return root.dataset.direction === "board" || matchMedia("(prefers-color-scheme: dark)").matches;
  }
  function labelToggle() { if (toggle) toggle.textContent = isDark() ? "Light theme" : "Dark theme"; }
  if (toggle) {
    toggle.addEventListener("click", function () {
      root.dataset.theme = isDark() ? "light" : "dark";
      try { localStorage.setItem("mock-theme", root.dataset.theme); } catch (x) { /* file:// may refuse storage */ }
      labelToggle();
    });
    labelToggle();
  }
  // Carry a ?theme= choice across the mock's own links so a themed walk-through stays themed.
  if (params.get("theme")) {
    document.querySelectorAll('a[href$=".html"], a[href*=".html#"]').forEach(function (a) {
      var parts = a.getAttribute("href").split("#");
      a.setAttribute("href", parts[0] + "?theme=" + params.get("theme") + (parts[1] ? "#" + parts[1] : ""));
    });
  }

  // Agencies: by date or by agency.
  var seg = document.querySelector(".seg");
  if (seg) {
    var panes = { date: document.getElementById("by-date"), agency: document.getElementById("by-agency") };
    var show = function (by) {
      Object.keys(panes).forEach(function (k) { panes[k].hidden = k !== by; });
      seg.querySelectorAll("a").forEach(function (a) {
        if (a.dataset.by === by) a.setAttribute("aria-current", "true"); else a.removeAttribute("aria-current");
      });
    };
    seg.addEventListener("click", function (ev) {
      var a = ev.target.closest("a[data-by]");
      if (!a) return;
      ev.preventDefault();
      setParam("by", a.dataset.by === "date" ? "" : a.dataset.by);
      show(a.dataset.by);
    });
    show(params.get("by") === "agency" ? "agency" : "date");
    // A link to one deadline opens the date group that holds it.
    if (location.hash.indexOf("#d-") === 0) {
      var target = document.getElementById(location.hash.slice(1));
      var group = target && target.closest("details");
      if (group) { group.open = true; target.scrollIntoView(); }
    }
  }

  // Projects: status chips, search and three selects filter one list.
  var list = document.querySelector(".plist");
  if (list) {
    var rows = Array.prototype.slice.call(list.querySelectorAll(".prow"));
    var form = document.querySelector(".filters");
    var chips = document.querySelectorAll(".chip");
    var count = document.querySelector("[data-count]");
    var clear = document.querySelector("[data-clear]");
    var showAll = document.querySelector("[data-show-all]");
    var expanded = false;
    var keys = ["status", "agency", "state", "sector", "q"];
    var apply = function () {
      var f = {};
      keys.forEach(function (k) { f[k] = params.get(k) || ""; });
      var active = keys.some(function (k) { return f[k]; });
      var q = f.q.toLowerCase();
      var shown = 0;
      rows.forEach(function (r) {
        var ok = (!f.status || r.dataset.status === f.status) && (!f.agency || r.dataset.agency === f.agency) &&
          (!f.state || r.dataset.state === f.state) && (!f.sector || r.dataset.sector === f.sector) &&
          (!q || r.dataset.text.indexOf(q) !== -1);
        if (ok) shown += 1;
        r.hidden = !ok || (!active && !expanded && r.hasAttribute("data-more"));
      });
      count.textContent = "Showing " + shown + " of " + rows.length;
      clear.hidden = !active;
      showAll.hidden = active || expanded;
      chips.forEach(function (c) {
        if (c.dataset.status === f.status) c.setAttribute("aria-current", "true"); else c.removeAttribute("aria-current");
      });
      if (f.agency || f.state || f.sector) { form.classList.add("open"); form.querySelector(".f-toggle").setAttribute("aria-expanded", "true"); }
      ["agency", "state", "sector", "q"].forEach(function (k) { form.elements[k].value = f[k]; });
    };
    chips.forEach(function (c) {
      c.addEventListener("click", function (ev) {
        ev.preventDefault();
        setParam("status", params.get("status") === c.dataset.status ? "" : c.dataset.status);
        apply();
      });
    });
    form.addEventListener("input", function (ev) { setParam(ev.target.name, ev.target.value); apply(); });
    var ftoggle = form.querySelector(".f-toggle");
    ftoggle.addEventListener("click", function () {
      var open = form.classList.toggle("open");
      ftoggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
    form.addEventListener("submit", function (ev) { ev.preventDefault(); });
    clear.addEventListener("click", function () { keys.forEach(function (k) { params.delete(k); }); setParam("q", ""); apply(); });
    showAll.addEventListener("click", function () { expanded = true; apply(); });
    apply();
  }
})();
