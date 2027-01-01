/* Original no-build view bound to the generated canonical report. */
(function () {
  "use strict";
  const report = window.PRODUCT_SPEC_REPORT;
  const layout = document.body.dataset.layout;
  const variants = ["low", "standard", "extended"];
  let selected = "standard";
  const byId = (id) => document.getElementById(id);
  const svgNS = "http" + "://" + "www.w3.org/2000/svg";

  function text(tag, value, className) {
    const element = document.createElement(tag);
    element.textContent = value;
    if (className) element.className = className;
    return element;
  }

  function renderSvgNode(definition) {
    const element = document.createElementNS(svgNS, definition.tag);
    Object.entries(definition.attrs || {}).forEach(([key, value]) => element.setAttribute(key, value));
    if (definition.text) element.appendChild(document.createTextNode(definition.text));
    (definition.children || []).forEach((child) => element.appendChild(renderSvgNode(child)));
    return element;
  }

  function state() { return report.states[layout][selected]; }

  function renderVariantButtons() {
    const group = byId("variant-buttons");
    group.replaceChildren();
    variants.forEach((id) => {
      const variant = report.states[layout][id].selected_variant;
      const button = text("button", variant.label);
      button.type = "button";
      button.dataset.variant = id;
      button.setAttribute("aria-pressed", String(id === selected));
      button.addEventListener("click", () => selectVariant(id));
      group.appendChild(button);
    });
  }

  function renderTable(current) {
    byId("spec-caption").textContent = `${current.selected_variant.label}; all dimensions in mm; two-decimal display; drawing 4:1.`;
    const rows = byId("spec-rows");
    rows.replaceChildren();
    current.dimensions.forEach((dimension) => {
      const row = document.createElement("tr");
      row.dataset.dimensionId = dimension.id;
      const heading = text("th", dimension.label);
      heading.scope = "row";
      heading.appendChild(text("span", `${dimension.symbol} / ${dimension.role}`));
      row.appendChild(heading);
      [dimension.display, `${dimension.lower_mm} mm`, `${dimension.upper_mm} mm`].forEach((value) => row.appendChild(text("td", value, "numeric")));
      row.appendChild(text("td", dimension.datum, "numeric"));
      row.appendChild(text("td", dimension.primitive));
      rows.appendChild(row);
    });
  }

  function selectVariant(id) {
    if (!variants.includes(id)) return;
    selected = id;
    const current = state();
    document.querySelectorAll("[data-variant]").forEach((button) => {
      if (button.tagName === "BUTTON") button.setAttribute("aria-pressed", String(button.dataset.variant === id));
    });
    byId("drawing-canvas").replaceChildren(renderSvgNode(current.svg));
    renderTable(current);
    const height = current.dimensions.find((item) => item.id === "cap-height");
    const travel = current.dimensions.find((item) => item.id === "stem-travel");
    byId("selection-status").textContent = `${current.selected_variant.fitting_intent}. Height ${height.display}; travel ${travel.display}.`;
    document.title = `K3 ${id} — ${layout === "spec-led" ? "numeral" : "geometry"}-led specification`;
  }

  function setZoom(value) {
    const viewport = byId("drawing-viewport");
    viewport.dataset.zoom = value;
    viewport.scrollLeft = 0;
    document.querySelectorAll("button[data-zoom]").forEach((button) => button.setAttribute("aria-pressed", String(button.dataset.zoom === value)));
  }

  byId("subject-description").textContent = state().notes.description;
  byId("inspection-note").textContent = state().notes.inspection;
  renderVariantButtons();
  selectVariant(selected);
  document.querySelectorAll("button[data-zoom]").forEach((button) => button.addEventListener("click", () => setZoom(button.dataset.zoom)));
  byId("drawing-viewport").addEventListener("keydown", (event) => {
    if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
      event.preventDefault();
      event.currentTarget.scrollLeft += event.key === "ArrowRight" ? 60 : -60;
    } else if (event.key === "Home") {
      event.preventDefault(); event.currentTarget.scrollLeft = 0;
    } else if (event.key === "End") {
      event.preventDefault(); event.currentTarget.scrollLeft = event.currentTarget.scrollWidth;
    }
  });
  window.PRODUCT_SPEC_VIEW = Object.freeze({ state, selectVariant, setZoom });
}());
