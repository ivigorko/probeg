// Небольшие движения пальца и отскок у края страницы не меняют состояние меню.
(() => {
  const nav = document.querySelector('nav.nav, header.site-header');
  if (!nav) return;

  let pivot = window.scrollY;
  let hidden = false;
  function show() {
    pivot = window.scrollY;
    hidden = false;
    nav.classList.remove('nav-away');
  }

  function update() {
    const root = document.documentElement;
    const y = Math.max(0, Math.min(window.scrollY, root.scrollHeight - root.clientHeight));
    if (y <= nav.offsetHeight || document.body.classList.contains('menu-open') ||
        (nav.contains(document.activeElement) && document.activeElement.matches(':focus-visible'))) {
      if (hidden) show();
      pivot = y;
    } else if (hidden) {
      pivot = Math.max(pivot, y);
      if (pivot - y >= 8) show();
    } else {
      pivot = Math.min(pivot, y);
      if (y - pivot >= 24) {
        nav.classList.add('nav-away');
        hidden = true;
        pivot = y;
      }
    }
  }

  nav.addEventListener('focusin', show);
  window.addEventListener('pageshow', show);
  window.addEventListener('scroll', update, {passive: true});
})();
