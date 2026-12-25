(() => {
  const STAGES = [
    {
      id: "plume",
      num: "01",
      label: "PLUME",
      hud: "STAGE 01 / 03 · PLUME",
      frameId: "SPECIMEN 01 // PLUME",
      spec: "1440×900 · 11.6:1 CONTRAST · 0 JS",
      image: "./assets/plume-desktop.webp",
      alt: "Plume showcase desktop capture showing cobalt poster typography and asymmetric editorial layout",
      width: 1440,
      height: 900,
      caption: "Poster-scale typography, warm cream ink on cobalt ground, zero runtime JavaScript.",
      ctaLabel: "Launch Plume →",
      ctaHref: "./plume/",
      inspectHref: "#plume",
    },
    {
      id: "marea",
      num: "02",
      label: "MAREA",
      hud: "STAGE 02 / 03 · MAREA",
      frameId: "SPECIMEN 02 // MAREA",
      spec: "1200×800 · FLOAT32 RGBA · 0-MASK BIT-EXACT",
      image: "./assets/marea-edited.webp",
      alt: "Marea photograph graded locally through HelixLuma Float32 color pipeline",
      width: 1200,
      height: 800,
      caption: "Local Float32 color grading with declarative JSON recipes and bit-exact 0-mask identity.",
      ctaLabel: "Open Marea Studio →",
      ctaHref: "./marea/",
      inspectHref: "#marea",
    },
    {
      id: "interference",
      num: "03",
      label: "INTERFERENCE",
      hud: "STAGE 03 / 03 · INTERFERENCE",
      frameId: "SPECIMEN 03 // INTERFERENCE",
      spec: "900×600 · GLSL ES 3.00 · 60FPS WARP",
      image: "./assets/interference.webp",
      alt: "Interference Plate showing gold contour lines converging between two foci on dark teal",
      width: 900,
      height: 600,
      caption: "Real-time GLSL ES 3.00 contour field rendered on WebGL2 with automatic static fallback.",
      ctaLabel: "Open Shader Studio →",
      ctaHref: "./interference/",
      inspectHref: "#interference",
    },
  ];

  const reducedMotionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");

  const html = document.documentElement;
  const tablist = document.querySelector(".stage-tablist");
  const tabs = Array.from(document.querySelectorAll(".stage-tab"));
  const panel = document.getElementById("stage-panel");
  const hudLabel = document.getElementById("hud-stage-label");
  const ghostNumeral = document.getElementById("ghost-numeral");
  const frameId = document.getElementById("stage-frame-id");
  const frameSpec = document.getElementById("stage-spec");
  const stageImage = document.getElementById("stage-image");
  const stageCaption = document.getElementById("stage-caption");
  const stageCta = document.getElementById("stage-cta");
  const stageInspect = document.getElementById("stage-inspect");

  let activeIndex = 0;
  let activeVt = null;
  let vtSeq = 0;

  function applyStage(index, focusTab = false) {
    const safeIndex = (index + STAGES.length) % STAGES.length;
    const stage = STAGES[safeIndex];
    const seq = ++vtSeq;
    activeIndex = safeIndex;

    const commit = () => {
      if (seq !== vtSeq) return;
      html.dataset.theme = stage.id;

      tabs.forEach((tab, idx) => {
        const isSelected = idx === safeIndex;
        tab.classList.toggle("is-active", isSelected);
        tab.setAttribute("aria-selected", String(isSelected));
        tab.setAttribute("tabindex", isSelected ? "0" : "-1");
      });

      if (panel) panel.setAttribute("aria-labelledby", `tab-${stage.id}`);
      if (hudLabel) hudLabel.textContent = stage.hud;
      if (ghostNumeral) ghostNumeral.textContent = stage.num;
      if (frameId) frameId.textContent = stage.frameId;
      if (frameSpec) frameSpec.textContent = stage.spec;
      if (stageCaption) stageCaption.textContent = stage.caption;
      if (stageCta) {
        stageCta.textContent = stage.ctaLabel;
        stageCta.href = stage.ctaHref;
      }
      if (stageInspect) stageInspect.href = stage.inspectHref;

      if (stageImage && stageImage.getAttribute("src") !== stage.image) {
        stageImage.setAttribute("src", stage.image);
        stageImage.setAttribute("alt", stage.alt);
        stageImage.setAttribute("width", String(stage.width));
        stageImage.setAttribute("height", String(stage.height));
      }

      if (focusTab && tabs[safeIndex]) {
        tabs[safeIndex].focus();
      }
    };

    if (activeVt) {
      try { activeVt.skipTransition(); } catch {}
      activeVt = null;
      commit();
      return;
    }

    if (typeof document.startViewTransition === "function" && !reducedMotionQuery.matches) {
      const vt = document.startViewTransition(commit);
      activeVt = vt;
      vt.ready.catch(() => {});
      vt.finished.catch(() => {}).finally(() => {
        if (activeVt === vt) activeVt = null;
      });
    } else {
      commit();
    }
  }

  tabs.forEach((tab, idx) => {
    tab.addEventListener("click", () => applyStage(idx, false));
  });

  if (tablist) {
    tablist.addEventListener("keydown", (event) => {
      if (event.key === "ArrowDown" || event.key === "ArrowRight") {
        event.preventDefault();
        applyStage(activeIndex + 1, true);
      } else if (event.key === "ArrowUp" || event.key === "ArrowLeft") {
        event.preventDefault();
        applyStage(activeIndex - 1, true);
      } else if (event.key === "Home") {
        event.preventDefault();
        applyStage(0, true);
      } else if (event.key === "End") {
        event.preventDefault();
        applyStage(STAGES.length - 1, true);
      }
    });
  }

  document.addEventListener("keydown", (event) => {
    if (event.metaKey || event.ctrlKey || event.altKey) return;
    const target = event.target;
    if (
      target instanceof HTMLElement &&
      (target.matches("input, textarea, select") || target.isContentEditable)
    ) {
      return;
    }
    if (event.key === "1") applyStage(0, false);
    if (event.key === "2") applyStage(1, false);
    if (event.key === "3") applyStage(2, false);
  });

  // -------------------------------------------------------------------------
  // Bench 02: Marea Before / After Comparison & Mask Inspection
  // -------------------------------------------------------------------------
  const compareStage = document.getElementById("marea-compare");
  const compareSlider = document.getElementById("marea-slider");
  const splitReadout = document.getElementById("marea-split-readout");
  const overlayImg = document.getElementById("marea-overlay-img");
  const maskToggle = document.getElementById("marea-mask-toggle");
  const layerName = document.getElementById("marea-layer-name");
  const rightTag = document.getElementById("marea-right-tag");

  function setCompareSplit(value) {
    const clamped = Math.max(0, Math.min(100, Number(value)));
    if (compareStage) compareStage.style.setProperty("--split", `${clamped}%`);
    if (compareSlider) compareSlider.value = String(clamped);
    if (splitReadout) splitReadout.textContent = `${Math.round(clamped)}%`;
  }

  if (compareSlider) {
    compareSlider.addEventListener("input", () => setCompareSplit(compareSlider.value));
  }

  if (maskToggle && overlayImg) {
    let showingMasks = false;
    maskToggle.addEventListener("click", () => {
      showingMasks = !showingMasks;
      maskToggle.setAttribute("aria-pressed", String(showingMasks));
      if (showingMasks) {
        overlayImg.setAttribute("src", "./assets/marea-masks.webp");
        overlayImg.setAttribute(
          "alt",
          "Marea sky and water mask overlays visualized over the source photograph"
        );
        if (layerName) layerName.textContent = "MASKS";
        if (rightTag) rightTag.textContent = "MASKS";
      } else {
        overlayImg.setAttribute("src", "./assets/marea-edited.webp");
        overlayImg.setAttribute(
          "alt",
          "Marea photograph after HelixLuma local Float32 color grading"
        );
        if (layerName) layerName.textContent = "EDITED";
        if (rightTag) rightTag.textContent = "EDITED";
      }
    });
  }

  // -------------------------------------------------------------------------
  // Bench 03: Interference Plate Live WebGL2 Shader + Static Fallback
  // -------------------------------------------------------------------------
  const canvas = document.getElementById("interference-canvas");
  const fallbackImg = document.getElementById("interference-fallback");
  const warpInput = document.getElementById("contour-warp");
  const warpOutput = document.getElementById("contour-warp-value");
  const warpReset = document.getElementById("warp-reset");
  const shaderStatus = document.getElementById("shader-status");

  function showShaderFallback(message) {
    if (canvas) canvas.hidden = true;
    if (fallbackImg) fallbackImg.hidden = false;
    if (warpInput) warpInput.disabled = true;
    if (warpReset) warpReset.disabled = true;
    if (shaderStatus) shaderStatus.textContent = message;
  }

  if (canvas && warpInput && warpOutput) {
    try {
      const gl = canvas.getContext("webgl2", { alpha: false });
      if (!gl) {
        throw new Error("WebGL2 unavailable — showing static CPU render.");
      }

      function compile(type, scriptId) {
        const shader = gl.createShader(type);
        const source = document.getElementById(scriptId)?.textContent || "";
        gl.shaderSource(shader, source);
        gl.compileShader(shader);
        if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
          throw new Error(gl.getShaderInfoLog(shader) || "Shader compile error.");
        }
        return shader;
      }

      const program = gl.createProgram();
      gl.attachShader(program, compile(gl.VERTEX_SHADER, "interference-vertex"));
      gl.attachShader(program, compile(gl.FRAGMENT_SHADER, "interference-fragment"));
      gl.linkProgram(program);
      if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
        throw new Error(gl.getProgramInfoLog(program) || "Shader link error.");
      }

      gl.useProgram(program);
      const phaseUniform = gl.getUniformLocation(program, "phase");
      gl.uniform2f(
        gl.getUniformLocation(program, "resolution"),
        canvas.width,
        canvas.height
      );
      gl.viewport(0, 0, canvas.width, canvas.height);

      const draw = () => {
        const amount = Number(warpInput.value);
        warpOutput.textContent = amount.toFixed(2);
        gl.uniform1f(phaseUniform, amount);
        gl.drawArrays(gl.TRIANGLES, 0, 3);
      };

      warpInput.addEventListener("input", draw);
      if (warpReset) {
        warpReset.addEventListener("click", () => {
          warpInput.value = "0.6";
          draw();
        });
      }

      canvas.addEventListener("webglcontextlost", (event) => {
        event.preventDefault();
        showShaderFallback("WebGL2 context lost — showing static CPU render.");
      });

      draw();
      if (gl.getError() !== gl.NO_ERROR) {
        throw new Error("WebGL2 draw error — showing static CPU render.");
      }
      if (shaderStatus) {
        shaderStatus.textContent = "WebGL2 active · 900×600 GLSL ES 3.00 fragment shader";
      }
    } catch (error) {
      showShaderFallback(
        error instanceof Error
          ? error.message
          : "WebGL2 unavailable — showing static CPU render."
      );
    }
  }

  // -------------------------------------------------------------------------
  // Install HUD Dock: Copy command
  // -------------------------------------------------------------------------
  const copyBtn = document.getElementById("copy-btn");
  const installCmd = document.getElementById("install-cmd");
  const copyStatus = document.getElementById("copy-status");

  if (copyBtn && installCmd && copyStatus) {
    let resetTimer = 0;
    copyBtn.addEventListener("click", async () => {
      const text = installCmd.textContent.trim();
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          await navigator.clipboard.writeText(text);
        } else {
          const area = document.createElement("textarea");
          area.value = text;
          area.setAttribute("readonly", "");
          area.style.position = "fixed";
          area.style.opacity = "0";
          document.body.appendChild(area);
          area.select();
          document.execCommand("copy");
          document.body.removeChild(area);
        }
        copyBtn.textContent = "Copied";
        copyStatus.textContent = "Install command copied to clipboard.";
        window.clearTimeout(resetTimer);
        resetTimer = window.setTimeout(() => {
          copyBtn.textContent = "Copy";
          copyStatus.textContent = "";
        }, 2400);
      } catch {
        copyStatus.textContent = "Could not copy automatically. Select the command above to copy.";
      }
    });
  }
})();
