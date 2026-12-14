/* Consent-Gated Cookie Preference Manager (No tracking cookies, no localStorage analytics) */
(function () {
  "use strict";

  var COOKIE_NAME = "meridian_consent";

  function readConsentCookie() {
    var pairs = document.cookie ? document.cookie.split(";") : [];
    for (var i = 0; i < pairs.length; i += 1) {
      var item = pairs[i].trim();
      if (item.indexOf(COOKIE_NAME + "=") === 0) {
        var val = decodeURIComponent(item.slice(COOKIE_NAME.length + 1));
        if (val === "essential" || val === "analytics") {
          return val;
        }
      }
    }
    return null;
  }

  function writeConsentCookie(choice) {
    var secureAttr = window.location.protocol === "https:" ? "; Secure" : "";
    document.cookie =
      COOKIE_NAME +
      "=" +
      encodeURIComponent(choice) +
      "; Path=/; Max-Age=15552000; SameSite=Lax" +
      secureAttr;
  }

  function clearConsentCookie() {
    document.cookie = COOKIE_NAME + "=; Path=/; Max-Age=0; SameSite=Lax";
  }

  function updateBannerAndStatus() {
    var banner = document.getElementById("cookie-consent-banner");
    var statusLabel = document.getElementById("cookie-preference-status");
    var choice = readConsentCookie();

    if (banner) {
      banner.hidden = choice !== null;
    }

    if (statusLabel) {
      if (choice === "analytics") {
        statusLabel.textContent = "Current preference: Analytics Accepted (consent-gated scripts enabled if configured).";
      } else if (choice === "essential") {
        statusLabel.textContent = "Current preference: Essential Only (optional analytics disabled).";
      } else {
        statusLabel.textContent = "Current preference: Not yet selected (optional analytics disabled).";
      }
    }

    document.dispatchEvent(
      new CustomEvent("meridian:consent-changed", { detail: { choice: choice } })
    );
  }

  window.MeridianConsent = {
    getChoice: readConsentCookie,
    hasAnalyticsConsent: function () {
      return readConsentCookie() === "analytics";
    },
    reset: function () {
      clearConsentCookie();
      updateBannerAndStatus();
    },
  };

  document.addEventListener("DOMContentLoaded", function () {
    var acceptBtn = document.getElementById("cookie-accept-btn");
    var essentialBtn = document.getElementById("cookie-essential-btn");
    var resetBtn = document.getElementById("reset-cookie-preferences-btn");

    if (acceptBtn) {
      acceptBtn.addEventListener("click", function () {
        writeConsentCookie("analytics");
        updateBannerAndStatus();
      });
    }

    if (essentialBtn) {
      essentialBtn.addEventListener("click", function () {
        writeConsentCookie("essential");
        updateBannerAndStatus();
      });
    }

    if (resetBtn) {
      resetBtn.addEventListener("click", function () {
        clearConsentCookie();
        updateBannerAndStatus();
        var feedback = document.getElementById("cookie-reset-feedback");
        if (feedback) {
          feedback.textContent = "Preferences reset. Please choose your preference in the banner.";
        }
      });
    }

    updateBannerAndStatus();
  });
})();
