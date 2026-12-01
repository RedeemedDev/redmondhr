/* Format employee fields when the cursor leaves them.
   The same rules run on the server if the page is saved without this script. */
(function () {
  function formatPhone(raw) {
    var value = (raw || "").trim();
    if (!value) return "";
    var main = value;
    var extension = "";
    var match = value.match(/^(.*?)(?:\s*(?:ext\.?|extension|x)\s*(\d+))\s*$/i);
    if (match && match[1].trim()) {
      main = match[1].trim().replace(/[,;-]+$/, "");
      extension = match[2];
    }
    var digits = main.replace(/\D/g, "");
    if (digits.length !== 10) return value;
    var formatted = "(" + digits.slice(0, 3) + ") " + digits.slice(3, 6) + "-" + digits.slice(6);
    return extension ? formatted + " x" + extension : formatted;
  }

  function formatWage(raw) {
    var value = (raw || "").trim();
    if (!value) return "";
    var body = value.replace(/\s*(?:\/hr|\/hour|per hour)\s*$/i, "").trim();
    body = body.replace(/\$/g, "").replace(/\s/g, "");
    if (body.indexOf(".") !== -1) {
      var numeric = body.replace(/,/g, "");
      if (/^\d*\.\d*$/.test(numeric) && numeric !== ".") {
        var num = Number(numeric);
        if (!isFinite(num)) return value;
        return "$" + num.toFixed(2);
      }
      return value;
    }
    if (/^\d+$/.test(body)) {
      if (body.length >= 5) return value;
      if (body.length <= 2) return "$" + Number(body).toFixed(2);
      return "$" + (Number(body) / 100).toFixed(2);
    }
    return value;
  }

  function formatLicence(raw) {
    var value = (raw || "").trim();
    if (!value) return "";
    var compact = value.toUpperCase().replace(/[^A-Z0-9]/g, "");
    if (!/^[A-Z]\d{14}$/.test(compact)) return value;
    return compact.charAt(0) + compact.slice(1, 5) + "-" + compact.slice(5, 10) + "-" + compact.slice(10);
  }

  function formatHealth(raw) {
    var value = (raw || "").trim();
    if (!value) return "";
    var compact = value.toUpperCase().replace(/[^A-Z0-9]/g, "");
    var match = compact.match(/^(\d{10})([A-Z]{2})?$/);
    if (!match) return value;
    var digits = match[1];
    var formatted = digits.slice(0, 4) + "-" + digits.slice(4, 7) + "-" + digits.slice(7);
    return match[2] ? formatted + "-" + match[2] : formatted;
  }

  function formatAddress(raw) {
    var value = raw || "";
    return value.replace(
      /\b([ABCEGHJ-NPRSTVXY]\d[ABCEGHJ-NPRSTV-Z])[ -]?(\d[ABCEGHJ-NPRSTV-Z]\d)\b/gi,
      function (whole, left, right) {
        return left.toUpperCase() + " " + right.toUpperCase();
      }
    );
  }

  function formatField(kind, value) {
    if (kind === "phone") return formatPhone(value);
    if (kind === "wage") return formatWage(value);
    if (kind === "licence") return formatLicence(value);
    if (kind === "health") return formatHealth(value);
    if (kind === "address") return formatAddress(value);
    return value;
  }

  document.addEventListener("focusout", function (event) {
    var input = event.target;
    if (!input || !input.getAttribute) return;
    var kind = input.getAttribute("data-format");
    if (!kind) return;
    var next = formatField(kind, input.value);
    if (next !== input.value) input.value = next;
  });

  function bindDateGate(input) {
    var form = input.form;
    if (!form) return;
    var button = form.querySelector("[data-requires-date]");
    if (!button) return;
    function sync() {
      button.disabled = !input.value;
    }
    input.addEventListener("input", sync);
    input.addEventListener("change", sync);
    sync();
  }

  function start() {
    var dates = document.querySelectorAll("[data-date-gate]");
    for (var i = 0; i < dates.length; i++) bindDateGate(dates[i]);

    document.addEventListener("click", function (event) {
      var target = event.target;
      if (!target || !target.closest) return;
      var open = target.closest("[data-edit-toggle]");
      if (open) {
        var row = document.getElementById("history-edit-" + open.getAttribute("data-edit-toggle"));
        if (row) row.hidden = !row.hidden;
        return;
      }
      var cancel = target.closest("[data-edit-cancel]");
      if (cancel) {
        var editRow = document.getElementById("history-edit-" + cancel.getAttribute("data-edit-cancel"));
        if (editRow) editRow.hidden = true;
      }
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start);
  } else {
    start();
  }
})();
