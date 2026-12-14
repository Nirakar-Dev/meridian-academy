/* Strictly Consent-Gated Analytics Wrapper (Zero PII, Zero Pre-Consent Scripts) */
(function () {
  "use strict";

  var BANNED_KEYS = {
    name: true,
    student_name: true,
    phone: true,
    guardian_phone: true,
    email: true,
    message: true,
    token: true,
    lead_token: true,
  };

  var scriptsLoaded = false;

  function readConfig() {
    var el = document.getElementById("meridian-analytics-config");
    if (!el) {
      return {};
    }
    try {
      return JSON.parse(el.textContent || "{}");
    } catch (_err) {
      return {};
    }
  }

  function sanitizeParams(params) {
    var clean = {};
    if (!params || typeof params !== "object") {
      return clean;
    }
    Object.keys(params).forEach(function (key) {
      if (!BANNED_KEYS[key.toLowerCase()]) {
        clean[key] = params[key];
      }
    });
    return clean;
  }

  function loadConsentedProviders() {
    if (scriptsLoaded) {
      return;
    }
    if (!window.MeridianConsent || !window.MeridianConsent.hasAnalyticsConsent()) {
      return;
    }
    var cfg = readConfig();

    if (cfg.ga4_id) {
      window.dataLayer = window.dataLayer || [];
      window.gtag =
        window.gtag ||
        function () {
          window.dataLayer.push(arguments);
        };
      window.gtag("js", new Date());
      window.gtag("config", cfg.ga4_id, { anonymize_ip: true });

      var gaScript = document.createElement("script");
      gaScript.async = true;
      gaScript.src = "https://www.googletagmanager.com/gtag/js?id=" + encodeURIComponent(cfg.ga4_id);
      document.head.appendChild(gaScript);
    }

    if (cfg.meta_pixel_id && !window.fbq) {
      var n = (window.fbq = function () {
        if (n.callMethod) {
          n.callMethod.apply(n, arguments);
        } else {
          n.queue.push(arguments);
        }
      });
      n.push = n;
      n.loaded = true;
      n.version = "2.0";
      n.queue = [];
      var fbScript = document.createElement("script");
      fbScript.async = true;
      fbScript.src = "https://connect.facebook.net/en_US/fbevents.js";
      document.head.appendChild(fbScript);
      window.fbq("init", cfg.meta_pixel_id);
      window.fbq("track", "PageView");
    }

    scriptsLoaded = true;
  }

  function trackEvent(eventName, params) {
    if (!window.MeridianConsent || !window.MeridianConsent.hasAnalyticsConsent()) {
      return;
    }
    loadConsentedProviders();
    var safeParams = sanitizeParams(params);
    if (typeof window.gtag === "function") {
      window.gtag("event", eventName, safeParams);
    }
    if (typeof window.fbq === "function") {
      window.fbq("trackCustom", eventName, safeParams);
    }
  }

  window.MeridianAnalytics = {
    track: trackEvent,
    isEnabled: function () {
      return Boolean(window.MeridianConsent && window.MeridianConsent.hasAnalyticsConsent());
    },
  };

  document.addEventListener("meridian:consent-changed", function (evt) {
    if (evt.detail && evt.detail.choice === "analytics") {
      loadConsentedProviders();
    }
  });

  document.addEventListener("DOMContentLoaded", function () {
    loadConsentedProviders();

    document.querySelectorAll("[data-analytics-event]").forEach(function (node) {
      node.addEventListener("click", function () {
        var eventName = node.getAttribute("data-analytics-event");
        if (eventName) {
          trackEvent(eventName, { source_path: window.location.pathname });
        }
      });
    });
  });
})();
