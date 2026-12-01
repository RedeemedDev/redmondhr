/* Tell the desktop launcher this page is open.
   A hidden tab does not need a timer. Browsers slow those down, and a quiet
   tab is still open. The server shuts down only after this page says it is
   leaving, and only if no other page checks in during a short grace period.
   A refresh or a move to another page sends a new check-in and cancels that. */
(function () {
  var URL = "/heartbeat";
  var pageId = Math.random().toString(36).slice(2) + Date.now().toString(36);

  function payload(closing) {
    var body = new URLSearchParams();
    body.set("page_id", pageId);
    if (closing) body.set("closing", "1");
    return body;
  }

  function ping() {
    fetch(URL, {
      method: "POST",
      body: payload(false),
      keepalive: true,
      credentials: "same-origin",
    }).catch(function () {});
  }

  function signalClose() {
    var body = payload(true);
    if (navigator.sendBeacon) {
      if (navigator.sendBeacon(URL, body)) return;
    }
    fetch(URL, {
      method: "POST",
      body: body,
      keepalive: true,
      credentials: "same-origin",
    }).catch(function () {});
  }

  ping();

  document.addEventListener("visibilitychange", ping);
  window.addEventListener("focus", ping);
  window.addEventListener("pageshow", ping);
  window.addEventListener("pagehide", signalClose);
})();
