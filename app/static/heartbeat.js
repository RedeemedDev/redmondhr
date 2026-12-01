/* Keep the desktop launcher alive while any RedmondHR page is open.
   The server shuts down only after check-ins stop. A refresh is another check-in.
   pagehide uses sendBeacon as a hint, not as the only signal. */
(function () {
  var URL = "/heartbeat";
  var INTERVAL_MS = 5000;

  function ping() {
    fetch(URL, {
      method: "POST",
      keepalive: true,
      credentials: "same-origin",
    }).catch(function () {});
  }

  ping();
  window.setInterval(ping, INTERVAL_MS);

  document.addEventListener("visibilitychange", function () {
    if (document.visibilityState === "visible") ping();
  });

  window.addEventListener("pagehide", function () {
    if (navigator.sendBeacon) {
      navigator.sendBeacon(URL);
    } else {
      ping();
    }
  });

  /* Holding a Web Lock keeps background-tab timers from being clamped to
     once a minute, so an open tab still checks in inside the idle window. */
  if (navigator.locks && navigator.locks.request) {
    navigator.locks.request("redmondhr-open", { mode: "shared" }, function () {
      return new Promise(function () {});
    }).catch(function () {});
  }
})();
