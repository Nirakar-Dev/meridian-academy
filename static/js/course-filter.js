/* Instant Vanilla JS Course Catalogue Filter — Synchronized with Server Query Filtering */
(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    var form = document.getElementById("course-filter-form");
    var programmeSelect = document.getElementById("filter-programme");
    var modeSelect = document.getElementById("filter-mode");
    var resetBtn = document.getElementById("filter-reset-btn");
    var cards = Array.prototype.slice.call(document.querySelectorAll("[data-course-card]"));
    var emptyState = document.getElementById("courses-empty-state");
    var countNode = document.getElementById("courses-result-count");

    if (!form || !programmeSelect || !modeSelect || cards.length === 0) {
      return;
    }

    function applyFilter(updateUrl) {
      var programme = programmeSelect.value;
      var mode = modeSelect.value;
      var visibleCount = 0;

      cards.forEach(function (card) {
        var cardProg = card.getAttribute("data-programme") || "";
        var cardMode = card.getAttribute("data-mode") || "";
        var matches = (!programme || cardProg === programme) && (!mode || cardMode === mode);
        card.hidden = !matches;
        if (matches) {
          visibleCount += 1;
        }
      });

      if (emptyState) {
        emptyState.hidden = visibleCount > 0;
      }

      if (countNode) {
        countNode.textContent =
          "Showing " + visibleCount + " of " + cards.length + " demonstration programmes";
      }

      if (updateUrl && window.history && typeof window.history.replaceState === "function") {
        var params = new URLSearchParams();
        if (programme) {
          params.set("programme", programme);
        }
        if (mode) {
          params.set("mode", mode);
        }
        var qs = params.toString();
        var nextUrl = window.location.pathname + (qs ? "?" + qs : "");
        window.history.replaceState(null, "", nextUrl);
      }
    }

    programmeSelect.addEventListener("change", function () {
      applyFilter(true);
    });

    modeSelect.addEventListener("change", function () {
      applyFilter(true);
    });

    if (resetBtn) {
      resetBtn.addEventListener("click", function () {
        programmeSelect.value = "";
        modeSelect.value = "";
        applyFilter(true);
      });
    }

    // Apply on load to sync DOM state identically with server query params
    applyFilter(false);
  });
})();
