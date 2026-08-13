(function () {
  "use strict";

  // Our 422 responses are deliberate HTML fragments (inline validation
  // errors), not protocol failures, but htmx's own error handling won't swap
  // them in even when responseHandling is configured to allow it. htmx has
  // already resolved the target (honouring any HX-Retarget header) by the
  // time this event fires, so finish the swap ourselves.
  document.body.addEventListener("htmx:responseError", function (event) {
    var xhr = event.detail && event.detail.xhr;
    if (!xhr || xhr.status !== 422 || !event.detail.target) {
      return;
    }
    var swapStyle = xhr.getResponseHeader("HX-Reswap") || "outerHTML";
    htmx.swap(event.detail.target, xhr.responseText, { swapStyle: swapStyle });
  });

  function formatTime(date) {
    return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }

  function tickClocks() {
    document.querySelectorAll("[data-journal-clock]").forEach(function (el) {
      el.textContent = formatTime(new Date());
    });
  }

  tickClocks();
  setInterval(tickClocks, 1000);

  // Note timestamps are stored and rendered server-side in UTC (see
  // ARCHITECTURE.md). Rewrite them to the browser's local time here, the same
  // clock the composer preview already uses, so the two never disagree.
  function localizeTimes(root) {
    (root || document).querySelectorAll("[data-local-time]").forEach(function (el) {
      var value = el.getAttribute("data-local-time");
      var date = new Date(value);
      if (!isNaN(date.getTime())) {
        el.textContent = formatTime(date);
      }
    });
  }

  localizeTimes();

  var scrollContainer = document.getElementById("notes-list");
  var previousScrollHeight = 0;

  function scrollToNewest() {
    if (scrollContainer) {
      scrollContainer.scrollTop = scrollContainer.scrollHeight;
    }
  }

  // Land on the newest notes, not the oldest. Also on window "load" (fonts
  // can still be swapping in when the deferred script runs, nudging heights)
  // so the sentinel isn't left in view triggering an unwanted pagination
  // fetch on page load.
  scrollToNewest();
  window.addEventListener("load", scrollToNewest);

  document.body.addEventListener("htmx:beforeRequest", function (event) {
    if (scrollContainer && event.target && event.target.id === "notes-sentinel") {
      previousScrollHeight = scrollContainer.scrollHeight;
    }
  });

  document.body.addEventListener("htmx:afterSwap", function (event) {
    var target = event.detail && event.detail.target;
    if (!target) {
      return;
    }
    localizeTimes(target);
    if (scrollContainer && target.id === "notes-sentinel") {
      var delta = scrollContainer.scrollHeight - previousScrollHeight;
      scrollContainer.scrollTop += delta;
    }
    if (scrollContainer && target.id === "notes-list") {
      scrollToNewest();
    }
    if (target.id === "composer") {
      var textarea = target.querySelector("textarea");
      if (textarea) {
        textarea.focus();
      }
    }
  });

  document.body.addEventListener("keydown", function (event) {
    if (event.key !== "Enter" || event.shiftKey) {
      return;
    }
    var el = event.target;
    if (el && el.matches && el.matches("#composer textarea")) {
      event.preventDefault();
      el.closest("form").requestSubmit();
    }
  });
})();
