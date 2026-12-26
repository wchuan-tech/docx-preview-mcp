import {
  App,
  applyDocumentTheme,
  applyHostStyleVariables,
} from "@modelcontextprotocol/ext-apps";

const DOCX_MIME =
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document";

const fileNameEl = document.getElementById("file-name");
const pageCountEl = document.getElementById("page-count");
const toolbarToastEl = document.getElementById("toolbar-toast");
const subbarEl = document.getElementById("subbar");
const filePathEl = document.getElementById("file-path");
const fileSizeEl = document.getElementById("file-size");
const toastEl = document.getElementById("toast");

const emptyBox = document.getElementById("empty-box");
const emptyDescEl = document.getElementById("empty-desc");
const recentListEl = document.getElementById("recent-list");
const loadingBox = document.getElementById("loading-box");
const loadingTitleEl = document.getElementById("loading-title");
const loadingDescEl = document.getElementById("loading-desc");
const errorBox = document.getElementById("error-box");
const errorMsgEl = document.getElementById("error-message");
const scaleBoxEl = document.getElementById("scale-box");
const containerEl = document.getElementById("doc-container");
const viewportEl = document.querySelector(".viewport");

const fitBtn = document.getElementById("btn-fit");
const zoomOutBtn = document.getElementById("btn-zoom-out");
const zoomResetBtn = document.getElementById("btn-zoom-reset");
const zoomInBtn = document.getElementById("btn-zoom-in");
const reloadBtn = document.getElementById("btn-reload");
const openWordBtn = document.getElementById("btn-open-word");
const revealBtn = document.getElementById("btn-reveal");
const retryBtn = document.getElementById("btn-retry");

const app = new App({ name: "Docx Preview", version: "0.3.0" }, {});

// Active document state supports both:
// 1) aux_pane mode: { source: "token", token, filename, path, size_bytes }
// 2) file viewer mode: { source: "file", resourceUri, filename, size_bytes }
let currentDoc = null;
let fullAbsolutePath = "";
let lastLoadedKey = "";
let renderSeq = 0;
let zoomLevel = 100;
let autoFit = true;
let toastTimer = null;

const MIN_ZOOM = 30;
const MAX_ZOOM = 200;
const ZOOM_STEP = 10;

function formatBytes(bytes) {
  if (typeof bytes !== "number" || !Number.isFinite(bytes) || bytes < 0) {
    return "";
  }
  if (bytes < 1024) return bytes + " B";
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
  return (bytes / (1024 * 1024)).toFixed(2) + " MB";
}

function formatDisplayPath(rawPath) {
  if (!rawPath || typeof rawPath !== "string") return "";
  const isWindows = rawPath.includes("\\") || /^[A-Za-z]:/.test(rawPath);
  const sep = isWindows ? "\\" : "/";

  // Abbreviate home directory prefix: C:\Users\<user>\ -> ~\ or /Users/<user>/ -> ~/
  let display = rawPath
    .replace(/^[A-Za-z]:\\Users\\[^\\]+\\/i, "~\\")
    .replace(/^[A-Za-z]:\/Users\/[^/]+\//i, "~/")
    .replace(/^\/Users\/[^/]+\//, "~/")
    .replace(/^\/home\/[^/]+\//, "~/");

  if (display.length <= 52) {
    return display;
  }

  const parts = display.split(/[\\/]+/).filter(Boolean);
  if (parts.length <= 2) {
    return display;
  }

  const prefix = display.startsWith("~")
    ? "~" + sep
    : isWindows && /^[A-Za-z]:/.test(parts[0])
      ? parts[0] + sep
      : "/";
  const tail = parts.slice(-2).join(sep);
  return prefix + "..." + sep + tail;
}

function showToast(text) {
  if (toastTimer) clearTimeout(toastTimer);
  const useSubbar = !subbarEl.classList.contains("hidden");
  const target = useSubbar ? toastEl : toolbarToastEl;
  const other = useSubbar ? toolbarToastEl : toastEl;

  other.classList.add("hidden");
  other.textContent = "";

  target.textContent = text;
  target.classList.remove("hidden");
  toastTimer = setTimeout(() => {
    target.classList.add("hidden");
    target.textContent = "";
  }, 2200);
}

async function copyText(text) {
  if (!text) return false;
  if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch (_) {
      // Fall through to execCommand fallback in restricted iframes
    }
  }
  try {
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    const ok = document.execCommand("copy");
    document.body.removeChild(ta);
    return ok;
  } catch (_) {
    return false;
  }
}

function setModeControls(doc) {
  if (!doc) {
    reloadBtn.disabled = true;
    openWordBtn.disabled = true;
    revealBtn.disabled = true;
    openWordBtn.classList.remove("hidden");
    revealBtn.classList.remove("hidden");
    return;
  }
  const isFileMode = doc.source === "file";
  reloadBtn.disabled = false;
  if (isFileMode) {
    // Custom file viewer has opaque antigravity-file:// URI with no local filesystem path
    openWordBtn.classList.add("hidden");
    revealBtn.classList.add("hidden");
    openWordBtn.disabled = true;
    revealBtn.disabled = true;
  } else {
    openWordBtn.classList.remove("hidden");
    revealBtn.classList.remove("hidden");
    openWordBtn.disabled = !doc.token;
    revealBtn.disabled = !doc.token;
  }
}

function applyHostContext(ctx) {
  if (!ctx) return;
  if (ctx.theme) {
    applyDocumentTheme(ctx.theme);
  }
  if (ctx.styles && ctx.styles.variables) {
    applyHostStyleVariables(ctx.styles.variables);
  }
}

function updateFitButton() {
  fitBtn.classList.toggle("active", autoFit);
}

function getUnscaledSize() {
  const pages = containerEl.querySelectorAll(".docx-wrapper > section.docx");
  let maxW = 0;
  pages.forEach((p) => {
    if (p.offsetWidth > maxW) maxW = p.offsetWidth;
  });
  const width = maxW || containerEl.offsetWidth || 0;
  const height = containerEl.offsetHeight || 0;
  return { width, height };
}

function applyZoom(nextZoom, isAuto) {
  autoFit = Boolean(isAuto);
  zoomLevel = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, Math.round(nextZoom)));
  const scale = zoomLevel / 100;

  containerEl.style.transformOrigin = "top center";
  containerEl.style.transform = "translateX(-50%) scale(" + scale + ")";

  const { width, height } = getUnscaledSize();
  if (width > 0 && height > 0) {
    scaleBoxEl.style.width = Math.ceil(width * scale) + "px";
    scaleBoxEl.style.height = Math.ceil(height * scale) + "px";
  }

  zoomResetBtn.textContent = zoomLevel + "%";
  updateFitButton();
}

function fitToWidth() {
  const { width: paperWidth } = getUnscaledSize();
  const availableWidth = viewportEl.clientWidth - 32;
  if (paperWidth <= 0 || availableWidth <= 0) return;
  const ratio = Math.min(1.0, availableWidth / paperWidth);
  const pct = Math.max(MIN_ZOOM, Math.floor(ratio * 100));
  applyZoom(pct, true);
}

function clearDocumentView() {
  containerEl.replaceChildren();
  scaleBoxEl.style.width = "0px";
  scaleBoxEl.style.height = "0px";
  pageCountEl.style.display = "none";
  pageCountEl.textContent = "";
}

function updateHeaderMetadata(doc) {
  if (!doc) {
    fullAbsolutePath = "";
    fileNameEl.textContent = "Docx Preview";
    fileNameEl.title = "Docx Preview";
    document.title = "Docx Preview";
    subbarEl.classList.add("hidden");
    filePathEl.textContent = "";
    filePathEl.title = "";
    fileSizeEl.textContent = "";
    setModeControls(null);
    return;
  }

  const name = doc.filename || "document.docx";
  fileNameEl.textContent = name;
  fileNameEl.title = name;
  document.title = name + " - Docx Preview";

  if (doc.source === "token" && doc.path) {
    fullAbsolutePath = doc.path;
    filePathEl.textContent = formatDisplayPath(doc.path);
    filePathEl.title = doc.path + " (Click to copy)";
    fileSizeEl.textContent = formatBytes(doc.size_bytes);
    subbarEl.classList.remove("hidden");
  } else {
    fullAbsolutePath = "";
    subbarEl.classList.add("hidden");
    filePathEl.textContent = "";
    filePathEl.title = "";
    fileSizeEl.textContent = "";
  }
  setModeControls(doc);
}

function showLoading(title, desc) {
  emptyBox.classList.add("hidden");
  errorBox.classList.add("hidden");
  loadingBox.classList.remove("hidden");
  loadingTitleEl.textContent = title || "Loading...";
  loadingDescEl.textContent = desc || "Fetching and rendering .docx offline";
  clearDocumentView();
}

function showError(message) {
  emptyBox.classList.add("hidden");
  loadingBox.classList.add("hidden");
  errorBox.classList.remove("hidden");
  errorMsgEl.textContent = message;
  clearDocumentView();
}

function showEmpty(recentItems) {
  loadingBox.classList.add("hidden");
  errorBox.classList.add("hidden");
  emptyBox.classList.remove("hidden");
  clearDocumentView();
  updateHeaderMetadata(null);
  currentDoc = null;
  lastLoadedKey = "";

  recentListEl.replaceChildren();
  if (Array.isArray(recentItems) && recentItems.length > 0) {
    emptyDescEl.textContent = "Select a recently previewed document below, or ask the agent to preview a new .docx file.";
    recentItems.forEach((item) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "recent-item";

      const nameSpan = document.createElement("span");
      nameSpan.className = "recent-item-name";
      nameSpan.textContent = item.filename || "document.docx";

      const pathSpan = document.createElement("span");
      pathSpan.className = "recent-item-path";
      pathSpan.textContent = formatDisplayPath(item.path || "");
      pathSpan.title = item.path || "";

      btn.appendChild(nameSpan);
      btn.appendChild(pathSpan);
      btn.addEventListener("click", () => {
        openTokenDoc(item);
      });
      recentListEl.appendChild(btn);
    });
    recentListEl.classList.remove("hidden");
  } else {
    emptyDescEl.textContent = "Ask the agent to generate, edit, or preview any .docx file to view it directly here.";
    recentListEl.classList.add("hidden");
  }
}

function extractPayload(result) {
  if (!result) return null;
  if (result.structuredContent && typeof result.structuredContent === "object") {
    return result.structuredContent;
  }
  if (Array.isArray(result.content)) {
    for (const part of result.content) {
      if (part && part.type === "text" && typeof part.text === "string") {
        try {
          const parsed = JSON.parse(part.text);
          if (parsed && typeof parsed === "object") return parsed;
        } catch (_) {
          // Ignore non-JSON text
        }
      }
    }
  }
  return null;
}

function base64ToUint8Array(b64) {
  const binary = atob(b64);
  const len = binary.length;
  const bytes = new Uint8Array(len);
  for (let i = 0; i < len; i++) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes;
}

function isZipMagic(bytes) {
  return (
    bytes &&
    bytes.length >= 4 &&
    bytes[0] === 0x50 &&
    bytes[1] === 0x4b &&
    bytes[2] === 0x03 &&
    bytes[3] === 0x04
  );
}

async function renderBlob(blob, seq, isManualRefresh) {
  containerEl.replaceChildren();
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

  if (seq !== renderSeq) return;

  loadingBox.classList.add("hidden");
  const pages = containerEl.querySelectorAll(".docx-wrapper > section.docx").length;
  if (pages > 0) {
    pageCountEl.textContent = pages === 1 ? "1 page" : pages + " pages";
    pageCountEl.style.display = "inline-block";
  }

  requestAnimationFrame(() => {
    if (seq !== renderSeq) return;
    if (autoFit) {
      fitToWidth();
    } else {
      applyZoom(zoomLevel, false);
    }
    viewportEl.scrollTop = 0;
  });

  if (isManualRefresh) {
    showToast("Refreshed");
  }
}

async function fetchViaToken(seq, isManualRefresh) {
  const chunks = [];
  let offset = 0;
  let hasMore = true;
  let latestMeta = null;

  while (hasMore) {
    const res = await app.callServerTool({
      name: "app_fetch_docx",
      arguments: { token: currentDoc.token, offset },
    });
    if (seq !== renderSeq) return;

    const payload = extractPayload(res);
    if (!payload || !payload.ok) {
      const errText = (payload && payload.error) || "Failed to fetch .docx content from server.";
      throw new Error(errText);
    }

    latestMeta = payload;
    if (typeof payload.data_base64 === "string" && payload.data_base64.length > 0) {
      chunks.push(base64ToUint8Array(payload.data_base64));
    }
    hasMore = Boolean(payload.has_more);
    offset = typeof payload.next_offset === "number" ? payload.next_offset : offset;
    if (hasMore && offset <= 0) {
      throw new Error("Invalid chunk offset received from server.");
    }
  }

  if (seq !== renderSeq) return;

  if (latestMeta) {
    currentDoc = {
      ...currentDoc,
      filename: latestMeta.filename || currentDoc.filename,
      path: latestMeta.path || currentDoc.path,
      size_bytes: typeof latestMeta.size_bytes === "number" ? latestMeta.size_bytes : currentDoc.size_bytes,
    };
    updateHeaderMetadata(currentDoc);
  }

  const blob = new Blob(chunks, { type: DOCX_MIME });
  await renderBlob(blob, seq, isManualRefresh);
}

async function fetchViaFileResource(seq, isManualRefresh) {
  let res;
  try {
    res = await app.readServerResource({ uri: currentDoc.resourceUri });
  } catch (err) {
    const msg = err instanceof Error ? err.message : String(err);
    if (/10\s*m|size|limit|too\s*large|exceed/i.test(msg)) {
      throw new Error(
        "This .docx exceeds Antigravity's 10 MiB direct file-viewer limit. Ask the agent in chat to preview it via preview_docx(mode=\"app\"), which supports files up to 50 MB."
      );
    }
    throw new Error(
      "Failed to read file via host resource (" +
        msg +
        "). If this file is larger than 10 MiB, ask the agent to open it with preview_docx(mode=\"app\")."
    );
  }

  if (seq !== renderSeq) return;

  const contents = res && Array.isArray(res.contents) ? res.contents : [];
  const item = contents[0];
  if (!item) {
    throw new Error("Host returned empty resource content for this .docx file.");
  }

  let bytes;
  if (typeof item.blob === "string" && item.blob.length > 0) {
    bytes = base64ToUint8Array(item.blob);
  } else {
    throw new Error("Host did not return binary blob data for this .docx file.");
  }

  if (!isZipMagic(bytes)) {
    throw new Error("Invalid .docx archive header (expected ZIP magic bytes).");
  }

  const blob = new Blob([bytes], { type: DOCX_MIME });
  await renderBlob(blob, seq, isManualRefresh);
}

async function fetchAndRenderCurrent(isManualRefresh = false) {
  if (!currentDoc) {
    showEmpty([]);
    return;
  }
  if (typeof window.docx === "undefined" || typeof window.JSZip === "undefined") {
    showError("Bundled rendering libraries (JSZip / docx-preview) are unavailable.");
    return;
  }

  const seq = ++renderSeq;
  showLoading(
    isManualRefresh ? "Refreshing..." : "Loading...",
    currentDoc.filename || "Rendering document offline"
  );

  try {
    if (currentDoc.source === "file") {
      await fetchViaFileResource(seq, isManualRefresh);
    } else {
      await fetchViaToken(seq, isManualRefresh);
    }
  } catch (err) {
    if (seq !== renderSeq) return;
    showError(err instanceof Error ? err.message : String(err));
  }
}

function openTokenDoc(meta) {
  currentDoc = {
    source: "token",
    token: meta.token,
    filename: meta.filename || "document.docx",
    path: meta.path || "",
    size_bytes: meta.size_bytes,
  };
  lastLoadedKey = "token:" + meta.token;
  updateHeaderMetadata(currentDoc);
  fetchAndRenderCurrent(false);
}

function openFileResourceDoc(fileObj, forceReload = false) {
  if (!fileObj || typeof fileObj.resourceUri !== "string" || !fileObj.resourceUri) {
    showEmpty([]);
    return;
  }
  const key = "file:" + fileObj.resourceUri;
  if (!forceReload && lastLoadedKey === key && currentDoc && currentDoc.source === "file") {
    return;
  }
  currentDoc = {
    source: "file",
    resourceUri: fileObj.resourceUri,
    filename: fileObj.name || "document.docx",
    path: "",
    size_bytes: null,
  };
  lastLoadedKey = key;
  updateHeaderMetadata(currentDoc);
  fetchAndRenderCurrent(false);
}

async function runHostFileAction(toolName, successLabel) {
  if (!currentDoc || currentDoc.source !== "token" || !currentDoc.token) return;
  try {
    const res = await app.callServerTool({
      name: toolName,
      arguments: { token: currentDoc.token },
    });
    const payload = extractPayload(res);
    if (!payload || !payload.ok) {
      showToast((payload && payload.error) || "Action failed");
      return;
    }
    showToast(successLabel);
  } catch (err) {
    showToast(err instanceof Error ? err.message : "Action failed");
  }
}

filePathEl.addEventListener("click", async () => {
  if (!fullAbsolutePath) return;
  const ok = await copyText(fullAbsolutePath);
  showToast(ok ? "Copied" : "Copy failed");
});

fitBtn.addEventListener("click", () => {
  autoFit = true;
  fitToWidth();
});
zoomOutBtn.addEventListener("click", () => applyZoom(zoomLevel - ZOOM_STEP, false));
zoomInBtn.addEventListener("click", () => applyZoom(zoomLevel + ZOOM_STEP, false));
zoomResetBtn.addEventListener("click", () => applyZoom(100, false));
reloadBtn.addEventListener("click", () => fetchAndRenderCurrent(true));
retryBtn.addEventListener("click", () => fetchAndRenderCurrent(false));
openWordBtn.addEventListener("click", () => runHostFileAction("app_open_external", "Opened in default app"));
revealBtn.addEventListener("click", () => runHostFileAction("app_reveal_in_folder", "Revealed in folder"));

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

// Register MCP App handlers BEFORE connect() so no notification is missed.
app.ontoolinput = ({ arguments: args }) => {
  if (!args || typeof args !== "object") return;
  // Custom file viewer entrypoint delivers { file: { name, resourceUri } }
  if (args.file && typeof args.file === "object" && typeof args.file.resourceUri === "string") {
    openFileResourceDoc(args.file, false);
    return;
  }
  if (typeof args.file_path === "string" && args.file_path.trim()) {
    const parts = args.file_path.replace(/\\/g, "/").split("/");
    const name = parts[parts.length - 1] || args.file_path;
    showLoading("Loading...", name);
  }
};

app.ontoolresult = (result) => {
  const payload = extractPayload(result);
  if (!payload) {
    showError("Received an unrecognized response from server.");
    return;
  }
  if (!payload.ok) {
    showError(payload.error || "Preview tool returned an error.");
    return;
  }
  if (payload.mode === "file" && payload.file && payload.file.resourceUri) {
    openFileResourceDoc(payload.file, false);
    return;
  }
  if (payload.empty) {
    showEmpty(payload.recent || []);
    return;
  }
  if (payload.token) {
    openTokenDoc(payload);
    return;
  }
  showEmpty(payload.recent || []);
};

app.ontoolcancelled = () => {
  showError("Preview request was cancelled.");
};

app.onhostcontextchanged = (ctx) => {
  applyHostContext(ctx);
};

async function init() {
  try {
    await app.connect();
    applyHostContext(app.getHostContext());
  } catch (err) {
    showError("Failed to connect to MCP App host: " + (err instanceof Error ? err.message : String(err)));
  }
}

init();
