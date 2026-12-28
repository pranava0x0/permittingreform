/* The generated pages: the theme button, opening the date group a link points into, and "in N days" on the
   reader's day (the pages carry the build day's wording; tools/pages.py rel() is the same rule).
   The interactive tracker (tracker.html) runs its own theme button in app.js and does not load this file. */
function relDays(n) {
  "use strict";
  if (n === 0) return "today";
  if (n === 1) return "tomorrow";
  if (n === -1) return "yesterday";
  var a = Math.abs(n);
  var span = a >= 365 ? (a / 365).toFixed(1) + " years" : a + " days";
  return n > 0 ? "in " + span : span + " ago";
}
if (typeof module !== "undefined") module.exports = { relDays: relDays };
if (typeof document !== "undefined") (function () {
  "use strict";
  var root = document.documentElement;
  var toggle = document.getElementById("theme-toggle");
  function paint() { toggle.textContent = root.getAttribute("data-theme") === "dark" ? "Light theme" : "Dark theme"; }
  if (toggle) {
    toggle.addEventListener("click", function () {
      var next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      try { sessionStorage.setItem("pr-theme", next); } catch (e) { /* not kept */ }
      paint();
    });
    paint();
  }

  function onHash() {
    var id = location.hash.slice(1);
    var el = id && document.getElementById(id);
    if (el) {
      var group = el.closest("details");
      if (group) group.open = true;
    }
  }
  window.addEventListener("hashchange", onHash);
  onHash();

  // Deadlines are dated in Washington, so "today" is the date there.
  var day = function (iso) { var p = iso.split("-"); return Date.UTC(+p[0], p[1] - 1, +p[2]); };
  try {
    var today = day(new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York" }).format(new Date()));
    document.querySelectorAll("[data-rel]").forEach(function (el) {
      el.textContent = relDays(Math.round((day(el.getAttribute("data-rel")) - today) / 864e5));
    });
  } catch (e) { /* the build day's wording stays */ }
})();
