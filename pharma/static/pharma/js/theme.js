(function () {
  "use strict";

  // ---- Dark mode -------------------------------------------------------
  var root = document.documentElement;
  var THEME_KEY = "mms-theme";

  function applyTheme(theme) {
    if (theme === "dark") {
      root.setAttribute("data-theme", "dark");
    } else {
      root.setAttribute("data-theme", "light");
    }
    var btn = document.querySelector("[data-theme-toggle] i");
    if (btn) {
      btn.className = theme === "dark" ? "fas fa-sun" : "fas fa-moon";
    }
  }

  var savedTheme = localStorage.getItem(THEME_KEY) ||
    (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  applyTheme(savedTheme);

  document.addEventListener("click", function (e) {
    var toggle = e.target.closest("[data-theme-toggle]");
    if (!toggle) return;
    var current = root.getAttribute("data-theme") === "dark" ? "dark" : "light";
    var next = current === "dark" ? "light" : "dark";
    localStorage.setItem(THEME_KEY, next);
    applyTheme(next);
  });

  // ---- Sidebar submenu toggle -------------------------------------------
  document.querySelectorAll(".nav-group > .nav-link").forEach(function (link) {
    link.addEventListener("click", function (e) {
      if (!link.nextElementSibling || !link.nextElementSibling.classList.contains("submenu")) return;
      e.preventDefault();
      var group = link.parentElement;
      var wasActive = group.classList.contains("active");
      document.querySelectorAll(".nav-group.active").forEach(function (g) {
        if (g !== group) g.classList.remove("active");
      });
      group.classList.toggle("active", !wasActive);
    });
  });

  // auto-open the submenu containing the current page
  document.querySelectorAll(".nav-link.current").forEach(function (link) {
    var group = link.closest(".nav-group");
    if (group) group.classList.add("active");
  });

  // ---- Mobile sidebar toggle --------------------------------------------
  document.addEventListener("click", function (e) {
    if (e.target.closest("[data-sidebar-toggle]")) {
      document.body.classList.toggle("sidebar-open");
    } else if (e.target.closest(".sidebar-backdrop")) {
      document.body.classList.remove("sidebar-open");
    }
  });

  // ---- Animated KPI counters --------------------------------------------
  function animateCounter(el) {
    var target = parseFloat(el.getAttribute("data-counter"));
    if (isNaN(target)) return;

    // A hidden/backgrounded tab never gets rAF callbacks — show the final value immediately.
    if (document.hidden) {
      el.textContent = target.toLocaleString();
      return;
    }

    var duration = 900;
    var start = null;
    function step(ts) {
      if (document.hidden) { el.textContent = target.toLocaleString(); return; }
      if (start === null) start = ts;
      var progress = Math.min((ts - start) / duration, 1);
      var eased = 1 - Math.pow(1 - progress, 3);
      var value = Math.round(eased * target);
      el.textContent = value.toLocaleString();
      if (progress < 1) requestAnimationFrame(step);
      else el.textContent = target.toLocaleString();
    }
    requestAnimationFrame(step);
  }
  document.querySelectorAll("[data-counter]").forEach(animateCounter);

  // ---- Reveal stagger index ----------------------------------------------
  document.querySelectorAll(".reveal").forEach(function (el, i) {
    el.style.setProperty("--i", i);
  });

  // ---- Auto-dismiss toasts ------------------------------------------------
  document.querySelectorAll(".toast").forEach(function (toast, i) {
    var closeBtn = toast.querySelector(".close");
    var timer = setTimeout(function () { dismissToast(toast); }, 5000 + i * 200);
    if (closeBtn) {
      closeBtn.addEventListener("click", function () {
        clearTimeout(timer);
        dismissToast(toast);
      });
    }
  });
  function dismissToast(toast) {
    toast.classList.add("leaving");
    setTimeout(function () { toast.remove(); }, 250);
  }
})();
