/* Two-Step Admission Enquiry Form Controller (Accessible Validation & Progressive Submission) */
(function () {
  "use strict";

  var PHONE_PATTERN = /^(?:\+91|91|0)?([6-9]\d{9})$/;

  function clearFieldErrors(formEl) {
    formEl.querySelectorAll("[data-error-for]").forEach(function (errNode) {
      errNode.textContent = "";
    });
    formEl.querySelectorAll("[aria-invalid='true']").forEach(function (inputEl) {
      inputEl.removeAttribute("aria-invalid");
    });
  }

  function setFieldError(formEl, fieldName, message) {
    var errNode = formEl.querySelector('[data-error-for="' + fieldName + '"]');
    var inputEl = formEl.querySelector('[name="' + fieldName + '"]');
    if (errNode) {
      errNode.textContent = message;
    }
    if (inputEl) {
      inputEl.setAttribute("aria-invalid", "true");
    }
  }

  function showStatus(bannerEl, message, isError) {
    if (!bannerEl) {
      return;
    }
    bannerEl.hidden = false;
    bannerEl.textContent = message;
    bannerEl.classList.toggle("status-banner--error", Boolean(isError));
    bannerEl.classList.toggle("status-banner--success", !isError);
  }

  document.addEventListener("DOMContentLoaded", function () {
    var step1Form = document.getElementById("lead-step1-form");
    var step2Form = document.getElementById("lead-step2-form");
    var step1Indicator = document.getElementById("lead-step1-indicator");
    var step2Indicator = document.getElementById("lead-step2-indicator");
    var statusBanner = document.getElementById("lead-form-status");
    var completionPanel = document.getElementById("lead-completion-panel");
    var completionRef = document.getElementById("lead-completion-ref");

    if (!step1Form || !step2Form) {
      return;
    }

    // Populate UTM and source_page metadata
    var params = new URLSearchParams(window.location.search);
    ["utm_source", "utm_medium", "utm_campaign"].forEach(function (key) {
      var input = step1Form.querySelector('[name="' + key + '"]');
      if (input) {
        input.value = (params.get(key) || "").slice(0, 100);
      }
    });
    var sourceInput = step1Form.querySelector('[name="source_page"]');
    if (sourceInput) {
      sourceInput.value = window.location.pathname.slice(0, 255);
    }

    step1Form.addEventListener("submit", function (evt) {
      evt.preventDefault();
      clearFieldErrors(step1Form);
      if (statusBanner) {
        statusBanner.hidden = true;
      }

      var studentName = (step1Form.querySelector('[name="student_name"]').value || "").trim();
      var phoneRaw = (step1Form.querySelector('[name="guardian_phone"]').value || "").replace(/[\s\-()]+/g, "");
      var courseInterest = step1Form.querySelector('[name="course_interest"]').value;
      var consentBox = step1Form.querySelector('[name="consent_confirmed"]');

      var clientValid = true;
      if (studentName.length < 2) {
        setFieldError(step1Form, "student_name", "Please enter the student's full name (at least 2 characters).");
        clientValid = false;
      }
      if (!PHONE_PATTERN.test(phoneRaw)) {
        setFieldError(step1Form, "guardian_phone", "Enter a valid 10-digit Indian mobile number starting with 6–9.");
        clientValid = false;
      }
      if (!courseInterest) {
        setFieldError(step1Form, "course_interest", "Please select a programme of interest.");
        clientValid = false;
      }
      if (!consentBox || !consentBox.checked) {
        setFieldError(step1Form, "consent_confirmed", "Parent/guardian consent confirmation is required before submitting.");
        clientValid = false;
      }

      if (!clientValid) {
        showStatus(statusBanner, "Please review the highlighted fields before continuing.", true);
        var firstInvalid = step1Form.querySelector('[aria-invalid="true"]');
        if (firstInvalid) {
          firstInvalid.focus();
        }
        return;
      }

      var submitBtn = step1Form.querySelector('button[type="submit"]');
      if (submitBtn) {
        submitBtn.disabled = true;
      }

      var csrfInput = step1Form.querySelector('[name="csrfmiddlewaretoken"]');
      var payload = new FormData(step1Form);

      fetch(step1Form.getAttribute("action"), {
        method: "POST",
        headers: {
          "X-CSRFToken": csrfInput ? csrfInput.value : "",
          "Accept": "application/json",
        },
        body: payload,
        credentials: "same-origin",
      })
        .then(function (response) {
          return response.json().then(function (data) {
            return { status: response.status, data: data };
          });
        })
        .then(function (result) {
          if (submitBtn) {
            submitBtn.disabled = false;
          }
          if (!result.data.ok) {
            if (result.data.field_errors) {
              Object.keys(result.data.field_errors).forEach(function (field) {
                setFieldError(step1Form, field, result.data.field_errors[field][0]);
              });
            }
            showStatus(statusBanner, result.data.error || "Unable to save Step 1.", true);
            return;
          }

          var tokenInput = step2Form.querySelector('[name="lead_token"]');
          if (tokenInput) {
            tokenInput.value = result.data.lead_token;
          }
          step1Form.hidden = true;
          step2Form.hidden = false;
          if (step1Indicator && step2Indicator) {
            step1Indicator.classList.remove("step-indicator__item--active");
            step2Indicator.classList.add("step-indicator__item--active");
          }
          showStatus(statusBanner, result.data.message, false);

          if (window.MeridianAnalytics) {
            window.MeridianAnalytics.track("lead_step_1", {
              course_id: courseInterest,
            });
          }
          var classSelect = step2Form.querySelector('[name="student_class"]');
          if (classSelect) {
            classSelect.focus();
          }
        })
        .catch(function () {
          if (submitBtn) {
            submitBtn.disabled = false;
          }
          showStatus(statusBanner, "Network error while saving Step 1. Please try again.", true);
        });
    });

    step2Form.addEventListener("submit", function (evt) {
      evt.preventDefault();
      clearFieldErrors(step2Form);

      var studentClass = step2Form.querySelector('[name="student_class"]').value;
      var preferredMode = step2Form.querySelector('[name="preferred_mode"]').value;
      var clientValid = true;

      if (!studentClass) {
        setFieldError(step2Form, "student_class", "Please select the student's current class.");
        clientValid = false;
      }
      if (!preferredMode) {
        setFieldError(step2Form, "preferred_mode", "Please select a preferred learning mode.");
        clientValid = false;
      }
      if (!clientValid) {
        showStatus(statusBanner, "Please complete the required Step 2 fields.", true);
        return;
      }

      var submitBtn = step2Form.querySelector('button[type="submit"]');
      if (submitBtn) {
        submitBtn.disabled = true;
      }

      var csrfInput = step2Form.querySelector('[name="csrfmiddlewaretoken"]');
      var payload = new FormData(step2Form);

      fetch(step2Form.getAttribute("action"), {
        method: "POST",
        headers: {
          "X-CSRFToken": csrfInput ? csrfInput.value : "",
          "Accept": "application/json",
        },
        body: payload,
        credentials: "same-origin",
      })
        .then(function (response) {
          return response.json().then(function (data) {
            return { status: response.status, data: data };
          });
        })
        .then(function (result) {
          if (submitBtn) {
            submitBtn.disabled = false;
          }
          if (!result.data.ok) {
            if (result.data.field_errors) {
              Object.keys(result.data.field_errors).forEach(function (field) {
                setFieldError(step2Form, field, result.data.field_errors[field][0]);
              });
            }
            showStatus(statusBanner, result.data.error || "Unable to complete Step 2.", true);
            return;
          }

          step2Form.hidden = true;
          if (completionPanel) {
            completionPanel.hidden = false;
          }
          if (completionRef) {
            completionRef.textContent = result.data.reference || "";
          }
          showStatus(statusBanner, result.data.message, false);

          if (window.MeridianAnalytics) {
            window.MeridianAnalytics.track("lead_complete", {
              preferred_mode: preferredMode,
            });
          }
        })
        .catch(function () {
          if (submitBtn) {
            submitBtn.disabled = false;
          }
          showStatus(statusBanner, "Network error while completing Step 2. Please try again.", true);
        });
    });
  });
})();
