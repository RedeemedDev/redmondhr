/* Keep date fields to a 4-digit year. New date inputs pick this up too. */
(function () {
  var MIN = "1900-01-01";
  var MAX = "2100-12-31";

  function cap(root) {
    var inputs = (root || document).querySelectorAll('input[type="date"]');
    for (var i = 0; i < inputs.length; i++) {
      if (!inputs[i].getAttribute("min")) inputs[i].setAttribute("min", MIN);
      if (!inputs[i].getAttribute("max")) inputs[i].setAttribute("max", MAX);
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () { cap(document); });
  } else {
    cap(document);
  }
})();
