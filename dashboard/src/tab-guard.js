/* One «Домашній екран» tab: when Media Remote opens the dashboard (after Windows sign-in, or from the
 * phone's Home / Music / Ambience buttons), the newly opened tab stays and older dashboard tabs close.
 *
 * Why: Chrome opens its own start-up pages (or restores the last session) in addition to the page Media
 * Remote asks for, so after sign-in the dashboard used to appear twice. Repeated phone buttons also added
 * a tab each time.
 *
 * How (no extension, no browser automation):
 * - Media Remote opens pages with "#mr-open=…". Such a tab "claims" the dashboard in localStorage
 *   (shared by file:// pages) and refreshes the claim for a minute, so tabs that load later see it.
 * - Every other dashboard tab closes itself when it sees a newer claim. Browsers only let a script close
 *   a tab with a single history entry, so tabs the user navigated in are never closed; links inside the
 *   dashboard use location.replace() to keep it that way.
 * - Tabs the user opens without the marker (bookmark, Chrome start-up page) never close other tabs.
 */
(function () {
  'use strict';
  var KEY = 'mediaRemote.dashboardClaim';
  var TAB_KEY = 'mediaRemote.tabId';
  var HEARTBEAT = 2000;
  var CLAIM_FOR = 60000;
  var ALIVE = 6000;

  var opened = /(^#|&)mr-open=/.test(location.hash);
  if (opened) {
    try {
      // Never restore the marker with a Chrome session or reuse it on reload.
      history.replaceState(null, '', location.pathname + location.search);
    } catch (e) {}
  }

  var local, session;
  try {
    local = window.localStorage;
    session = window.sessionStorage;
  } catch (e) {
    return;
  }
  if (!local) return;

  var id;
  try {
    id = session && session.getItem(TAB_KEY);
    if (!id) {
      id = Date.now().toString(36) + Math.random().toString(36).slice(2, 10);
      if (session) session.setItem(TAB_KEY, id);
    }
  } catch (e) {
    id = Date.now().toString(36) + Math.random().toString(36).slice(2, 10);
  }

  function read(raw) {
    try {
      var c = JSON.parse(raw);
      return c && typeof c.id === 'string' && typeof c.start === 'number' && typeof c.t === 'number' ? c : null;
    } catch (e) {
      return null;
    }
  }

  function closeSelf() {
    // Only a tab with one history entry may be closed by script; others are left alone.
    if (history.length <= 1) window.close();
  }

  var myStart = null;
  function write() {
    try {
      local.setItem(KEY, JSON.stringify({ id: id, start: myStart, t: Date.now() }));
    } catch (e) {}
  }

  if (opened) {
    myStart = Date.now();
    write();
    var beat = setInterval(function () {
      if (Date.now() - myStart > CLAIM_FOR) clearInterval(beat);
      else write();
    }, HEARTBEAT);
  } else {
    var current = read(local.getItem(KEY));
    if (current && current.id !== id && Date.now() - current.t < ALIVE) closeSelf();
  }

  window.addEventListener('storage', function (e) {
    if (e.key !== KEY || !e.newValue) return;
    var c = read(e.newValue);
    if (c && c.id !== id && (myStart === null || c.start > myStart)) closeSelf();
  });

  window.addEventListener('pagehide', function () {
    if (myStart === null) return;
    var c = read(local.getItem(KEY));
    if (c && c.id === id) {
      try {
        local.removeItem(KEY);
      } catch (e) {}
    }
  });

  // Moving between the dashboard pages replaces the page, so the tab keeps a single history entry.
  document.addEventListener('click', function (e) {
    var a = e.target && e.target.closest ? e.target.closest('a[data-nav]') : null;
    if (!a || e.button !== 0 || e.ctrlKey || e.shiftKey || e.metaKey || e.altKey) return;
    e.preventDefault();
    location.replace(a.href);
  });
})();
