(function () {
  "use strict";

  const params = new URLSearchParams(window.location.search);
  const token = params.get("file") || params.get("token");

  const fileNameEl = document.getElementById("file-name");
  const pageCountEl = document.getElementById("page-count");
  const loadingBox = document.getElementById("loading-box");
  const errorBox = document.getElementById("error-box");
  const errorMsgEl = document.getElementById("error-message");
  const stageEl = document.getElementById("stage");
  const containerEl = document.getElementById("doc-container");
  const viewportEl = document.querySelector(".viewport");

  const fitBtn = document.getElementById("btn-fit");
  const zoomOutBtn = document.getElementById("btn-zoom-out");
  const zoomResetBtn = document.getElementById("btn-zoom-reset");
  const zoomInBtn = document.getElementById("btn-zoom-in");
  const reloadBtn = document.getElementById("btn-reload");
  const retryBtn = document.getElementById("btn-retry");

  function updateDocumentName(rawHeader) {
    if (!rawHeader) return;
    let decoded = rawHeader;
    try {
      decoded = decodeURIComponent(rawHeader);
    } catch (_) {
      // Fallback to raw header value
    }
    if (decoded) {
      fileNameEl.textContent = decoded;
      fileNameEl.title = decoded;
      document.title = decoded + " - Docx Preview";
    }
  }

  let zoomLevel = 100;
  let autoFit = true;
  const MIN_ZOOM = 30;
  const MAX_ZOOM = 200;
  const ZOOM_STEP = 10;

  function updateFitButton() {
    fitBtn.classList.toggle("active", autoFit);
  }

  function applyZoom(nextZoom, isAuto) {
    autoFit = Boolean(isAuto);
    zoomLevel = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, Math.round(nextZoom)));
    stageEl.style.zoom = zoomLevel + "%";
    zoomResetBtn.textContent = zoomLevel + "%";
    updateFitButton();
  }

  function getPaperWidth() {
    const pages = containerEl.querySelectorAll(".docx-wrapper > section.docx");
    let maxW = 0;
    pages.forEach((p) => {
      if (p.offsetWidth > maxW) maxW = p.offsetWidth;
    });
    return maxW || containerEl.offsetWidth || 0;
  }

  function fitToWidth() {
    const paperWidth = getPaperWidth();
    const availableWidth = viewportEl.clientWidth - 32;
    if (paperWidth <= 0 || availableWidth <= 0) return;
    const ratio = Math.min(1.0, availableWidth / paperWidth);
    const pct = Math.max(MIN_ZOOM, Math.floor(ratio * 100));
    applyZoom(pct, true);
  }

  fitBtn.addEventListener("click", () => {
    autoFit = true;
    fitToWidth();
  });
  zoomOutBtn.addEventListener("click", () => applyZoom(zoomLevel - ZOOM_STEP, false));
  zoomInBtn.addEventListener("click", () => applyZoom(zoomLevel + ZOOM_STEP, false));
  zoomResetBtn.addEventListener("click", () => applyZoom(100, false));

  let resizeTimer = null;
  function scheduleAutoFit() {
    if (!autoFit) return;
    if (resizeTimer) clearTimeout(resizeTimer);
    resizeTimer = setTimeout(fitToWidth, 60);
  }
  window.addEventListener("resize", scheduleAutoFit);
  if (typeof ResizeObserver !== "undefined") {
    new ResizeObserver(scheduleAutoFit).observe(viewportEl);
  }

  window.addEventListener("keydown", (e) => {
    if (!(e.ctrlKey || e.metaKey)) return;
    if (e.key === "=" || e.key === "+") {
      e.preventDefault();
      applyZoom(zoomLevel + ZOOM_STEP, false);
    } else if (e.key === "-") {
      e.preventDefault();
      applyZoom(zoomLevel - ZOOM_STEP, false);
    } else if (e.key === "0") {
      e.preventDefault();
      applyZoom(100, false);
    }
  });

  function clearContainer() {
    containerEl.replaceChildren();
  }

  function showLoading() {
    loadingBox.classList.remove("hidden");
    errorBox.classList.add("hidden");
    clearContainer();
    pageCountEl.style.display = "none";
  }

  function showError(message) {
    loadingBox.classList.add("hidden");
    errorBox.classList.remove("hidden");
    errorMsgEl.textContent = message;
    pageCountEl.style.display = "none";
  }

  async function loadAndRender() {
    if (!token) {
      showError("Missing document token parameter (please generate a valid link via preview_docx).");
      return;
    }
    if (typeof window.docx === "undefined" || typeof window.JSZip === "undefined") {
      showError("Failed to load local rendering libraries (jszip.min.js or docx-preview.min.js).");
      return;
    }

    showLoading();
    try {
      const res = await fetch(
        "/api/docx/" + encodeURIComponent(token) + "?t=" + Date.now(),
        { cache: "no-store" }
      );
      if (!res.ok) {
        const detail = await res.text().catch(() => "");
        throw new Error("HTTP " + res.status + (detail ? ": " + detail : ""));
      }

      updateDocumentName(res.headers.get("X-Docx-Name"));

      const blob = await res.blob();
      clearContainer();
      await window.docx.renderAsync(blob, containerEl, null, {
        className: "docx",
        inWrapper: true,
        ignoreWidth: false,
        ignoreHeight: false,
        ignoreFonts: false,
        breakPages: true,
        renderHeaders: true,
        renderFooters: true,
        renderFootnotes: true,
        renderEndnotes: true,
        useBase64URL: true,
      });

      loadingBox.classList.add("hidden");
      const pages = containerEl.querySelectorAll(".docx-wrapper > section.docx").length;
      if (pages > 0) {
        pageCountEl.textContent = pages === 1 ? "1 page" : pages + " pages";
        pageCountEl.style.display = "inline-block";
      }
      requestAnimationFrame(() => {
        if (autoFit) {
          fitToWidth();
        } else {
          applyZoom(zoomLevel, false);
        }
      });
    } catch (err) {
      showError(err instanceof Error ? err.message : String(err));
    }
  }

  reloadBtn.addEventListener("click", loadAndRender);
  retryBtn.addEventListener("click", loadAndRender);

  loadAndRender();
})();
