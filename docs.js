/*
 * Behaviour for docs.html: EN/VI toggle (remembered), sidebar search filter,
 * copy buttons on code blocks and active-section highlighting.
 * All content is static HTML; this script only shows/hides it, so the page
 * stays fully readable without JavaScript. No HTML string sinks are used.
 */
(function () {
  "use strict";

  var STORAGE_KEY = "minecraftkit-docs-lang";
  var root = document.documentElement;
  var LABELS = {
    en: { copy: "Copy", copied: "Copied", failed: "Copy failed", results: " sections match", one: "1 section matches", none: "No section matches. Try another word." },
    vi: { copy: "Sao chép", copied: "Đã chép", failed: "Không chép được", results: " mục khớp", one: "1 mục khớp", none: "Không có mục nào khớp. Thử từ khác nhé." }
  };

  function currentLanguage() {
    return root.getAttribute("data-ui-lang") === "vi" ? "vi" : "en";
  }

  function text(key) {
    return LABELS[currentLanguage()][key];
  }

  function setLanguage(language, remember) {
    var next = language === "vi" ? "vi" : "en";
    root.setAttribute("data-ui-lang", next);
    root.lang = next;
    document.querySelectorAll("[data-set-lang]").forEach(function (button) {
      button.setAttribute("aria-pressed", String(button.getAttribute("data-set-lang") === next));
    });
    document.querySelectorAll(".docs-copy").forEach(function (button) {
      button.textContent = text("copy");
    });
    var search = document.getElementById("docs-search-input");
    if (search) {
      search.placeholder = search.getAttribute("data-placeholder-" + next) || "";
      applySearch(search.value);
    }
    if (remember) {
      try { window.localStorage.setItem(STORAGE_KEY, next); } catch (error) { /* storage may be blocked; toggle still works for this visit */ }
    }
  }

  function setupLanguage() {
    document.querySelectorAll("[data-set-lang]").forEach(function (button) {
      button.addEventListener("click", function () {
        setLanguage(button.getAttribute("data-set-lang"), true);
      });
    });
    setLanguage(currentLanguage(), false);
  }

  function normalise(value) {
    return String(value || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/\u0111/g, "d");
  }

  var sections = [];

  function indexSections() {
    sections = Array.prototype.map.call(document.querySelectorAll(".docs-section"), function (section) {
      var link = document.querySelector('.docs-toc a[href="#' + section.id + '"]');
      return { node: section, link: link, haystack: normalise(section.textContent) };
    });
  }

  function applySearch(rawQuery) {
    var words = normalise(rawQuery).split(/\s+/).filter(Boolean);
    var shown = 0;
    sections.forEach(function (entry) {
      var match = words.every(function (word) { return entry.haystack.indexOf(word) !== -1; });
      entry.node.hidden = !match;
      if (entry.link) { entry.link.parentElement.hidden = !match; }
      if (match) { shown += 1; }
    });
    var status = document.getElementById("docs-search-status");
    var empty = document.getElementById("docs-empty");
    if (empty) { empty.hidden = shown !== 0; }
    if (!status) { return; }
    if (!words.length) { status.textContent = ""; }
    else if (shown === 0) { status.textContent = text("none"); }
    else if (shown === 1) { status.textContent = text("one"); }
    else { status.textContent = shown + text("results"); }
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

  function fallbackCopy(value) {
    var area = document.createElement("textarea");
    area.value = value;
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
    button.textContent = text(key);
    window.setTimeout(function () { button.textContent = text("copy"); }, 1500);
  }

  function setupCopyButtons() {
    document.querySelectorAll(".docs-code").forEach(function (block) {
      var code = block.querySelector("pre code");
      if (!code) { return; }
      var button = document.createElement("button");
      button.type = "button";
      button.className = "docs-copy";
      button.textContent = text("copy");
      button.addEventListener("click", function () {
        var value = code.textContent;
        if (navigator.clipboard && window.isSecureContext) {
          navigator.clipboard.writeText(value).then(
            function () { flash(button, "copied"); },
            function () { flash(button, fallbackCopy(value) ? "copied" : "failed"); }
          );
        } else {
          flash(button, fallbackCopy(value) ? "copied" : "failed");
        }
      });
      block.append(button);
    });
  }

  function setupActiveLink() {
    if (!("IntersectionObserver" in window)) { return; }
    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) { return; }
        sections.forEach(function (item) {
          if (item.link) { item.link.classList.toggle("is-active", item.node === entry.target); }
        });
      });
    }, { rootMargin: "-20% 0px -70% 0px" });
    sections.forEach(function (item) { observer.observe(item.node); });
  }

  indexSections();
  setupLanguage();
  setupSearch();
  setupCopyButtons();
  setupActiveLink();
}());
