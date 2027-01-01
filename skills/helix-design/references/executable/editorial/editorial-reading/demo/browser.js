/* Original dependency-free focus continuity for local fragment links. */
(function () {
  "use strict";

  function focusFragment(link) {
    const href = link.getAttribute("href");
    if (!href || href.charAt(0) !== "#") return;
    const target = document.getElementById(href.slice(1));
    if (!target) return;
    window.location.hash = href;
    target.focus({ preventScroll: false });
    target.dispatchEvent(new CustomEvent("editorial:focus", { bubbles: true }));
  }

  document.addEventListener("click", function (event) {
    const link = event.target.closest("a[href^='#']");
    if (!link) return;
    const target = document.getElementById(link.getAttribute("href").slice(1));
    if (!target) return;
    event.preventDefault();
    focusFragment(link);
  });

  document.addEventListener("keydown", function (event) {
    if ((event.key !== "Enter" && event.key !== " ") || event.altKey || event.ctrlKey || event.metaKey) return;
    const summary = event.target.closest("summary");
    if (summary) {
      event.preventDefault();
      summary.parentElement.open = !summary.parentElement.open;
      return;
    }
    const link = event.target.closest("a[href^='#']");
    if (!link || event.key === " ") return;
    const target = document.getElementById(link.getAttribute("href").slice(1));
    if (!target) return;
    event.preventDefault();
    focusFragment(link);
  });

  document.addEventListener("DOMContentLoaded", function () {
    if (window.location.hash) {
      const target = document.getElementById(window.location.hash.slice(1));
      if (target) target.focus({ preventScroll: true });
    }
    document.documentElement.dataset.interactionReady = "true";
  });
}());
