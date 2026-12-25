// SPDX-FileCopyrightText: 2026 Michael Resch
// SPDX-License-Identifier: EUPL-1.2

/*
 * Theme before the first paint: saved choice, otherwise the system setting.
 * Loaded synchronously in <head>; a separate file because the CSP forbids inline scripts.
 */
(function () {
  "use strict";
  var KEY = "br-dashboard.theme";
  var system = window.matchMedia("(prefers-color-scheme: light)");

  function preference() {
    try {
      var p = window.localStorage.getItem(KEY);
      if (!p) p = new URLSearchParams(window.location.search).get("theme"); // kiosk mode
      return p === "light" || p === "dark" ? p : "auto";
    } catch (e) {
      return "auto"; // storage blocked
    }
  }
  function apply() {
    var p = preference();
    var theme = p === "auto" ? (system.matches ? "light" : "dark") : p;
    document.documentElement.dataset.theme = theme;
    document.documentElement.style.colorScheme = theme;
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", theme === "light" ? "#eceef1" : "#111214");
  }
  apply();
  system.addEventListener("change", apply);
  window.brTheme = {
    get: preference,
    set: function (value) {
      try {
        window.localStorage.setItem(KEY, value);
      } catch (e) {
        /* storage blocked */
      }
      apply();
    },
  };
})();
