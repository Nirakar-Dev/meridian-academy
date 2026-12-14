/* Accessible Light/Dark Theme Manager — Independent from Analytics Consent */
(function () {
  "use strict";

  var STORAGE_KEY = "meridian_theme";
  var root = document.documentElement;

  function safeGetStoredTheme() {
    try {
      var val = window.localStorage.getItem(STORAGE_KEY);
      return val === "dark" || val === "light" ? val : null;
    } catch (_err) {
      return null;
    }
  }

  function safeSetStoredTheme(theme) {
    try {
      window.localStorage.setItem(STORAGE_KEY, theme);
    } catch (_err) {
      /* Safe no-op when storage is blocked or unavailable */
    }
  }

  function getPreferredTheme() {
    var stored = safeGetStoredTheme();
    if (stored) {
      return stored;
    }
    if (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches) {
      return "dark";
    }
    return "light";
  }

  function applyTheme(theme) {
    root.setAttribute("data-theme", theme);
    var toggle = document.getElementById("theme-toggle-btn");
    if (toggle) {
      var isDark = theme === "dark";
      toggle.setAttribute("aria-pressed", isDark ? "true" : "false");
      toggle.setAttribute(
        "aria-label",
        isDark ? "Switch to light mode (currently dark)" : "Switch to dark mode (currently light)"
      );
      var labelNode = toggle.querySelector("[data-theme-label]");
      if (labelNode) {
        labelNode.textContent = isDark ? "Light Mode" : "Dark Mode";
      }
    }
  }

  function initTheme() {
    applyTheme(getPreferredTheme());

    var toggle = document.getElementById("theme-toggle-btn");
    if (toggle && !toggle.dataset.themeBound) {
      toggle.dataset.themeBound = "1";
      toggle.addEventListener("click", function () {
        var current = root.getAttribute("data-theme") === "dark" ? "dark" : "light";
        var next = current === "dark" ? "light" : "dark";
        safeSetStoredTheme(next);
        applyTheme(next);
      });
    }

    if (window.matchMedia) {
      var media = window.matchMedia("(prefers-color-scheme: dark)");
      var onMediaChange = function (evt) {
        if (!safeGetStoredTheme()) {
          applyTheme(evt.matches ? "dark" : "light");
        }
      };
      if (typeof media.addEventListener === "function") {
        media.addEventListener("change", onMediaChange);
      }
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initTheme);
  } else {
    initTheme();
  }
})();
