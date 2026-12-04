/* QR panel of «Домашній екран»: the only part of the dashboard that needs the Media Remote server.
 *
 * The page is opened via file://, so it cannot read anything from the server (no fetch/CORS). It only
 * displays an <img> served by http://127.0.0.1:<port>/api/dashboard/qr.svg, which the server serves to
 * this computer only (loopback). An image cannot be read by scripts of other origins, so the access
 * token inside the QR code is never exposed to web pages or to other devices on the network.
 *
 * States: loading -> online (QR shown, refreshed every 20 s) / offline (retry every few seconds).
 */
(function () {
  'use strict';
  var cfg = window.MEDIA_REMOTE_LOCAL || {};
  var port = Number(cfg.port) || 8765;
  var panel = document.getElementById('remote-panel');
  if (!panel) return;
  var box = document.getElementById('qr-box');
  var offlineIcon = document.getElementById('offline-icon');
  var hint = document.getElementById('qr-hint');
  var offlineText = document.getElementById('offline-text');

  var REFRESH_ONLINE = 20000;
  var RETRY_FAST = 3000;
  var RETRY_SLOW = 10000;
  var TIMEOUT = 6000;
  var failures = 0;
  var timer = null;
  var pending = null;

  function setState(state) {
    panel.className = 'remote-panel state-' + state;
    var online = state === 'online';
    var offline = state === 'offline';
    offlineIcon.hidden = !offline;
    hint.hidden = !online && state !== 'loading';
    offlineText.hidden = !offline;
    var img = box.querySelector('img');
    if (img && !online) box.removeChild(img);
  }

  function schedule(delay) {
    clearTimeout(timer);
    timer = setTimeout(load, delay);
  }

  function load() {
    clearTimeout(timer);
    if (document.hidden) return; // resumed by visibilitychange
    if (pending) pending.cancel();
    var probe = new Image();
    var done = false;
    var guard = setTimeout(function () { finish(false); }, TIMEOUT);
    function finish(ok) {
      if (done) return;
      done = true;
      clearTimeout(guard);
      pending = null;
      if (ok) {
        failures = 0;
        probe.alt = '';
        probe.width = probe.height = 1; // real size comes from CSS
        probe.className = 'qr';
        var old = box.querySelector('img');
        if (old) box.replaceChild(probe, old);
        else box.appendChild(probe);
        setState('online');
        schedule(REFRESH_ONLINE);
      } else {
        failures += 1;
        setState('offline');
        schedule(failures < 20 ? RETRY_FAST : RETRY_SLOW);
      }
    }
    pending = { cancel: function () { done = true; clearTimeout(guard); probe.onload = probe.onerror = null; } };
    probe.onload = function () { finish(probe.naturalWidth > 0); };
    probe.onerror = function () { finish(false); };
    // A unique URL per request: never shows a stale cached QR code.
    probe.src = 'http://127.0.0.1:' + port + '/api/dashboard/qr.svg?t=' + Date.now();
  }

  document.addEventListener('visibilitychange', function () {
    if (!document.hidden) load();
  });
  window.addEventListener('online', load);
  setState('loading');
  load();
})();
