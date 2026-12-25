(() => {
  const canvas = document.querySelector("#atlas-canvas");
  const fallback = document.querySelector("#atlas-fallback");
  const controls = document.querySelector(".atlas-controls");
  const toggle = document.querySelector("#toggle-motion");
  const status = document.querySelector("#map-status");
  const xInput = document.querySelector("#source-x");
  const yInput = document.querySelector("#source-y");
  const xOutput = document.querySelector("#source-x-value");
  const yOutput = document.querySelector("#source-y-value");
  const depthControls = document.querySelectorAll('input[name="depth"]');
  const sourceControls = document.querySelectorAll('input[name="source"]');
  const motionPreference = matchMedia("(prefers-reduced-motion: reduce)");
  const width = canvas.width;
  const height = canvas.height;
  const sources = [
    { x: .62, y: .38, color: "#9fe3ce", spin: 1 },
    { x: .79, y: .72, color: "#ffc39b", spin: -1 },
  ];
  const context = canvas.getContext("2d");
  if (!context) {
    controls.querySelectorAll("input, button").forEach(control => { control.disabled = true; });
    status.textContent = "Static preview · canvas unavailable";
    return;
  }

  controls.querySelectorAll("fieldset, button").forEach(control => { control.disabled = false; });

  const map = document.createElement("canvas");
  map.width = width;
  map.height = height;
  const ground = map.getContext("2d");
  let selected = 0;
  let depth = "contours";
  let paused = motionPreference.matches;
  let visible = true;
  let frame = 0;
  let lastTime = 0;
  let dragging = false;
  let seed = 64327;
  const particles = [];

  function random() {
    seed = (1664525 * seed + 1013904223) >>> 0;
    return seed / 4294967296;
  }

  function coastline(y) {
    return 235 + 56 * Math.sin(y / 112) + 38 * Math.sin(y / 51) + 23 * Math.cos(y / 190);
  }

  function drawLandShape(offset) {
    ground.beginPath();
    ground.moveTo(0, 0);
    for (let y = 0; y <= height; y += 3) {
      ground.lineTo(coastline(y) + offset * (1 + .13 * Math.sin(y / 142)), y);
    }
    ground.lineTo(0, height);
    ground.closePath();
  }

  function renderMap() {
    ground.fillStyle = "#092f31";
    ground.fillRect(0, 0, width, height);

    const levels = depth === "surface" ? [72] : depth === "contours" ? [230, 184, 138, 92, 46] : [322, 276, 230, 184, 138, 92, 46];
    levels.forEach((offset, index) => {
      drawLandShape(offset);
      ground.fillStyle = `hsl(169 31% ${17 + (index + (depth === "full" ? 0 : 2)) * 2.15}%)`;
      ground.fill();
      ground.strokeStyle = "rgba(177, 216, 193, .35)";
      ground.lineWidth = 1;
      ground.stroke();
    });

    drawLandShape(0);
    ground.fillStyle = "#d5c697";
    ground.fill();
    ground.strokeStyle = "#f4e3b8";
    ground.lineWidth = 2;
    ground.stroke();

    ground.font = "500 13px sans-serif";
    ground.letterSpacing = "2px";
    ground.fillStyle = "#435d4c";
    ground.fillText("THE PALE COAST", 30, 52);
    ground.fillStyle = "rgba(211, 234, 216, .67)";
    ground.fillText("THE GREEN REACH", 810, 694);

    ground.font = "12px monospace";
    ground.fillStyle = "rgba(211, 234, 216, .58)";
    for (let x = 80; x < width; x += 160) {
      ground.fillRect(x, height - 18, 1, 8);
      ground.fillText(String(x / 8).padStart(3, "0"), x + 5, height - 12);
    }
  }

  function field(x, y) {
    let vx = -1.3;
    let vy = .32;
    for (const source of sources) {
      const dx = x - source.x * width;
      const dy = y - source.y * height;
      const influence = source.spin * 690 / (dx * dx + dy * dy + 8000);
      vx -= dy * influence;
      vy += dx * influence;
    }
    const shore = coastline(y);
    const edge = x - shore;
    if (edge < 80) vx += Math.max(0, 80 - edge) * .06;
    return { x: vx, y: vy };
  }

  function resetParticle(particle) {
    particle.x = 350 + random() * (width - 350);
    particle.y = 15 + random() * (height - 30);
    particle.age = Math.floor(random() * 100);
    particle.life = 90 + Math.floor(random() * 100);
  }

  for (let i = 0; i < 430; i++) {
    const particle = {};
    resetParticle(particle);
    particles.push(particle);
  }

  function drawParticles(delta) {
    context.lineWidth = 1.1;
    context.strokeStyle = "rgba(203, 238, 215, .72)";
    context.beginPath();
    for (const particle of particles) {
      if (delta) {
        const flow = field(particle.x, particle.y);
        particle.x += flow.x * delta;
        particle.y += flow.y * delta;
        particle.age += delta;
      }
      if (particle.x < coastline(particle.y) + 8 || particle.x > width || particle.y < 0 || particle.y > height || particle.age > particle.life) resetParticle(particle);
      let x = particle.x;
      let y = particle.y;
      context.moveTo(x, y);
      for (let i = 0; i < 8; i++) {
        const flow = field(x, y);
        x -= flow.x * 2.5;
        y -= flow.y * 2.5;
        context.lineTo(x, y);
      }
    }
    context.stroke();
  }

  function drawSources() {
    sources.forEach((source, index) => {
      const x = source.x * width;
      const y = source.y * height;
      context.beginPath();
      context.arc(x, y, index === selected ? 12 : 9, 0, Math.PI * 2);
      context.fillStyle = "#092f31";
      context.fill();
      context.strokeStyle = source.color;
      context.lineWidth = index === selected ? 2.5 : 1.5;
      context.stroke();
      context.beginPath();
      context.arc(x, y, 3, 0, Math.PI * 2);
      context.fillStyle = source.color;
      context.fill();
      context.font = "bold 15px sans-serif";
      context.fillText(index ? "B" : "A", x + 16, y - 12);
    });
  }

  function draw(delta = 0) {
    context.drawImage(map, 0, 0);
    drawParticles(delta);
    drawSources();
  }

  function tick(time) {
    frame = 0;
    if (paused || !visible || document.hidden) return;
    const delta = lastTime ? Math.min((time - lastTime) / 16.67, 2) : 0;
    lastTime = time;
    draw(delta);
    frame = requestAnimationFrame(tick);
  }

  function schedule() {
    cancelAnimationFrame(frame);
    frame = 0;
    lastTime = 0;
    if (!paused && visible && !document.hidden) frame = requestAnimationFrame(tick);
  }

  function updateMotion() {
    toggle.textContent = paused ? "Play currents" : "Pause currents";
    toggle.setAttribute("aria-pressed", String(paused));
    status.textContent = paused ? "Currents paused" : "Currents flowing";
    schedule();
  }

  function updateInputs() {
    xInput.value = Math.round(sources[selected].x * 100);
    yInput.value = Math.round(sources[selected].y * 100);
    xOutput.textContent = `${xInput.value}%`;
    yOutput.textContent = `${yInput.value}%`;
    sourceControls[selected].checked = true;
  }

  function moveSelected(x, y) {
    sources[selected].x = Math.max(.05, Math.min(.95, x));
    sources[selected].y = Math.max(.05, Math.min(.95, y));
    updateInputs();
    draw();
  }

  toggle.addEventListener("click", () => { paused = !paused; updateMotion(); });
  depthControls.forEach(input => input.addEventListener("change", () => {
    depth = input.value;
    renderMap();
    draw();
  }));
  sourceControls.forEach(input => input.addEventListener("change", () => {
    selected = Number(input.value);
    updateInputs();
    draw();
  }));
  xInput.addEventListener("input", () => moveSelected(Number(xInput.value) / 100, sources[selected].y));
  yInput.addEventListener("input", () => moveSelected(sources[selected].x, Number(yInput.value) / 100));

  function point(event) {
    const bounds = canvas.getBoundingClientRect();
    return { x: (event.clientX - bounds.left) / bounds.width, y: (event.clientY - bounds.top) / bounds.height };
  }

  canvas.addEventListener("pointerdown", event => {
    const position = point(event);
    const distances = sources.map(source => Math.hypot((position.x - source.x) * width, (position.y - source.y) * height));
    const nearest = distances.indexOf(Math.min(...distances));
    if (distances[nearest] > 45) return;
    selected = nearest;
    dragging = true;
    canvas.setPointerCapture(event.pointerId);
    moveSelected(position.x, position.y);
  });
  canvas.addEventListener("pointermove", event => {
    if (!dragging) return;
    const position = point(event);
    moveSelected(position.x, position.y);
  });
  function endDrag() { dragging = false; }
  canvas.addEventListener("pointerup", endDrag);
  canvas.addEventListener("pointercancel", endDrag);
  canvas.addEventListener("lostpointercapture", endDrag);
  document.addEventListener("visibilitychange", schedule);
  motionPreference.addEventListener("change", event => {
    if (event.matches) { paused = true; updateMotion(); }
  });
  if ("IntersectionObserver" in window) {
    new IntersectionObserver(entries => {
      visible = entries[0].isIntersecting;
      schedule();
    }).observe(canvas);
  }

  renderMap();
  updateInputs();
  draw();
  canvas.hidden = false;
  fallback.hidden = true;
  updateMotion();
})();
