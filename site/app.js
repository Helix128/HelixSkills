const demos = [
  {
    name: "Plume",
    description: "Pearl letterforms weave through the fins of a scarlet betta.",
    href: "./plume/",
  },
  {
    name: "Frame Study",
    description: "Shape depth, light, and color around a parked vintage car, one layer at a time.",
    href: "./marea/",
  },
  {
    name: "Tidal Atlas",
    description: "Move the sources of a coastal current and watch particles trace the changing field.",
    href: "./tidal/",
  },
];

const buttons = [...document.querySelectorAll("[data-demo]")];
const images = [...document.querySelectorAll("[data-image]")];
const name = document.querySelector("#demo-name");
const description = document.querySelector("#demo-description");
const link = document.querySelector("#demo-link");
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
let current = 0;
let reveal;

function selectDemo(index, focus = false) {
  if (focus) buttons[index].focus();
  if (current === index) return;

  const forward = index > current;
  current = index;
  const demo = demos[index];
  buttons.forEach((button, i) => {
    button.setAttribute("aria-pressed", String(i === index));
    images[i].hidden = i !== index;
  });
  name.textContent = demo.name;
  description.textContent = demo.description;
  link.textContent = `Open ${demo.name}`;
  link.href = demo.href;

  reveal?.cancel();
  if (!reduced.matches && typeof images[index].animate === "function") {
    reveal = images[index].animate(
      [
        {clipPath: forward ? "inset(0 100% 0 0)" : "inset(0 0 0 100%)"},
        {clipPath: "inset(0)"},
      ],
      {duration: 200, easing: "cubic-bezier(.16, 1, .3, 1)"},
    );
  }
}

buttons.forEach((button, i) => button.addEventListener("click", () => selectDemo(i)));
document.querySelector(".demo-index").addEventListener("keydown", (event) => {
  const index = buttons.indexOf(event.target);
  const last = buttons.length - 1;
  const next = {
    ArrowDown: (index + 1) % buttons.length,
    ArrowRight: (index + 1) % buttons.length,
    ArrowUp: (index + last) % buttons.length,
    ArrowLeft: (index + last) % buttons.length,
    Home: 0,
    End: last,
  }[event.key];
  if (next === undefined) return;
  event.preventDefault();
  selectDemo(next, true);
});
document.addEventListener("keydown", (event) => {
  if (event.ctrlKey || event.metaKey || event.altKey || event.repeat) return;
  if (event.target.closest?.("input, textarea, select, [contenteditable]")) return;
  if (/^[1-3]$/.test(event.key)) selectDemo(Number(event.key) - 1, true);
});
reduced.addEventListener("change", () => reveal?.cancel());

const install = document.querySelector("#install-cmd");
const status = document.querySelector("#install-status");
document.querySelector("#copy-install").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(install.textContent);
    status.textContent = "Install command copied.";
  } catch {
    const range = document.createRange();
    range.selectNodeContents(install);
    getSelection().removeAllRanges();
    getSelection().addRange(range);
    status.textContent = "Install command selected. Use your device’s copy shortcut.";
  }
});
