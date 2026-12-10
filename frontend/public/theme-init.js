// Applies a manually chosen theme before the first paint (no flash of the wrong theme).
// Loaded as a same-origin file because the CSP forbids inline scripts. Keep in sync with
// src/services/theme.ts (key "tulipa.theme", colours = the --bg token).
(function () {
  try {
    var choice = localStorage.getItem("tulipa.theme");
    if (choice !== "light" && choice !== "dark") return;
    document.documentElement.setAttribute("data-theme", choice);
    var color = choice === "dark" ? "#0c0e17" : "#f4f5fa";
    var metas = document.querySelectorAll('meta[name="theme-color"]');
    for (var i = 0; i < metas.length; i++) metas[i].setAttribute("content", color);
  } catch (e) {
    /* storage unavailable: follow the system setting */
  }
})();
