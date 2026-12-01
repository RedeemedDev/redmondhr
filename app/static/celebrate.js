/* Dashboard clear celebration. Local only: canvas confetti and a Web Audio ding. */
(function () {
  var STORAGE_KEY = "redmondhr-sound";
  var audioCtx = null;

  function reducedMotion() {
    return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  }

  function soundEnabled() {
    try {
      return localStorage.getItem(STORAGE_KEY) !== "off";
    } catch (err) {
      return true;
    }
  }

  function rememberSound(on) {
    try {
      localStorage.setItem(STORAGE_KEY, on ? "on" : "off");
    } catch (err) {
      /* private mode */
    }
  }

  function palette() {
    var style = getComputedStyle(document.documentElement);
    function pick(name, fallback) {
      var value = (style.getPropertyValue(name) || "").trim();
      return value || fallback;
    }
    return [
      pick("--accent", "#861c22"),
      pick("--accent-hover", "#641519"),
      pick("--ink", "#222222"),
      pick("--white", "#ffffff"),
      pick("--gold", "#c6a15b"),
    ];
  }

  function primeAudio() {
    if (!soundEnabled()) return;
    var AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    if (!audioCtx) audioCtx = new AC();
    if (audioCtx.state === "suspended") audioCtx.resume();
  }

  function ding(big) {
    if (!soundEnabled() || !audioCtx) return;
    var now = audioCtx.currentTime;
    var notes = big ? [784, 1174] : [880];
    notes.forEach(function (freq, index) {
      var osc = audioCtx.createOscillator();
      var gain = audioCtx.createGain();
      osc.type = "sine";
      osc.frequency.value = freq;
      var start = now + index * 0.08;
      gain.gain.setValueAtTime(0.0001, start);
      gain.gain.exponentialRampToValueAtTime(0.03, start + 0.015);
      gain.gain.exponentialRampToValueAtTime(0.0001, start + 0.2);
      osc.connect(gain);
      gain.connect(audioCtx.destination);
      osc.start(start);
      osc.stop(start + 0.22);
    });
  }

  function confetti(x, y, big) {
    if (reducedMotion()) return;
    var colors = palette();
    var canvas = document.createElement("canvas");
    canvas.className = "confetti-layer";
    var dpr = Math.min(window.devicePixelRatio || 1, 2);
    var width = window.innerWidth;
    var height = window.innerHeight;
    canvas.width = Math.floor(width * dpr);
    canvas.height = Math.floor(height * dpr);
    canvas.style.width = width + "px";
    canvas.style.height = height + "px";
    document.body.appendChild(canvas);
    var ctx = canvas.getContext("2d");
    ctx.scale(dpr, dpr);
    var count = big ? 96 : 34;
    var pieces = [];
    for (var i = 0; i < count; i++) {
      var angle = (Math.PI * 2 * i) / count + (Math.random() - 0.5) * 0.5;
      var speed = (big ? 6.5 : 3.4) + Math.random() * (big ? 5.5 : 3.2);
      pieces.push({
        x: x,
        y: y,
        vx: Math.cos(angle) * speed,
        vy: Math.sin(angle) * speed - (big ? 2.4 : 1.2),
        g: 0.16 + Math.random() * 0.08,
        w: 5 + Math.random() * (big ? 5 : 3),
        h: 7 + Math.random() * 5,
        rot: Math.random() * Math.PI,
        vr: (Math.random() - 0.5) * 0.28,
        color: colors[i % colors.length],
        life: 1,
      });
    }
    function frame() {
      ctx.clearRect(0, 0, width, height);
      var alive = false;
      pieces.forEach(function (piece) {
        piece.vy += piece.g;
        piece.x += piece.vx;
        piece.y += piece.vy;
        piece.vx *= 0.99;
        piece.rot += piece.vr;
        piece.life -= big ? 0.012 : 0.02;
        if (piece.life <= 0) return;
        alive = true;
        ctx.save();
        ctx.translate(piece.x, piece.y);
        ctx.rotate(piece.rot);
        ctx.globalAlpha = Math.max(piece.life, 0);
        ctx.fillStyle = piece.color;
        ctx.fillRect(-piece.w / 2, -piece.h / 2, piece.w, piece.h);
        ctx.strokeStyle = "rgba(34, 34, 34, 0.35)";
        ctx.lineWidth = 1;
        ctx.strokeRect(-piece.w / 2, -piece.h / 2, piece.w, piece.h);
        ctx.restore();
      });
      if (alive) requestAnimationFrame(frame);
      else canvas.remove();
    }
    requestAnimationFrame(frame);
  }

  function updateCount(status) {
    var id = status === "overdue" || status === "flag" ? "overdue-count" : "soon-count";
    var el = document.getElementById(id);
    if (!el) return;
    var next = Math.max(0, (parseInt(el.textContent, 10) || 0) - 1);
    el.textContent = String(next);
  }

  function paintSound(button) {
    var on = soundEnabled();
    button.setAttribute("aria-pressed", on ? "true" : "false");
    button.setAttribute(
      "aria-label",
      on ? "Sound on. Mute celebration sounds." : "Sound off. Turn celebration sounds on."
    );
    button.classList.toggle("is-muted", !on);
  }

  function showCaughtUp() {
    var banner = document.getElementById("caught-up");
    if (banner) banner.hidden = false;
  }

  function emptyBox(box) {
    var scroll = box.querySelector(".reminder-scroll");
    if (scroll) scroll.remove();
    var table = box.querySelector("table");
    if (table) table.remove();
    if (!box.querySelector(".nothing-due")) {
      var note = document.createElement("p");
      note.className = "muted nothing-due";
      note.textContent = "Nothing due";
      box.appendChild(note);
    }
  }

  function finish(row, box, origin) {
    var big = box.querySelectorAll(".reminder-row").length === 1;
    row.remove();
    if (!box.querySelector(".reminder-row")) emptyBox(box);
    confetti(origin.x, origin.y, big);
    ding(big);
    if (!document.querySelector(".reminder-row")) showCaughtUp();
  }

  function onSubmit(event) {
    var form = event.target;
    if (!form || form.tagName !== "FORM") return;
    var row = form.closest("tr");
    var box = form.closest(".reminder-box");
    if (!row || !box || row.classList.contains("is-clearing")) return;
    event.preventDefault();
    var button = form.querySelector("button");
    var status = row.getAttribute("data-status") || "";
    var rect = button.getBoundingClientRect();
    var origin = {
      x: rect.left + rect.width / 2,
      y: rect.top + rect.height / 2,
    };
    if (button) button.disabled = true;
    primeAudio();

    var motion = !reducedMotion();
    if (motion) {
      var mark = document.createElement("span");
      mark.className = "clear-check";
      mark.setAttribute("aria-hidden", "true");
      mark.textContent = "\u2713";
      var first = row.querySelector("td");
      if (first) first.insertBefore(mark, first.firstChild);
      row.classList.add("is-clearing");
    }

    var body = new FormData(form);
    fetch(form.action, {
      method: "POST",
      body: body,
      headers: { Accept: "application/json" },
      credentials: "same-origin",
    })
      .then(function (res) {
        var type = res.headers.get("content-type") || "";
        if (!res.ok || type.indexOf("application/json") === -1) {
          throw new Error("fallback");
        }
        return res.json();
      })
      .then(function () {
        updateCount(status);
        if (!motion) {
          finish(row, box, origin);
          return;
        }
        window.setTimeout(function () {
          finish(row, box, origin);
        }, 700);
      })
      .catch(function () {
        HTMLFormElement.prototype.submit.call(form);
      });
  }

  function onWindowChange(event) {
    var input = event.target;
    if (!input || !input.classList || !input.classList.contains("window-days")) return;
    var form = input.form;
    if (!form) return;
    if (!input.checkValidity()) {
      input.reportValidity();
      return;
    }
    if (typeof form.requestSubmit === "function") form.requestSubmit();
    else form.submit();
  }

  function start() {
    var root = document.getElementById("reminders");
    if (!root) return;
    root.addEventListener("submit", onSubmit);
    root.addEventListener("change", onWindowChange);
    var toggle = document.getElementById("sound-toggle");
    if (!toggle) return;
    paintSound(toggle);
    toggle.addEventListener("click", function () {
      var next = !soundEnabled();
      rememberSound(next);
      paintSound(toggle);
      if (next) {
        primeAudio();
        ding(false);
      }
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start);
  } else {
    start();
  }
})();
