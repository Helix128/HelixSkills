const host = "../motion/";
const output = document.querySelector("#edit-image");
const before = document.querySelector("#before");
const after = document.querySelector("#after");
const mask = document.querySelector("#mask");
const frameReference = document.querySelector("#frame-reference");
const maskLegend = document.querySelector("#mask-legend");
const maskToggle = document.querySelector("#mask-toggle");
const split = document.querySelector("#split");
const previousReference = document.querySelector("#previous-reference");
const originalReference = document.querySelector("#original-reference");
const back = document.querySelector("#step-back");
const next = document.querySelector("#step-next");
const status = document.querySelector("#edit-status");
const stepList = document.querySelector("#steps");
const count = document.querySelector("#step-count");
const title = document.querySelector("#step-title");
const description = document.querySelector("#step-description");
const region = document.querySelector("#step-region");
const selection = document.querySelector("#step-selection");
const guideSource = document.querySelector("#guide-source");
const guides = document.querySelector("#guides");
const guideToggle = document.querySelector("#guide-toggle");
const tools = document.querySelector("#step-tools");
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
const images = new Map();

let steps;
let selected = 0;
let requested = 0;
let change = 0;
let reference = "previous";
let viewingMask = false;
let viewingGuides = false;
let animation;
let outgoing;

function loadImage(file) {
  if (!images.has(file)) {
    const image = new Image();
    image.src = host + file;
    const decoded = image.decode().then(() => image.src).catch(error => {
      images.delete(file);
      throw error;
    });
    images.set(file, decoded);
  }
  return images.get(file);
}

function clearTransition() {
  animation?.cancel();
  outgoing?.remove();
  animation = undefined;
  outgoing = undefined;
}

function syncComparison() {
  const amount = (viewingMask || viewingGuides) ? 0 : Number(split.value);
  output.style.setProperty("--split", `${amount}%`);
  split.setAttribute("aria-valuetext", `${amount}% ${reference === "original" ? "original" : "previous edit"}`);
  output.dataset.divider = String(amount > 0 && amount < 100);
  frameReference.hidden = amount < 15;
  frameReference.textContent = reference === "original" ? "Original" : "Previous edit";
  split.disabled = selected === 0 || viewingMask || viewingGuides;
  previousReference.disabled = split.disabled;
  originalReference.disabled = split.disabled;
  maskToggle.disabled = selected === 0;
  maskToggle.setAttribute("aria-pressed", String(viewingMask));
  maskToggle.textContent = viewingMask ? "Hide mask" : "View mask";
  mask.hidden = !viewingMask;
  maskLegend.hidden = !viewingMask;
  after.hidden = viewingMask;
  guides.toggleAttribute("hidden", !viewingGuides || !guides.childElementCount);
  guideSource.hidden = !viewingGuides;
  guideToggle.setAttribute("aria-pressed", String(viewingGuides));
  const depth = steps?.[selected].guides?.image;
  guideToggle.textContent = depth
    ? (viewingGuides ? "Hide depth map" : "View depth map")
    : (viewingGuides ? "Hide guides" : "Show guides");
}

function referenceIndex(index) {
  return reference === "original" ? 0 : Math.max(0, index - 1);
}

async function selectStep(index) {
  if (!steps || index < 0 || index >= steps.length) return;
  const ticket = ++change;
  requested = index;
  clearTransition();
  try {
    const animateEdit = index !== selected && !viewingMask && !reduced.matches
      && typeof after.animate === "function";
    const adjacent = index === selected - 1 ? selected : Math.max(0, index - 1);
    const [currentImage, referenceImage, previousImage] = await Promise.all([
      loadImage(`photo-${index}.webp`),
      loadImage(`photo-${referenceIndex(index)}.webp`),
      animateEdit ? loadImage(`photo-${adjacent}.webp`) : null,
    ]);
    if (ticket !== change) return;

    if (previousImage && !reduced.matches) {
      outgoing = after.cloneNode();
      outgoing.src = previousImage;
      outgoing.removeAttribute("id");
      outgoing.className = "outgoing";
      outgoing.setAttribute("aria-hidden", "true");
      after.after(outgoing);
      const oldFrame = outgoing;
      animation = oldFrame.animate([{opacity: 1}, {opacity: 0}], {
        duration: 190,
        easing: "cubic-bezier(.2, .65, .3, 1)",
        fill: "forwards",
      });
      animation.addEventListener("finish", () => oldFrame.remove(), {once: true});
    }
    if (selected !== index) split.value = "0";
    selected = index;
    viewingMask = false;
    viewingGuides = false;
    mask.hidden = true;
    before.src = referenceImage;
    after.src = currentImage;
    const step = steps[index];
    title.textContent = step.name;
    description.textContent = step.description;
    region.textContent = step.region;
    selection.hidden = !step.selection;
    selection.textContent = step.selection
      ? `${step.selection.label} · ${step.selection.description}`
      : "";
    tools.hidden = !step.tools?.length;
    tools.textContent = step.tools?.length ? `Tools: ${step.tools.join(" · ")}` : "";
    guides.replaceChildren();
    for (const polygon of step.guides?.polygons || []) {
      const shape = document.createElementNS("http://www.w3.org/2000/svg", "polygon");
      shape.setAttribute("points", polygon.map(point => point.join(",")).join(" "));
      guides.append(shape);
    }
    for (const point of step.guides?.points || []) {
      const shape = document.createElementNS("http://www.w3.org/2000/svg", "circle");
      shape.setAttribute("cx", point[0]);
      shape.setAttribute("cy", point[1]);
      shape.setAttribute("r", Math.max(guides.viewBox.baseVal.width, guides.viewBox.baseVal.height) / 150);
      guides.append(shape);
    }
    guideToggle.disabled = !guides.childElementCount && !step.guides?.image;
    count.textContent = `${String(index).padStart(2, "0")} / ${String(steps.length - 1).padStart(2, "0")}`;
    back.disabled = index === 0;
    next.disabled = index === steps.length - 1;
    for (const button of stepList.querySelectorAll("button")) {
      if (Number(button.dataset.step) === index) button.setAttribute("aria-current", "step");
      else button.removeAttribute("aria-current");
    }
    status.textContent = "";
    syncComparison();
    if (index + 1 < steps.length) loadImage(`photo-${index + 1}.webp`).catch(() => {});
  } catch {
    if (ticket !== change) return;
    requested = selected;
    status.textContent = "That frame could not load. Select the edit again to retry.";
  }
}

function setReference(value) {
  reference = value;
  previousReference.setAttribute("aria-pressed", String(value === "previous"));
  originalReference.setAttribute("aria-pressed", String(value === "original"));
  if (Number(split.value) === 0) split.value = "50";
  selectStep(requested);
}

guideToggle.addEventListener("click", async () => {
  if (requested !== selected) return;
  clearTransition();
  const ticket = ++change;
  if (viewingGuides) {
    viewingGuides = false;
    syncComparison();
    return;
  }
  try {
    const depth = steps[selected].guides?.image;
    const source = await loadImage(depth || "photo-0.webp");
    if (ticket !== change) return;
    guideSource.src = source;
    guideSource.alt = depth ? "Relative depth. Lighter areas are generally closer." : "";
    viewingGuides = true;
    viewingMask = false;
    status.textContent = "";
    syncComparison();
  } catch {
    if (ticket === change) status.textContent = "The inspection image could not load. Try again.";
  }
});
previousReference.addEventListener("click", () => setReference("previous"));
originalReference.addEventListener("click", () => setReference("original"));
split.addEventListener("input", syncComparison);
back.addEventListener("click", () => selectStep(requested - 1));
next.addEventListener("click", () => selectStep(requested + 1));
reduced.addEventListener("change", clearTransition);
maskToggle.addEventListener("click", async () => {
  if (requested !== selected) return;
  clearTransition();
  const ticket = ++change;
  if (viewingMask) {
    viewingMask = false;
    syncComparison();
    return;
  }
  try {
    const source = await loadImage(`mask-${selected}.webp`);
    if (ticket !== change) return;
    mask.src = source;
    viewingMask = true;
    viewingGuides = false;
    status.textContent = "";
    syncComparison();
  } catch {
    if (ticket !== change) return;
    status.textContent = "The mask could not load. Use View mask to retry.";
  }
});

async function start() {
  try {
    const response = await fetch(`${host}steps.json`);
    if (!response.ok) throw new Error("Missing edit history");
    const data = await response.json();
    steps = data.steps;
    guides.setAttribute("viewBox", `0 0 ${data.width} ${data.height}`);
    for (const image of [before, after, mask, guideSource]) {
      image.width = data.width;
      image.height = data.height;
    }
    after.alt = data.source.alt;
    steps.forEach((step, index) => {
      const item = document.createElement("li");
      const button = document.createElement("button");
      button.type = "button";
      button.dataset.step = String(index);
      const number = document.createElement("span");
      number.textContent = String(index).padStart(2, "0");
      button.append(number, document.createTextNode(step.name));
      button.addEventListener("click", () => selectStep(index));
      item.append(button);
      stepList.append(item);
    });
    await selectStep(steps.length - 1);
  } catch {
    status.textContent = "The edit history could not load. Reload to try again.";
  }
}

start();
