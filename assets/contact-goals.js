(function () {
  'use strict';
  const counter = 103646147;

  function placement(link) {
    if (link.closest('#floatCta, .float-cta')) return 'floating';
    if (link.closest('dialog')) return 'booking_dialog';
    if (link.closest('.mobile-menu, .mobile-nav, .mobile-drawer')) return 'mobile_menu';
    if (link.closest('nav, .site-header, .nav, .topbar')) return 'navigation';
    if (link.closest('footer, .site-footer')) return 'footer';
    if (link.closest('.contact-row-link, .cta-contacts')) return 'contacts';
    if (link.closest('.hero, .blog-hero')) return 'hero';
    const section = link.closest('section[id]');
    if (section) return section.id;
    if (link.closest('article')) return 'article';
    if (link.closest('header')) return 'header';
    return 'content';
  }

  window.probegTrackContact = function (link, explicitPlacement) {
    if (!link || typeof window.probegAnalyticsAllowed !== 'function' ||
        !window.probegAnalyticsAllowed() || typeof window.ym !== 'function') return;
    let goal;
    let target;
    try { target = new URL(link.getAttribute('href'), window.location.origin); }
    catch { return; }
    if (target.protocol === 'tel:') goal = 'contact_phone_click';
    else if (target.protocol === 'https:' &&
      ['vk.com', 'www.vk.com', 'vk.me'].includes(target.hostname) &&
      target.pathname.replace(/\/$/, '').toLowerCase() === '/probeg_simf') goal = 'contact_vk_click';
    else return;
    let path = window.location.pathname.replace(/\/index\.html$/, '/');
    if (path === '/blog' || path === '/blog.html') path = '/blog/';
    window.ym(counter, 'reachGoal', goal, {
      page_path: path,
      placement: explicitPlacement || placement(link)
    });
  };

  document.addEventListener('click', function (event) {
    if (event.defaultPrevented) return;
    const link = event.target?.closest?.('a[href]');
    if (link) window.probegTrackContact(link);
  });
}());
