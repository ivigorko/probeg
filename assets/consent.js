(function () {
  'use strict';
  const key = 'probeg-consent';
  const counter = Number(document.currentScript.dataset.metrikaCounter);
  const banner = document.getElementById('cookieBanner');
  const prefs = document.getElementById('openCookiePrefs');
  let loaded = false;
  let timer;
  let saved;
  try { saved = localStorage.getItem(key); } catch { saved = null; }
  let analyticsAccepted = saved === 'accept';
  window.probegAnalyticsAllowed = () => analyticsAccepted && loaded;

  function loadYandexMetrika() {
    if (loaded || counter !== 103646147) return;
    loaded = true;
    const queue = window.ym = window.ym || function () {
      (queue.a = queue.a || []).push(arguments);
    };
    queue.l = Date.now();
    const tag = document.createElement('script');
    tag.async = true;
    tag.src = 'https://mc.yandex.ru/metrika/tag.js?id=' + counter;
    document.head.appendChild(tag);
    queue(counter, 'init', {
      ssr: true, webvisor: true, clickmap: true, referrer: document.referrer,
      url: location.href, accurateTrackBounce: true, trackLinks: true
    });
  }

  function show() {
    clearTimeout(timer);
    banner.inert = false;
    banner.classList.add('show');
  }

  function decide(value) {
    analyticsAccepted = value === 'accept';
    clearTimeout(timer);
    try { localStorage.setItem(key, value); } catch { /* Выбор действует в текущем окне. */ }
    banner.classList.remove('show');
    banner.inert = true;
    if (value === 'accept') loadYandexMetrika();
    if (value === 'reject' && loaded) {
      window.ym(counter, 'destruct');
      location.reload();
    }
  }

  if (saved === 'accept') loadYandexMetrika();
  window.addEventListener('storage', function (event) {
    if ((event.key === key || event.key === null) && loaded && event.newValue !== 'accept') {
      analyticsAccepted = false;
      location.reload();
    }
  });
  if (!banner) return;
  banner.inert = true;
  if (saved !== 'reject' && saved !== 'accept') {
    if (banner.hasAttribute('data-immediate')) show();
    else timer = setTimeout(show, 700);
  }
  document.getElementById('cookieAccept').addEventListener('click', function () { decide('accept'); });
  document.getElementById('cookieReject').addEventListener('click', function () { decide('reject'); });
  if (prefs) prefs.addEventListener('click', function () {
    show();
    document.getElementById('cookieAccept').focus({ preventScroll: true });
  });
}());
