(function () {
  "use strict";
  // Public visa application translations
  function t(key) {
    const messages = window.APPLY_I18N?.messages || {};
    return messages[key] || key;
  }

  document.addEventListener("DOMContentLoaded", function () {
    const form = document.getElementById("applyForm");
    if (!form) return;

    const pathParts = window.location.pathname.split("/");
    const wrapper = document.getElementById("appWrapper");
    const companySlug = wrapper?.dataset.companySlug || pathParts[2] || "";
    const steps = form.querySelectorAll("section[data-step]");
    const stepPills = document.querySelectorAll("[data-step-marker]");
    const reviewStepNum = document.getElementById("reviewStepNum");

    const nextBtn = document.getElementById("nextBtn");
    const prevBtn = document.getElementById("prevBtn");
    const submitBtn = document.getElementById("submitBtn");
    const previewModeNotice = document.getElementById("previewModeNotice");

    const profileInput = form.querySelector('input[name="profile"]');
    const countrySel = form.querySelector('[name="country"]');
    const reviewPanel = document.getElementById("reviewPanel");

    const otpModal = document.getElementById("otpModal");
    const otpModalPhone = document.getElementById("otpModalPhone");
    const otpModalMessage = document.getElementById("otpModalMessage");
    const otpModalInput = document.getElementById("otpModalInput");

    const otpModalVerify = document.getElementById("otpModalVerify");
    const otpModalCancel = document.getElementById("otpModalCancel");
    const otpModalResend = document.getElementById("otpModalResend");

    const otpModalCountdown = document.getElementById("otpModalCountdown");
    const otpModalEditPhone = document.getElementById("otpModalEditPhone");
    const otpModalPhoneEdit = document.getElementById("otpModalPhoneEdit");
    const otpModalPhoneInput = document.getElementById("otpModalPhoneInput");
    const otpModalPhoneSave = document.getElementById("otpModalPhoneSave");
    const otpModalPhoneCancelEdit = document.getElementById(
      "otpModalPhoneCancelEdit",
    );

    const ocrFileInput = document.getElementById("ocrFileInput");
    const ocrStatus = document.getElementById("ocrStatus");
    const ocrScanBtn = document.getElementById("ocrScanBtn");
    const ocrUploadBtn = document.getElementById("ocrUploadBtn");
    let ocrData = null;

    let current = 1;
    let maxVisited = parseInt(
      sessionStorage.getItem("visa_max_step") || "1",
      10,
    );
    if (Number.isNaN(maxVisited)) maxVisited = 1;

    const hasErrors = document.getElementById("server-errors") !== null;
    let otpSending = false;
    let otpVerifying = false;
    let applicationSubmitting = false;
    let verifiedPhone = "";

    let otpCountdownInterval = null;
    let otpRemainingSeconds = 300;

    const showDocuments = !wrapper || wrapper.dataset.showDocs !== "false";
    const showChina = !wrapper || wrapper.dataset.showChina !== "false";

    const draftKey = "visa_application_draft:" + companySlug + ":" + window.location.pathname;
    const draftStatus = document.getElementById("draftStatus");
    const clearDraftBtn = document.getElementById("clearDraftBtn");

    function setDraftStatus(message) {
      if (draftStatus) draftStatus.textContent = message;
    }

    function getDraftFields() {
      return Array.from(form.elements).filter(function (element) {
        const type = String(element.type || "").toLowerCase();
        return element.name && type !== "file" && type !== "password" &&
          type !== "submit" && type !== "button" && type !== "reset" &&
          type !== "hidden" && element.name !== "csrfmiddlewaretoken" &&
          !/otp/i.test(element.name) && !/otp/i.test(element.id || "");
      });
    }

    function saveDraft() {
      try {
        const values = getDraftFields().map(function (element) {
          const type = String(element.type || "").toLowerCase();
          return {
            name: element.name,
            type: type,
            value: type === "checkbox" || type === "radio" ? element.checked : element.value,
          };
        });
        sessionStorage.setItem(draftKey, JSON.stringify({ values: values, savedAt: Date.now() }));
        setDraftStatus("Progress saved in this browser.");
      } catch (error) {
        setDraftStatus("Progress could not be saved.");
      }
    }

    function restoreDraft() {
      try {
        const saved = JSON.parse(sessionStorage.getItem(draftKey) || "null");
        if (!saved || !Array.isArray(saved.values)) return;
        const controls = getDraftFields();
        saved.values.forEach(function (item) {
          const element = controls.find(function (control) {
            return control.name === item.name && String(control.type || "").toLowerCase() === item.type;
          });
          if (!element) return;
          if (item.type === "checkbox" || item.type === "radio") element.checked = !!item.value;
          else element.value = item.value == null ? "" : item.value;
        });
        setDraftStatus("Saved progress restored from this browser.");
      } catch (error) {
        sessionStorage.removeItem(draftKey);
      }
    }

    restoreDraft();

    if (profileInput && !profileInput.value) {
      profileInput.value = sessionStorage.getItem("visa_profile") || "";
    }
    if (countrySel && !countrySel.value) {
      countrySel.value = sessionStorage.getItem("visa_country") || "";
    }
    if (profileInput && profileInput.value) {
      const selectedCard = document.querySelector(
        '.profile-card[data-profile-id="' + profileInput.value + '"]',
      );
      if (selectedCard) {
        selectedCard.classList.add("active");
        const checkmark = selectedCard.querySelector(".checkmark");
        const iconSvg = selectedCard.querySelector(".icon-svg");
        if (checkmark) {
          checkmark.classList.remove("opacity-0");
          checkmark.classList.add("opacity-100");
        }
        if (iconSvg) {
          iconSvg.classList.remove("text-slate-700");
          iconSvg.classList.add("text-emerald-600");
        }
      }
    }

    function getField(name) {
      return form.querySelector('[name="' + name + '"]');
    }
    function getValue(name) {
      const field = getField(name);
      return field ? String(field.value || "").trim() : "";
    }

    function isChina() {
      if (!showChina) return false;
      if (!countrySel || !countrySel.value) return false;
      const selected = countrySel.options[countrySel.selectedIndex];
      return !!(selected && selected.text.toLowerCase().includes("china"));
    }

    function getNextStep(step) {
      if (step === 3) {
        if (showDocuments) return 4;
        if (isChina()) return 5;
        return 6;
      }
      if (step === 4) {
        if (isChina()) return 5;
        return 6;
      }
      if (step === 5) return 6;
      return Math.min(step + 1, 6);
    }

    function getPreviousStep(step) {
      if (step === 6) {
        if (isChina()) return 5;
        if (showDocuments) return 4;
        return 3;
      }
      if (step === 5) return showDocuments ? 4 : 3;
      if (step === 4 && !showDocuments) return 3;
      return Math.max(step - 1, 1);
    }

    function applyOcrData(data) {
      if (!data) return;
      const fields = [
        "full_name",
        "passport_number",
        "date_of_birth",
        "gender",
      ];
      fields.forEach((fieldName) => {
        const input = document.getElementsByName(fieldName)[0];
        if (!input) return;
        const val = data[fieldName];
        if (val) {
          input.value = val;
          input.dispatchEvent(new Event("input", { bubbles: true }));
          input.dispatchEvent(new Event("change", { bubbles: true }));
          if (fieldName === "date_of_birth" && input._flatpickr) {
            input._flatpickr.setDate(val);
          }
        }
      });
    }

    if (ocrScanBtn)
      ocrScanBtn.addEventListener("click", () => ocrFileInput.click());
    if (ocrUploadBtn)
      ocrUploadBtn.addEventListener("click", () => ocrFileInput.click());

    if (ocrFileInput) {
      ocrFileInput.addEventListener("change", function () {
        const file = this.files[0];
        if (!file) return;

        ocrStatus.className = "mt-3 text-sm font-medium text-emerald-600";
        ocrStatus.textContent = "Scanning document, please wait...";

        const formData = new FormData();
        formData.append("file", file);

        // CSRF is required for this endpoint.
        const csrfInput = form.querySelector('[name="csrfmiddlewaretoken"]');
        if (csrfInput) formData.append("csrfmiddlewaretoken", csrfInput.value);

        fetch("/api/ocr-scan/", {
          method: "POST",
          body: formData,
          credentials: "same-origin",
        })
          .then((res) =>
            res.json().then((data) => ({ ok: res.ok, data: data })),
          )
          .then((result) => {
            if (!result.ok || result.data.error) {
              ocrStatus.className =
                "mt-3 text-sm font-medium text-red-600 bg-red-50 p-2 rounded border border-red-200";
              ocrStatus.textContent = "Error: " + (result.data.error || t("scanFailed"));
              return;
            }
            ocrData = result.data.data;
            sessionStorage.setItem("visa_ocrData", JSON.stringify(ocrData));
            applyOcrData(ocrData);
            ocrStatus.className =
              "mt-3 text-sm font-medium text-emerald-600 bg-emerald-50 p-2 rounded border border-emerald-200";
            ocrStatus.textContent = t("scanSuccess");
          })
          .catch((err) => {
            ocrStatus.className =
              "mt-3 text-sm font-medium text-red-600 bg-red-50 p-2 rounded border border-red-200";
            ocrStatus.textContent = t("networkError");
          });
      });
    }

    const chinaMaritalStatus = document.querySelector(
      '[name="marital_status"]',
    );
    const spouseSection = document.getElementById("spouse_section");
    const chinaHasChildren = document.querySelector('[name="has_children"]');
    const childrenContainer = document.getElementById("childrenContainer");
    const addChildBtn = document.getElementById("addChildBtn");
    let childCounter = 0;

    function makeChildRow() {
      const index = childCounter++;
      const row = document.createElement("div");
      row.className =
        "child-row border border-slate-300 rounded-lg p-4 bg-white mb-2 shadow-sm";
      row.dataset.childIndex = String(index);
      row.innerHTML =
        '<div class="grid md:grid-cols-3 gap-4">' +
        '<div><label class="block text-xs font-semibold text-slate-600 mb-1">Name</label>' +
        '<input type="text" name="child_name_' +
        index +
        '" class="w-full border rounded-lg px-3 py-2"></div>' +
        '<div><label class="block text-xs font-semibold text-slate-600 mb-1">Nationality</label>' +
        '<input type="text" name="child_nationality_' +
        index +
        '" class="w-full border rounded-lg px-3 py-2"></div>' +
        '<div><label class="block text-xs font-semibold text-slate-600 mb-1">Date of Birth</label>' +
        '<input type="text" name="child_dob_' +
        index +
        '" data-datepicker="true" ' +
        'class="w-full border rounded-lg px-3 py-2"></div>' +
        "</div>" +
        '<button type="button" class="remove-child mt-3 text-xs font-bold text-red-600 hover:underline">Remove</button>';

      row.querySelectorAll("label").forEach(function (label, fieldIndex) {
        const input = row.querySelectorAll("input")[fieldIndex];
        if (!input) return;
        const fieldId = input.name;
        input.id = fieldId;
        label.htmlFor = fieldId;
      });
      row.querySelector(".remove-child")?.setAttribute("aria-label", "Remove child");

      const dob = row.querySelector('[data-datepicker="true"]');
      if (dob && typeof flatpickr !== "undefined") {
        flatpickr(dob, {
          dateFormat: "Y-m-d",
          allowInput: true,
          maxDate: "today",
        });
      }
      row.querySelector(".remove-child").addEventListener("click", function () {
        row.remove();
        renumberChildren();
      });
      return row;
    }

    function renumberChildren() {
      if (!childrenContainer) return;
      childrenContainer
        .querySelectorAll(".child-row")
        .forEach(function (row, i) {
          row.dataset.childIndex = String(i);
          row.querySelectorAll("input").forEach(function (input) {
            const parts = input.name.split("_");
            if (parts.length >= 3) {
              parts[parts.length - 1] = String(i);
              input.name = parts.join("_");
            }
          });
        });
      childCounter = childrenContainer.querySelectorAll(".child-row").length;
    }

    function syncChinaConditionalUI() {
      const isChinaCountry = isChina();
      const wantsChildren =
        chinaHasChildren && chinaHasChildren.value === "yes";

      if (childrenContainer) {
        const show = isChinaCountry && wantsChildren;
        childrenContainer.classList.toggle("hidden", !show);
        if (!show) {
          childrenContainer.innerHTML = "";
          childCounter = 0;
        } else if (
          show &&
          childrenContainer.querySelectorAll(".child-row").length === 0
        ) {
          childrenContainer.appendChild(makeChildRow());
        }
        if (addChildBtn) addChildBtn.classList.toggle("hidden", !show);
      }

      if (spouseSection && chinaMaritalStatus) {
        const isMarried = chinaMaritalStatus.value === "married";
        spouseSection.classList.toggle("hidden", !isMarried);
        if (!isMarried) {
          spouseSection.querySelectorAll("input").forEach(function (i) {
            i.value = "";
          });
        }
      }
    }

    if (addChildBtn && childrenContainer) {
      addChildBtn.addEventListener("click", function () {
        childrenContainer.appendChild(makeChildRow());
      });
    }

    if (chinaHasChildren)
      chinaHasChildren.addEventListener("change", syncChinaConditionalUI);
    if (chinaMaritalStatus)
      chinaMaritalStatus.addEventListener("change", syncChinaConditionalUI);

    function enforceNumericOnly(input, maxDigits, isPhone) {
      if (!input || input.dataset.numericFiltered) return;
      input.dataset.numericFiltered = "true";
      input.addEventListener("keydown", function (event) {
        const allowedKeys = [
          "Backspace",
          "Delete",
          "Tab",
          "Enter",
          "ArrowLeft",
          "ArrowRight",
          "ArrowUp",
          "ArrowDown",
          "Home",
          "End",
          "Escape",
        ];
        if (allowedKeys.includes(event.key) || event.ctrlKey || event.metaKey)
          return;
        if (event.key && event.key.length === 1 && !/[0-9]/.test(event.key)) {
          event.preventDefault();
          return;
        }
        if (isPhone && event.key && event.key.length === 1) {
          const value = this.value;
          if (this.selectionStart === value.length) {
            if (value.length === 0 && event.key !== "0") {
              event.preventDefault();
              return;
            }
            if (value.length === 1 && event.key !== "1") {
              event.preventDefault();
              return;
            }
            if (value.length === 2 && !"3456789".includes(event.key))
              event.preventDefault();
          }
        }
      });
      input.addEventListener("input", function () {
        let cleaned = this.value
          .replace(/\D/g, "")
          .slice(0, maxDigits || undefined);
        if (isPhone) {
          if (cleaned.length >= 1 && cleaned[0] !== "0")
            cleaned = "0" + cleaned;
          if (cleaned.length >= 2 && cleaned[1] !== "1")
            cleaned = cleaned[0] + "1" + cleaned.slice(2);
          if (cleaned.length >= 3 && !"3456789".includes(cleaned[2]))
            cleaned = cleaned.slice(0, 2) + "3" + cleaned.slice(3);
          cleaned = cleaned.slice(0, 11);
        }
        if (this.value !== cleaned) this.value = cleaned;
      });
    }

    form
      .querySelectorAll('input[data-numeric="true"]')
      .forEach(function (input) {
        enforceNumericOnly(
          input,
          parseInt(input.dataset.maxDigits || "0", 10),
          input.name === "phone",
        );
      });

    function isValidBDPhone(value) {
      return /^01[3-9]\d{8}$/.test(String(value || ""));
    }
    function isValidEmail(value) {
      return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(String(value || "").trim());
    }

    function isValidBDNID(value) {
      const digits = String(value || "").trim();
      if (!/^[0-9]+$/.test(digits))
        return { ok: false, msg: "must contain digits only" };
      if (![10, 13, 17].includes(digits.length))
        return { ok: false, msg: "must be exactly 10, 13, or 17 digits" };
      if (digits.charAt(0) === "0")
        return { ok: false, msg: "cannot start with 0" };
      if (new Set(digits.split("")).size === 1)
        return { ok: false, msg: "cannot be all the same digit" };
      return { ok: true };
    }

    function validateRequiredContact() {
      const errors = [];
      if (!getValue("full_name")) errors.push(t("fullNameRequired"));
      const phone = getValue("phone");
      if (!phone) errors.push(t("phoneRequired"));
      else if (!isValidBDPhone(phone)) errors.push(t("invalidPhone"));
      const email = getValue("email");
      if (email && !isValidEmail(email)) errors.push(t("invalidEmail"));
      if (!getValue("gender")) errors.push(t("genderRequired"));
      if (!getValue("date_of_birth")) errors.push(t("dobRequired"));

      const nid = getValue("national_id_number");
      if (!nid) errors.push(t("nidRequired"));
      else {
        const res = isValidBDNID(nid);
        if (!res.ok) errors.push("National ID " + res.msg + ".");
      }

      if (!getValue("passport_number"))
        errors.push(t("passportRequired"));
      if (!getValue("father_name")) errors.push(t("fatherRequired"));
      if (!getValue("mother_name")) errors.push(t("motherRequired"));

      const applicantDobStr = getValue("date_of_birth");
      const MS_PER_YEAR = 365.25 * 24 * 60 * 60 * 1000;
      if (applicantDobStr) {
        const applicantTs = new Date(applicantDobStr).getTime();
        [
          ["father_dob", "Father"],
          ["mother_dob", "Mother"],
        ].forEach((pair) => {
          const value = getValue(pair[0]);
          if (!value) return;
          const parentTs = new Date(value).getTime();
          if (isNaN(parentTs) || isNaN(applicantTs)) return;

          if (parentTs >= applicantTs) {
            errors.push(
              t("parentDobBefore").replace("{name}", pair[1])
            );
            return;
          }
          if ((applicantTs - parentTs) / MS_PER_YEAR < 15) {
            errors.push(
              t("parentAgeDifference").replace("{name}", pair[1])
            );
          }
        });
      }

      if (errors.length) {
        alert(t("fixFollowing") + "\n\n" + errors.join("\n"));
        return false;
      }
      return true;
    }

    function updateProgress(step) {
      const chinaLine = document.querySelector("[data-china-line]");
      if (chinaLine) chinaLine.classList.toggle("hidden", !isChina());

      stepPills.forEach(function (pill) {
        const index = parseInt(pill.dataset.stepMarker, 10);
        const isChinaStep = pill.hasAttribute("data-china-only");

        if (isChinaStep) {
          pill.classList.toggle("hidden", !isChina());
          pill.classList.toggle("flex", isChina());
        }

        if (isChinaStep && !isChina()) return;

        pill.className =
          "step-pill flex items-center gap-2 px-4 py-2 rounded-full border border-white/10 bg-white/5 text-white/60 backdrop-blur-sm transition-all duration-300";

        if (index === step) {
          pill.classList.add("active");
        } else if (index < step) {
          pill.classList.add(
            "bg-emerald-900/50",
            "text-emerald-100",
            "border-emerald-800",
          );
        }
      });
    }

    function showStep(number, options) {
      options = options || {};
      let step = number;

      if (step === 5 && !isChina()) step = 6;
      if (step < 1 || step > 6) return;

      current = step;
      if (step > maxVisited) {
        maxVisited = step;
        sessionStorage.setItem("visa_max_step", String(maxVisited));
      }
      sessionStorage.setItem("visa_step", String(step));

      steps.forEach((section) =>
        section.classList.toggle(
          "hidden",
          parseInt(section.dataset.step, 10) !== step,
        ),
      );
      updateProgress(step);

      if (prevBtn) prevBtn.classList.toggle("hidden", step === 1);
      if (nextBtn) nextBtn.classList.toggle("hidden", step === 6);
      if (submitBtn) {
        submitBtn.classList.toggle("hidden", step !== 6);
        submitBtn.disabled = false;
        submitBtn.textContent = t("submitApplication");
      }
      if (previewModeNotice) {
        previewModeNotice.classList.toggle("hidden", step !== 6);
      }

      if (step === 3) {
        const storedOcr = sessionStorage.getItem("visa_ocrData");
        if (storedOcr) {
          try {
            applyOcrData(JSON.parse(storedOcr));
          } catch (e) {}
        }
      }

      if (step === 4) loadChecklist();
      if (step === 5) syncChinaConditionalUI();
      if (step === 6) buildReview();

      if (!options.skipHash) {
        const targetHash = "#step-" + step;
        if (window.location.hash !== targetHash)
          window.location.hash = targetHash;
      }
      window.scrollTo({ top: 0, behavior: "smooth" });
    }

    stepPills.forEach(function (pill) {
      pill.addEventListener("click", function () {
        const index = parseInt(pill.dataset.stepMarker, 10);
        if (index === current || index > maxVisited) return;
        if (index === 5 && !isChina()) return;
        if (index > 3 && current <= 3) {
          if (!validateRequiredContact()) return;
        }
        showStep(index);
      });
    });

    window.addEventListener("hashchange", function () {
      const match = (window.location.hash || "").match(/^#step-(\d+)$/);
      if (!match) return;
      const number = parseInt(match[1], 10);
      if (number === 5 && !isChina()) return;
      if (number !== current) showStep(number, { skipHash: true });
    });

    document.querySelectorAll(".profile-card").forEach(function (card) {
      card.addEventListener("click", function () {
        document.querySelectorAll(".profile-card").forEach(function (item) {
          item.classList.remove("active");
          const cm = item.querySelector(".checkmark");
          const svg = item.querySelector(".icon-svg");
          if (cm) {
            cm.classList.remove("opacity-100");
            cm.classList.add("opacity-0");
          }
          if (svg) {
            svg.classList.add("text-slate-700");
            svg.classList.remove("text-emerald-600");
          }
        });
        card.classList.add("active");
        const checkmark = card.querySelector(".checkmark");
        const iconSvg = card.querySelector(".icon-svg");
        if (checkmark) {
          checkmark.classList.remove("opacity-0");
          checkmark.classList.add("opacity-100");
        }
        if (iconSvg) {
          iconSvg.classList.remove("text-slate-700");
          iconSvg.classList.add("text-emerald-600");
        }

        if (profileInput) {
          profileInput.value = card.dataset.profileId;
          sessionStorage.setItem("visa_profile", profileInput.value);
        }
      });
    });

    if (countrySel) {
      countrySel.addEventListener("change", function () {
        sessionStorage.setItem("visa_country", countrySel.value);
        updateProgress(current);
      });
    }

    function loadChecklist() {
      let checklistBox = document.getElementById("checklistContainer");
      if (!checklistBox) {
        const step4 = form.querySelector('section[data-step="4"]');
        if (step4) {
          checklistBox = document.createElement("div");
          checklistBox.id = "checklistContainer";
          step4.appendChild(checklistBox);
        } else {
          return;
        }
      }

      if (
        !profileInput ||
        !profileInput.value ||
        !countrySel ||
        !countrySel.value
      ) {
        checklistBox.innerHTML =
          '<p class="text-red-500 font-bold text-center py-6">Please go back and select Profile and Country.</p>';
        return;
      }

      const params = new URLSearchParams({
        profile: profileInput.value,
        country: countrySel.value,
      });
      checklistBox.innerHTML =
        '<p class="text-emerald-600 text-sm text-center py-6">⏳ Loading documents...</p>';

      fetch(`/api/${companySlug}/checklist/?` + params.toString())
        .then(function (response) {
          if (!response.ok)
            throw new Error("Server returned " + response.status);
          return response.json();
        })
        .then(function (data) {
          if (!data.items || !data.items.length) {
            checklistBox.innerHTML =
              '<p class="text-slate-500 text-sm text-center py-6">No documents needed.</p>';
            return;
          }

          const groups = {};
          data.items.forEach(function (item) {
            const group = item.document_group || "additional";
            if (!groups[group]) groups[group] = [];
            groups[group].push(item);
          });

          const knownOrder = [
            "identity",
            "financial",
            "employment",
            "business",
            "education",
            "travel",
            "additional",
          ];
          const labels = {
            identity: "IDENTITY",
            financial: "FINANCIAL",
            employment: "EMPLOYMENT",
            business: "BUSINESS",
            education: "EDUCATION",
            travel: "TRAVEL",
            additional: "ADDITIONAL",
            personal: "PERSONAL",
            medical: "MEDICAL",
            other: "OTHER",
          };

          const allGroups = [
            ...knownOrder.filter(function (g) {
              return groups[g];
            }),
            ...Object.keys(groups).filter(function (g) {
              return knownOrder.indexOf(g) === -1;
            }),
          ];

          checklistBox.innerHTML = "";

          allGroups.forEach(function (group) {
            if (!groups[group]) return;
            const section = document.createElement("div");
            section.className = "mb-6";
            const heading = document.createElement("h4");
            heading.className =
              "text-xs font-bold text-slate-500 uppercase tracking-widest mb-3 border-b border-slate-200 pb-2";
            heading.textContent = labels[group] || group.toUpperCase();
            section.appendChild(heading);

            groups[group].forEach(function (item) {
              const isStructured =
                item.document_type_slug === "personal-information-form";
              const row = document.createElement("div");
              row.className =
                "border border-slate-200 rounded-xl p-4 mb-3 bg-white hover:border-emerald-300 transition-colors";
              const title = document.createElement("div");
              title.className = "text-sm font-bold text-slate-800";
              title.textContent = item.title || t("document");
              const badge = document.createElement("span");
              badge.className =
                "text-xs font-semibold px-2 py-0.5 rounded-full mt-1 inline-block";

              if (item.requirement_type === "mandatory") {
                badge.className += " text-red-700 bg-red-100";
                badge.textContent = t("required");
              } else if (item.requirement_type === "conditional") {
                badge.className += " text-amber-700 bg-amber-100";
                badge.textContent = t("conditional");
              } else {
                badge.className += " text-slate-600 bg-slate-100";
                badge.textContent = t("optional");
              }

              const header = document.createElement("div");
              header.className = "flex flex-col mb-3";
              header.appendChild(title);
              header.appendChild(badge);
              row.appendChild(header);

              if (isStructured) {
                const note = document.createElement("p");
                note.className =
                  "text-xs font-medium text-emerald-600 bg-emerald-50 p-2 rounded-lg inline-block";
                note.textContent = "Filled in step 5";
                row.appendChild(note);
              } else {
                const input = document.createElement("input");
                input.type = "file";
                input.name = "file_" + item.id;
                input.multiple = true;
                input.accept = item.allowed_extensions || "";
                input.setAttribute("aria-label", `${item.title || t("document")} file upload`);
                input.className =
                  "w-full text-sm text-slate-500 file:mr-4 file:py-2 file:px-4 file:rounded-full file:border-0 file:text-sm file:font-semibold file:bg-emerald-50 file:text-emerald-700 hover:file:bg-emerald-100 transition-all";
                row.appendChild(input);
              }
              section.appendChild(row);
            });
            checklistBox.appendChild(section);
          });
        })
        .catch(function (error) {
          checklistBox.innerHTML =
            '<p class="text-red-600 font-bold text-center py-6">Error: ' +
            error.message +
            "</p>";
        });
    }

    function buildReview() {
      if (!reviewPanel) return;

      const data = new FormData(form);
      const selectedProfile = document.querySelector(
        ".profile-card.active .font-semibold",
      );
      const countryOption =
        countrySel && countrySel.selectedIndex >= 0
          ? countrySel.options[countrySel.selectedIndex]
          : null;

      const rows = [
        ["PROFILE", selectedProfile ? selectedProfile.textContent.trim() : "-"],
        ["COUNTRY", countryOption ? countryOption.text : "-"],
        ["FULL NAME", data.get("full_name") || "-"],
        ["PHONE", data.get("phone") || "-"],
        ["EMAIL", data.get("email") || "-"],
        ["GENDER", data.get("gender") || "-"],
        ["DATE OF BIRTH", data.get("date_of_birth") || "-"],
        ["NATIONAL ID", data.get("national_id_number") || "-"],
        ["PASSPORT", data.get("passport_number") || "-"],
        ["FATHER'S NAME", data.get("father_name") || "-"],
        ["MOTHER'S NAME", data.get("mother_name") || "-"],
      ];

      if (isChina()) {
        rows.push(["--- CHINA INFO ---", "---"]);
        rows.push(["EMPLOYER", data.get("employer_name") || "-"]);
        rows.push(["CITY TO STAY", data.get("city_to_stay") || "-"]);
        rows.push(["ARRIVAL", data.get("arrival_date") || "-"]);
        rows.push(["DEPARTURE", data.get("departure_date") || "-"]);
      }

      reviewPanel.innerHTML = "";

      rows.forEach(function (row) {
        if (row[0].includes("---")) {
          const divider = document.createElement("div");
          divider.className =
            "font-bold text-emerald-800 text-center py-2 mt-4 border-t border-slate-200";
          divider.textContent = t("chinaInfo");
          reviewPanel.appendChild(divider);
          return;
        }
        const line = document.createElement("div");
        line.className =
          "flex justify-between border-b border-slate-200 py-2 last:border-0";
        const label = document.createElement("span");
        label.className = "text-slate-500 font-medium";
        label.textContent = row[0];
        const value = document.createElement("span");
        value.className = "font-bold text-slate-800 text-right";
        value.textContent = row[1];
        line.appendChild(label);
        line.appendChild(value);
        reviewPanel.appendChild(line);
      });
    }

    function stopOtpCountdown() {
      if (otpCountdownInterval !== null) {
        clearInterval(otpCountdownInterval);
        otpCountdownInterval = null;
      }
    }
    function updateOtpCountdownDisplay() {
      if (!otpModalCountdown) return;
      var m = Math.floor(otpRemainingSeconds / 60);
      var s = otpRemainingSeconds % 60;
      otpModalCountdown.textContent = m + ":" + (s < 10 ? "0" : "") + s;
    }
    function tickOtpCountdown() {
      otpRemainingSeconds -= 1;
      if (otpRemainingSeconds <= 0) {
        otpRemainingSeconds = 0;
        updateOtpCountdownDisplay();
        stopOtpCountdown();
        if (otpModalVerify) otpModalVerify.disabled = true;
        showOtpMessage("Code expired. Please resend.", true);
        return;
      }
      updateOtpCountdownDisplay();
    }
    function resetOtpCountdown() {
      stopOtpCountdown();
      otpRemainingSeconds = 300;
      updateOtpCountdownDisplay();
      otpCountdownInterval = setInterval(tickOtpCountdown, 1000);
    }
    function showOtpMessage(message, isError) {
      if (!otpModalMessage) return;
      otpModalMessage.textContent = message;
      otpModalMessage.className =
        "text-sm font-medium mb-3 " +
        (isError ? "text-red-600" : "text-emerald-600");
    }

    function openOtpModal() {
      if (!otpModal) return;
      const phone = getValue("phone");
      if (!isValidBDPhone(phone)) {
        alert(t("validPhone"));
        return;
      }
      if (applicationSubmitting || otpSending) return;
      verifiedPhone = "";
      if (otpModalPhone) otpModalPhone.textContent = phone;
      if (otpModalPhoneEdit) otpModalPhoneEdit.classList.add("hidden");
      if (otpModalEditPhone) otpModalEditPhone.classList.remove("hidden");
      if (otpModalCountdown) otpModalCountdown.textContent = "5:00";
      if (otpModalInput) {
        otpModalInput.value = "";
        otpModalInput.classList.remove("hidden");
      }
      if (otpModalVerify) {
        otpModalVerify.classList.remove("hidden");
        otpModalVerify.disabled = true;
        otpModalVerify.textContent = t("verifySubmit");
      }
      if (otpModalResend) {
        otpModalResend.classList.remove("hidden");
        otpModalResend.disabled = true;
      }
      showOtpMessage("Sending verification code...", false);
      otpModal.classList.remove("hidden");
      sendOtp();
    }

    function closeOtpModal() {
      if (!otpModal) return;
      stopOtpCountdown();
      if (otpModalPhoneEdit) otpModalPhoneEdit.classList.add("hidden");
      if (otpModalEditPhone) otpModalEditPhone.classList.remove("hidden");
      otpModal.classList.add("hidden");
      if (otpModalInput) otpModalInput.value = "";
      if (submitBtn && !applicationSubmitting) {
        submitBtn.disabled = false;
        submitBtn.textContent = t("submitApplication");
      }
    }

    function sendOtp() {
      const phone = getValue("phone");
      if (!isValidBDPhone(phone)) {
        showOtpMessage("Please enter a valid phone number.", true);
        return;
      }
      if (otpSending) return;
      stopOtpCountdown();
      otpSending = true;
      if (otpModalResend) otpModalResend.disabled = true;
      showOtpMessage("Sending OTP to " + phone + "...", false);

      const fd = new FormData();
      fd.append("phone", phone);
      const csrfInput = form.querySelector('[name="csrfmiddlewaretoken"]');
      if (csrfInput) fd.append("csrfmiddlewaretoken", csrfInput.value);

      fetch("/send-otp/", {
        method: "POST",
        body: fd,
        credentials: "same-origin",
      })
        .then((res) => res.json().then((data) => ({ ok: res.ok, data: data })))
        .then((result) => {
          otpSending = false;
          if (!result.ok || result.data.error) {
            showOtpMessage(result.data.error || t("otpFaile"), true);
            if (otpModalResend) otpModalResend.disabled = false;
            return;
          }
          if (result.data.sms_sent)
            showOtpMessage(t("otpSent"), false);
          else if (result.data.debug && result.data.otp) {
            var reason = result.data.sms_error
              ? " (gateway: " + result.data.sms_error + ")"
              : "";
            showOtpMessage(
              "SMS not sent" + reason + ". DEBUG OTP: " + result.data.otp,
              false,
            );
          } else
            showOtpMessage(
              "OTP sent successfully. Please check your phone.",
              false,
            );

          resetOtpCountdown();
          if (otpModalInput) otpModalInput.focus();
          if (otpModalVerify) otpModalVerify.disabled = false;
          if (otpModalResend) otpModalResend.disabled = false;
        })
        .catch(() => {
          otpSending = false;
          showOtpMessage(t("networkError"), true);
          if (otpModalResend) otpModalResend.disabled = false;
        });
    }

    function verifyOtp() {
      if (otpVerifying || applicationSubmitting) return;
      const phone = getValue("phone");
      const otp = otpModalInput ? otpModalInput.value.trim() : "";
      if (!/^\d{6}$/.test(otp)) {
        showOtpMessage(t("otpInvalid"), true);
        return;
      }
      if (!isValidBDPhone(phone)) {
        showOtpMessage("Please enter a valid phone number.", true);
        return;
      }

      otpVerifying = true;
      if (otpModalVerify) {
        otpModalVerify.disabled = true;
        otpModalVerify.textContent = t("verifying");
      }

      const fd = new FormData();
      fd.append("phone", phone);
      fd.append("otp", otp);
      const csrfInput = form.querySelector('[name="csrfmiddlewaretoken"]');
      if (csrfInput) fd.append("csrfmiddlewaretoken", csrfInput.value);

      fetch("/verify-otp/", {
        method: "POST",
        body: fd,
        credentials: "same-origin",
      })
        .then((res) => res.json().then((data) => ({ ok: res.ok, data: data })))
        .then((result) => {
          otpVerifying = false;
          if (!result.ok || result.data.error) {
            showOtpMessage(
              result.data.error || t("otpVerificationFailed"),
              true,
            );
            if (otpModalVerify) {
              otpModalVerify.disabled = false;
              otpModalVerify.textContent = t("verifySubmit");
            }
            return;
          }
          stopOtpCountdown();
          verifiedPhone = phone;
          showOtpMessage(
            t("otpVerified"),
            false,
          );
          submitApplication();
        })
        .catch(() => {
          otpVerifying = false;
          showOtpMessage(
            "Network error during verification. Please try again.",
            true,
          );
          if (otpModalVerify) {
            otpModalVerify.disabled = false;
            otpModalVerify.textContent = t("verifySubmit");
          }
        });
    }

    function submitApplication() {
      if (applicationSubmitting) return;
      if (!verifiedPhone || verifiedPhone !== getValue("phone")) {
        showOtpMessage("Please verify the current phone number first.", true);
        return;
      }
      applicationSubmitting = true;
      if (otpModalVerify) {
        otpModalVerify.disabled = true;
        otpModalVerify.textContent = t("submitting");
      }
      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.textContent = t("submitting");
      }
      HTMLFormElement.prototype.submit.call(form);
    }

    if (submitBtn) {
      submitBtn.disabled = false;
      submitBtn.addEventListener("click", function (event) {
        event.preventDefault();
        if (applicationSubmitting || otpSending) return;
        if (!validateRequiredContact()) return;
        openOtpModal();
      });
    }

    if (nextBtn) {
      nextBtn.addEventListener("click", function () {
        if (current === 1 && (!profileInput || !profileInput.value)) {
          alert(t("selectProfile"));
          return;
        }
        if (current === 2 && (!countrySel || !countrySel.value)) {
          alert(t("selectCountry"));
          return;
        }
        if (current === 3 && !validateRequiredContact()) return;
        showStep(getNextStep(current));
      });
    }

    if (prevBtn) {
      prevBtn.addEventListener("click", function () {
        showStep(getPreviousStep(current));
      });
    }

    if (otpModalEditPhone) {
      otpModalEditPhone.addEventListener("click", function (e) {
        e.preventDefault();
        if (otpModalPhoneEdit) otpModalPhoneEdit.classList.remove("hidden");
        otpModalEditPhone.classList.add("hidden");
        if (otpModalPhoneInput) {
          otpModalPhoneInput.value = getValue("phone") || "";
          otpModalPhoneInput.focus();
        }
      });
    }
    if (otpModalPhoneCancelEdit) {
      otpModalPhoneCancelEdit.addEventListener("click", function (e) {
        e.preventDefault();
        if (otpModalPhoneEdit) otpModalPhoneEdit.classList.add("hidden");
        if (otpModalEditPhone) otpModalEditPhone.classList.remove("hidden");
        if (otpModalPhoneInput) otpModalPhoneInput.value = "";
      });
    }

    if (otpModalPhoneSave) {
      otpModalPhoneSave.addEventListener("click", function (e) {
        e.preventDefault();
        var newPhone = otpModalPhoneInput
          ? otpModalPhoneInput.value.replace(/\D/g, "").slice(0, 11)
          : "";
        if (!isValidBDPhone(newPhone)) {
          showOtpMessage("Please enter a valid Bangladesh phone number.", true);
          return;
        }

        var formPhoneInput = form.querySelector('[name="phone"]');
        if (formPhoneInput) {
          formPhoneInput.value = newPhone;
          formPhoneInput.dispatchEvent(new Event("input", { bubbles: true }));
          formPhoneInput.dispatchEvent(new Event("change", { bubbles: true }));
        }

        if (otpModalPhone) otpModalPhone.textContent = newPhone;
        if (typeof buildReview === "function") buildReview();
        if (otpModalPhoneEdit) otpModalPhoneEdit.classList.add("hidden");
        if (otpModalEditPhone) otpModalEditPhone.classList.remove("hidden");
        if (otpModalInput) otpModalInput.value = "";
        if (otpModalVerify) otpModalVerify.disabled = true;
        verifiedPhone = "";
        showOtpMessage("Sending OTP to " + newPhone + "...", false);
        sendOtp();
      });
    }

    if (otpModalPhoneInput) enforceNumericOnly(otpModalPhoneInput, 11, true);
    if (otpModalVerify)
      otpModalVerify.addEventListener("click", function (e) {
        e.preventDefault();
        verifyOtp();
      });
    if (otpModalCancel)
      otpModalCancel.addEventListener("click", function (e) {
        e.preventDefault();
        closeOtpModal();
      });
    if (otpModalResend)
      otpModalResend.addEventListener("click", function (e) {
        e.preventDefault();
        if (otpSending || otpVerifying) return;
        if (otpModalInput) otpModalInput.value = "";
        if (otpModalVerify) otpModalVerify.disabled = true;
        sendOtp();
      });

    if (otpModalInput) {
      otpModalInput.addEventListener("input", function () {
        this.value = this.value.replace(/\D/g, "").slice(0, 6);
      });
      otpModalInput.addEventListener("keydown", function (event) {
        if (event.key === "Enter") {
          event.preventDefault();
          if (otpModalVerify && !otpModalVerify.disabled) verifyOtp();
        }
      });
    }

    // Preserve application fields when switching English/Bangla.
    const languageStateKey =
      "visa_form_language_state:" + window.location.pathname;
    const languageRestoreKey = languageStateKey + ":restore";

    function saveApplicationLanguageState() {
      try {
        const fields = [];
        const indexes = Object.create(null);

        Array.from(form.elements).forEach(function (element) {
          const name = element.name;
          if (!name) return;

          const type = String(element.type || "").toLowerCase();

          if (
            type === "file" ||
            type === "password" ||
            type === "submit" ||
            type === "button" ||
            type === "reset" ||
            name === "csrfmiddlewaretoken" ||
            /otp/i.test(name) ||
            /otp/i.test(element.id || "")
          ) {
            return;
          }

          const index = indexes[name] || 0;
          indexes[name] = index + 1;

          const record = {
            name: name,
            index: index,
            type: type
          };

          if (type === "checkbox" || type === "radio") {
            record.checked = element.checked;
            record.value = element.value;
          } else if (
            element.tagName === "SELECT" &&
            element.multiple
          ) {
            record.selectedValues = Array.from(element.options)
              .filter(function (option) {
                return option.selected;
              })
              .map(function (option) {
                return option.value;
              });
          } else {
            record.value = element.value;
          }

          fields.push(record);
        });

        sessionStorage.setItem(
          languageStateKey,
          JSON.stringify({ fields: fields })
        );

        sessionStorage.setItem(languageRestoreKey, "1");
      } catch (error) {
        console.warn("Could not preserve application form data:", error);
      }
    }

    function restoreApplicationLanguageState() {
      if (sessionStorage.getItem(languageRestoreKey) !== "1") return;

      let savedState = null;

      try {
        const rawState = sessionStorage.getItem(languageStateKey);
        if (rawState) savedState = JSON.parse(rawState);
      } catch (error) {
        console.warn("Could not read saved application form data:", error);
      }

      // Consume the one-time restoration flag.
      sessionStorage.removeItem(languageRestoreKey);
      sessionStorage.removeItem(languageStateKey);

      if (!savedState || !Array.isArray(savedState.fields)) return;

      function restoreRecord(record) {
        const controls = Array.from(form.elements).filter(function (element) {
          return element.name === record.name;
        });

        const element = controls[record.index];
        if (!element) return;

        const type = String(element.type || "").toLowerCase();

        if (type === "checkbox" || type === "radio") {
          element.checked = !!record.checked;
        } else if (
          element.tagName === "SELECT" &&
          element.multiple
        ) {
          const selected = record.selectedValues || [];
          Array.from(element.options).forEach(function (option) {
            option.selected = selected.includes(option.value);
          });
        } else if (type !== "file") {
          element.value = record.value == null ? "" : record.value;

          if (element._flatpickr && record.value) {
            element._flatpickr.setDate(record.value, false);
          }
        }
      }

      function restoreName(name) {
        savedState.fields
          .filter(function (record) {
            return record.name === name;
          })
          .forEach(restoreRecord);
      }

      // Restore conditional selections before rebuilding their sections.
      restoreName("marital_status");
      restoreName("has_children");

      syncChinaConditionalUI();

      // Recreate the saved number of dynamic child rows.
      let savedChildCount = 0;

      savedState.fields.forEach(function (record) {
        const match = /^child_name_(\d+)$/.exec(record.name);
        if (match) {
          savedChildCount = Math.max(
            savedChildCount,
            parseInt(match[1], 10) + 1
          );
        }
      });

      if (
        isChina() &&
        chinaHasChildren &&
        chinaHasChildren.value === "yes" &&
        childrenContainer
      ) {
        while (
          childrenContainer.querySelectorAll(".child-row").length <
          Math.max(savedChildCount, 1)
        ) {
          childrenContainer.appendChild(makeChildRow());
        }
      }

      // Restore all ordinary fields, including spouse and child details.
      savedState.fields.forEach(restoreRecord);
    }

    // Save synchronously before the language-switch navigation.
    document
      .querySelectorAll('a[href*="switch_language_redirect"]')
      .forEach(function (link) {
        link.addEventListener("click", saveApplicationLanguageState);
      });

    // Automatically preserve form data on field changes and page navigation.
    form.addEventListener("input", saveApplicationLanguageState);
    form.addEventListener("change", saveApplicationLanguageState);
    window.addEventListener("pagehide", saveApplicationLanguageState);
    form.addEventListener("input", saveDraft);
    form.addEventListener("change", saveDraft);
    window.addEventListener("pagehide", saveDraft);
    if (clearDraftBtn) {
      clearDraftBtn.addEventListener("click", function () {
        sessionStorage.removeItem(draftKey);
        window.location.reload();
      });
    }
    // Restore only after a language-switch reload, not an ordinary refresh.
    restoreApplicationLanguageState();
    let initialStep = 1;
    if (hasErrors) initialStep = 3;
    else {
      const hashMatch = (window.location.hash || "").match(/^#step-(\d+)$/);
      if (hashMatch) initialStep = parseInt(hashMatch[1], 10);
      else
        initialStep = parseInt(sessionStorage.getItem("visa_step") || "1", 10);
    }

    if (Number.isNaN(initialStep)) initialStep = 1;
    if (initialStep === 5 && !isChina()) initialStep = 6;
    if (initialStep < 1 || initialStep > 6) initialStep = 1;

    showStep(initialStep);
  });
})();
