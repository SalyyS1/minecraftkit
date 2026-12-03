/*
 * Behaviour for docs.html: EN/VI toggle (remembered), search filter, copy buttons,
 * and highlighting of the current section in both navigation columns.
 * All content is static HTML; this script only shows or hides it, so the page is fully
 * readable without JavaScript. No HTML string sinks are used.
 */
(function () {
  "use strict";

  var STORAGE_KEY = "minecraftkit-docs-lang";
  var root = document.documentElement;
  var LABELS = {
    en: { copy: "Copy", copied: "Copied", failed: "Copy failed", many: " sections match", one: "1 section matches", none: "No section matches." },
    vi: { copy: "Sao chép", copied: "Đã chép", failed: "Không chép được", many: " mục khớp", one: "1 mục khớp", none: "Không có mục nào khớp." }
  };
  var sections = [];

  function language() {
    return root.getAttribute("data-ui-lang") === "vi" ? "vi" : "en";
  }

  function label(key) {
    return LABELS[language()][key];
  }

  function setLanguage(next, remember) {
    var value = next === "vi" ? "vi" : "en";
    root.setAttribute("data-ui-lang", value);
    root.lang = value;
    document.querySelectorAll("[data-set-lang]").forEach(function (button) {
      button.setAttribute("aria-pressed", String(button.getAttribute("data-set-lang") === value));
    });
    document.querySelectorAll(".copy-button").forEach(function (button) { button.textContent = label("copy"); });
    var input = document.getElementById("docs-search-input");
    if (input) {
      input.placeholder = input.getAttribute("data-placeholder-" + value) || "";
      applySearch(input.value);
    }
    if (remember) {
      try { window.localStorage.setItem(STORAGE_KEY, value); } catch (error) { /* storage blocked: the toggle still works for this visit */ }
    }
  }

  function normalise(value) {
    return String(value || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/\u0111/g, "d");
  }

  function indexSections() {
    sections = Array.prototype.map.call(document.querySelectorAll(".doc-section"), function (node) {
      return {
        node: node,
        navLink: document.querySelector('.sidebar a[href="#' + node.id + '"]'),
        tocItem: document.querySelector('.toc-list > li[data-section="' + node.id + '"]'),
        text: normalise(node.textContent)
      };
    });
  }

  function applySearch(query) {
    var words = normalise(query).split(/\s+/).filter(Boolean);
    var shown = 0;
    sections.forEach(function (entry) {
      var match = words.every(function (word) { return entry.text.indexOf(word) !== -1; });
      entry.node.hidden = !match;
      if (entry.navLink) { entry.navLink.parentElement.hidden = !match; }
      if (entry.tocItem) { entry.tocItem.hidden = !match; }
      if (match) { shown += 1; }
    });
    var empty = document.getElementById("docs-empty");
    if (empty) { empty.hidden = shown !== 0; }
    var status = document.getElementById("docs-search-status");
    if (!status) { return; }
    if (!words.length) { status.textContent = ""; }
    else if (shown === 0) { status.textContent = label("none"); }
    else if (shown === 1) { status.textContent = label("one"); }
    else { status.textContent = shown + label("many"); }
  }

  function setupSearch() {
    var input = document.getElementById("docs-search-input");
    if (!input) { return; }
    input.addEventListener("input", function () { applySearch(input.value); });
    input.addEventListener("keydown", function (event) {
      if (event.key === "Escape") { input.value = ""; applySearch(""); }
    });
    document.addEventListener("keydown", function (event) {
      var typing = event.target && /^(INPUT|TEXTAREA|SELECT)$/.test(event.target.tagName);
      if (event.key === "/" && !typing && !event.ctrlKey && !event.metaKey && !event.altKey) {
        event.preventDefault();
        input.focus();
      }
    });
  }

  function fallbackCopy(text) {
    var area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.append(area);
    area.select();
    var ok = false;
    try { ok = document.execCommand("copy"); } catch (error) { ok = false; }
    area.remove();
    return ok;
  }

  function flash(button, key) {
    button.textContent = label(key);
    window.setTimeout(function () { button.textContent = label("copy"); }, 1500);
  }

  function setupCopyButtons() {
    document.querySelectorAll(".code-block, .docs-code").forEach(function (block) {
      var code = block.querySelector("pre code");
      if (!code) { return; }
      var button = document.createElement("button");
      button.type = "button";
      button.className = "copy-button";
      button.textContent = label("copy");
      button.addEventListener("click", function () {
        var text = code.textContent;
        if (navigator.clipboard && window.isSecureContext) {
          navigator.clipboard.writeText(text).then(
            function () { flash(button, "copied"); },
            function () { flash(button, fallbackCopy(text) ? "copied" : "failed"); }
          );
        } else {
          flash(button, fallbackCopy(text) ? "copied" : "failed");
        }
      });
      block.append(button);
    });
  }

  function markCurrent(current) {
    sections.forEach(function (entry) {
      var active = entry.node === current;
      if (entry.navLink) { entry.navLink.classList.toggle("is-active", active); }
      if (entry.tocItem) { entry.tocItem.classList.toggle("is-current", active); }
    });
  }

  function setupScrollSpy() {
    if (!sections.length) { return; }
    markCurrent(sections[0].node);
    if (!("IntersectionObserver" in window)) { return; }
    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) { markCurrent(entry.target); }
      });
    }, { rootMargin: "-15% 0px -75% 0px" });
    sections.forEach(function (entry) { observer.observe(entry.node); });
  }

  function collapseNavOnSmallScreens() {
    var nav = document.querySelector(".sidebar-nav");
    if (nav && window.matchMedia("(max-width: 900px)").matches) { nav.open = false; }
  }

  indexSections();
  document.querySelectorAll("[data-set-lang]").forEach(function (button) {
    button.addEventListener("click", function () { setLanguage(button.getAttribute("data-set-lang"), true); });
  });
  setupSearch();
  setupCopyButtons();
  setLanguage(language(), false);
  setupScrollSpy();
  collapseNavOnSmallScreens();
}());
