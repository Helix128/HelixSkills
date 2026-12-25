/* Marea Studio — Standalone interactive script (zero external deps, zero audio). */
(() => {
  "use strict";

  const MODES = {
    grade: {
      src: "../assets/marea-edited.webp",
      tag: "SELECTIVE GRADE",
      alt: "Selective grade Marea comparison output",
      recipe: "marea-edit.json",
      tabId: "tab-grade",
      caption:
        "Sky and water receive independent 6-stop gradient maps while the moon and sail stay untouched.",
    },
    masks: {
      src: "../assets/marea-masks.webp",
      tag: "PROTECTED MASKS",
      alt: "Marea protected masks overlay showing sky in coral and water in teal",
      recipe: "marea-masks-viz.json",
      tabId: "tab-masks",
      caption:
        "Coral marks the sky mask (opacity 0.52) and teal marks the water mask (opacity 0.48). Unmasked pixels remain bit-exact.",
    },
    gain: {
      src: "../assets/marea-gain.webp",
      tag: "+0.6 EV EXPOSURE",
      alt: "Marea linear float32 +0.6 EV water-masked exposure output",
      recipe: "marea-gain.json",
      tabId: "tab-gain",
      caption:
        "Water receives a linear float32 +0.6 EV exposure boost through marea-water-mask.png with zero bleed into sky or stone.",
    },
  };

  // Inline fallbacks mirroring repo recipes (used only if fetch fails, e.g., file:// viewing).
  const FALLBACK_RECIPES = {
    "marea-edit.json": JSON.stringify(
      {
        version: 1,
        size: [1200, 800],
        layers: [
          {
            type: "image",
            path: "marea-source.png",
            operations: [
              {
                op: "gradient_map",
                stops: [
                  [0, "#12182a"],
                  [0.18, "#5d2948"],
                  [0.26, "#b94a45"],
                  [0.38, "#ff7551"],
                  [0.53, "#fecf82"],
                  [1, "#fff2cd"],
                ],
                mask: "marea-sky-mask.png",
              },
              {
                op: "gradient_map",
                stops: [
                  [0, "#10203d"],
                  [0.09, "#172b47"],
                  [0.19, "#28596a"],
                  [0.34, "#66c9c2"],
                  [0.5, "#b4f5db"],
                  [1, "#fff4d1"],
                ],
                mask: "marea-water-mask.png",
              },
            ],
          },
        ],
      },
      null,
      2
    ),
    "marea-masks-viz.json": JSON.stringify(
      {
        version: 1,
        size: [1200, 800],
        layers: [
          { type: "image", path: "marea-source.png" },
          {
            type: "shape",
            size: [1200, 800],
            color: "#ff5c39",
            opacity: 0.52,
            mask: "marea-sky-mask.png",
          },
          {
            type: "shape",
            size: [1200, 800],
            color: "#44c2b8",
            opacity: 0.48,
            mask: "marea-water-mask.png",
          },
        ],
      },
      null,
      2
    ),
    "marea-gain.json": JSON.stringify(
      {
        version: 1,
        size: [1200, 800],
        layers: [
          {
            type: "image",
            path: "marea-source.png",
            operations: [
              { op: "exposure", ev: 0.6, mask: "marea-water-mask.png" },
            ],
          },
        ],
      },
      null,
      2
    ),
    "marea-poster.json": JSON.stringify(
      {
        version: 1,
        size: [960, 1200],
        layers: [
          { type: "shape", size: [960, 1200], color: "#f4edd8" },
          {
            type: "shape",
            shape: "ellipse",
            size: [516, 516],
            color: "#ff5c39",
            position: [280, 204],
          },
          {
            type: "text",
            size: [800, 54],
            text: "ESTUDIOS DE MAREA    /    ESTAMPA NO. 01",
            font_size: 25,
            color: "#10203d",
            position: [94, 52],
          },
          {
            type: "text",
            size: [806, 274],
            text: "MAREA",
            font_size: 230,
            color: "#10203d",
            position: [87, 29],
          },
          {
            type: "image",
            path: "marea-edited.png",
            crop: [143, 574, 1155, 739],
            transform: { scale: 0.73, rotate: -12 },
            position: [120, 250],
            styles: [
              {
                type: "shadow",
                offset: [0, 6],
                blur: 16,
                color: "#10203d36",
              },
            ],
          },
          {
            type: "image",
            path: "marea-edited.png",
            transform: { scale: 0.64 },
            position: [94, 494],
            styles: [
              {
                type: "shadow",
                offset: [0, 14],
                blur: 16,
                color: "#10203d45",
              },
            ],
          },
          {
            type: "graphic",
            path: "marea-foam.png",
            crop: [40, 532, 1120, 652],
            transform: { scale: 0.66, rotate: -13 },
            position: [130, 202],
            opacity: 0.82,
          },
          {
            type: "shape",
            size: [768, 2],
            color: "#10203d",
            position: [94, 1070],
          },
          {
            type: "text",
            size: [768, 68],
            text: "LA LUZ QUE DEJA EL AGUA",
            font_size: 36,
            color: "#10203d",
            position: [94, 1084],
          },
          {
            type: "text",
            size: [85, 70],
            text: "01",
            font_size: 52,
            color: "#bd3e2b",
            position: [799, 1075],
          },
        ],
      },
      null,
      2
    ),
  };

  /* ── Comparison Bench ─────────────────────────────────────────── */
  const stage = document.getElementById("compare-stage");
  const afterImg = document.getElementById("compare-after-img");
  const stageTagRight = document.getElementById("stage-tag-right");
  const rangeInput = document.getElementById("compare-range");
  const rangeOutput = document.getElementById("compare-output");
  const modeCaption = document.getElementById("mode-caption");
  const telemetryRecipe = document.getElementById("telemetry-recipe");
  const modeButtons = Array.from(document.querySelectorAll(".mode-btn"));

  function setSplit(pct) {
    const clamped = Math.max(0, Math.min(100, pct));
    const rounded = Math.round(clamped);
    stage.style.setProperty("--split", `${clamped}%`);
    rangeInput.value = String(rounded);
    rangeOutput.textContent = `${rounded}%`;
  }

  function setMode(key) {
    const cfg = MODES[key];
    if (!cfg) return;
    afterImg.src = cfg.src;
    afterImg.alt = cfg.alt;
    stageTagRight.textContent = cfg.tag;
    modeCaption.textContent = cfg.caption;
    telemetryRecipe.textContent = cfg.recipe;
    stage.setAttribute("aria-labelledby", cfg.tabId);

    for (const btn of modeButtons) {
      btn.setAttribute("aria-selected", btn.dataset.mode === key ? "true" : "false");
    }
  }

  for (const btn of modeButtons) {
    btn.addEventListener("click", () => setMode(btn.dataset.mode));
  }

  rangeInput.addEventListener("input", () => {
    setSplit(Number(rangeInput.value));
  });

  // Pointer drag directly across the comparison stage
  let dragging = false;

  function updateFromPointer(event) {
    const rect = stage.getBoundingClientRect();
    if (!rect.width) return;
    const pct = ((event.clientX - rect.left) / rect.width) * 100;
    setSplit(pct);
  }

  stage.addEventListener("pointerdown", (event) => {
    if (event.button !== 0 && event.pointerType === "mouse") return;
    dragging = true;
    stage.setPointerCapture(event.pointerId);
    updateFromPointer(event);
  });

  stage.addEventListener("pointermove", (event) => {
    if (!dragging) return;
    updateFromPointer(event);
  });

  function stopDrag(event) {
    if (!dragging) return;
    dragging = false;
    if (stage.hasPointerCapture(event.pointerId)) {
      stage.releasePointerCapture(event.pointerId);
    }
  }

  stage.addEventListener("pointerup", stopDrag);
  stage.addEventListener("pointercancel", stopDrag);

  // Keyboard shortcuts: 1 / 2 / 3 switch mode when not typing in an input/textarea
  document.addEventListener("keydown", (event) => {
    const tag = (event.target && event.target.tagName) || "";
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
    if (event.metaKey || event.ctrlKey || event.altKey) return;
    if (event.key === "1") setMode("grade");
    if (event.key === "2") setMode("masks");
    if (event.key === "3") setMode("gain");
  });

  /* ── Poster Layer Anatomy Highlight ───────────────────────────── */
  const layerButtons = Array.from(document.querySelectorAll(".layer-item"));
  const reticle = document.getElementById("poster-reticle");
  const reticleLabel = document.getElementById("poster-reticle-label");
  const activeReadout = document.getElementById("poster-active-readout");
  let pinnedLayer = null;

  function showReticle(btn) {
    const rect = (btn.dataset.rect || "").split(",").map(Number);
    if (rect.length !== 4 || rect.some(Number.isNaN)) return;
    const [x, y, w, h] = rect;
    reticle.style.left = `${x}%`;
    reticle.style.top = `${y}%`;
    reticle.style.width = `${w}%`;
    reticle.style.height = `${h}%`;
    reticleLabel.textContent = btn.dataset.label || "";
    reticle.hidden = false;
    activeReadout.textContent = btn.dataset.label || "";
  }

  function clearReticle() {
    if (pinnedLayer) {
      showReticle(pinnedLayer);
      return;
    }
    reticle.hidden = true;
    activeReadout.textContent = "Click or hover a layer to highlight";
  }

  for (const btn of layerButtons) {
    btn.addEventListener("mouseenter", () => showReticle(btn));
    btn.addEventListener("focus", () => showReticle(btn));
    btn.addEventListener("mouseleave", clearReticle);
    btn.addEventListener("blur", clearReticle);
    btn.addEventListener("click", () => {
      const wasPinned = pinnedLayer === btn;
      for (const b of layerButtons) b.classList.remove("is-active");
      if (wasPinned) {
        pinnedLayer = null;
        clearReticle();
      } else {
        pinnedLayer = btn;
        btn.classList.add("is-active");
        showReticle(btn);
      }
    });
  }

  /* ── Live JSON Recipe Inspector ───────────────────────────────── */
  const recipeTabs = Array.from(document.querySelectorAll(".recipe-tab"));
  const recipePanel = document.getElementById("recipe-panel");
  const recipeSourcePath = document.getElementById("recipe-source-path");
  const recipeStatus = document.getElementById("recipe-status");
  const recipeCode = document.getElementById("recipe-code");
  const copyJsonBtn = document.getElementById("copy-json-btn");
  const recipeCache = new Map();

  async function loadRecipe(filename, tabEl) {
    const path = `../recipes/${filename}`;
    recipeSourcePath.textContent = path;
    if (tabEl) {
      recipePanel.setAttribute("aria-labelledby", tabEl.id);
    }
    for (const t of recipeTabs) {
      t.setAttribute("aria-selected", t.dataset.recipe === filename ? "true" : "false");
    }

    if (recipeCache.has(filename)) {
      const cached = recipeCache.get(filename);
      recipeCode.textContent = cached.text;
      recipeStatus.textContent = cached.status;
      return;
    }

    recipeStatus.textContent = "Loading…";
    try {
      const res = await fetch(path, { cache: "no-store" });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const raw = await res.text();
      const entry = { text: raw.trim(), status: "Loaded live" };
      recipeCache.set(filename, entry);
      recipeCode.textContent = entry.text;
      recipeStatus.textContent = entry.status;
    } catch {
      const fallback = FALLBACK_RECIPES[filename] || "{}";
      const entry = { text: fallback, status: "Inline fallback (offline)" };
      recipeCache.set(filename, entry);
      recipeCode.textContent = entry.text;
      recipeStatus.textContent = entry.status;
    }
  }

  for (const tab of recipeTabs) {
    tab.addEventListener("click", () => loadRecipe(tab.dataset.recipe, tab));
  }

  /* ── Copy Buttons ─────────────────────────────────────────────── */
  async function copyText(text, button, defaultLabel) {
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(text);
      } else {
        const ta = document.createElement("textarea");
        ta.value = text;
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.select();
        document.execCommand("copy");
        document.body.removeChild(ta);
      }
      button.textContent = "Copied";
    } catch {
      button.textContent = "Copy failed";
    }
    window.setTimeout(() => {
      button.textContent = defaultLabel;
    }, 1600);
  }

  copyJsonBtn.addEventListener("click", () => {
    copyText(recipeCode.textContent || "", copyJsonBtn, "Copy JSON");
  });

  for (const btn of document.querySelectorAll(".copy-cmd")) {
    btn.addEventListener("click", () => {
      const target = document.getElementById(btn.dataset.target);
      if (target) copyText(target.textContent || "", btn, "Copy");
    });
  }

  // Initial state
  setSplit(50);
  setMode("grade");
  loadRecipe("marea-edit.json", document.getElementById("rtab-edit"));
})();
