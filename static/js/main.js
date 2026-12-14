/* Navigation drawer & interactive page helpers (Vanilla JS only) */
(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    // Mobile navigation menu toggle
    var menuBtn = document.getElementById("mobile-menu-toggle");
    var navList = document.getElementById("primary-nav-list");

    if (menuBtn && navList) {
      menuBtn.addEventListener("click", function () {
        var expanded = menuBtn.getAttribute("aria-expanded") === "true";
        menuBtn.setAttribute("aria-expanded", expanded ? "false" : "true");
        navList.classList.toggle("is-open", !expanded);
      });

      document.addEventListener("keydown", function (evt) {
        if (evt.key === "Escape" && navList.classList.contains("is-open")) {
          menuBtn.setAttribute("aria-expanded", "false");
          navList.classList.remove("is-open");
          menuBtn.focus();
        }
      });
    }

    // Contact page optional click-to-load external map preview (never auto-loaded)
    var mapLoadBtn = document.getElementById("load-external-map-btn");
    var mapContainer = document.getElementById("external-map-container");
    if (mapLoadBtn && mapContainer) {
      mapLoadBtn.addEventListener("click", function () {
        var notice = document.createElement("div");
        notice.className = "editorial-box";
        notice.innerHTML =
          '<p class="mono" style="font-size:0.75rem;margin-bottom:0.5rem;">DEMO NOTICE · NO REAL COORDINATES</p>' +
          '<p style="margin-bottom:0.5rem;">Because Meridian Academy of Sciences is a fictional demonstration institution, no real Google Maps embed is loaded.</p>' +
          '<p class="muted" style="margin-bottom:0;">In a production deployment for a real campus, a verified OpenStreetMap or Google Maps embed would initialize only after this explicit user click.</p>';
        mapContainer.replaceChildren(notice);
        mapLoadBtn.setAttribute("aria-expanded", "true");
        mapLoadBtn.disabled = true;
      });
    }
  });
})();
