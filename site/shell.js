/* The generated pages: the theme button, and opening the date group a link points into.
   The law (law.html) runs its own theme button in app.js and does not load this file. */
(function () {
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
})();
