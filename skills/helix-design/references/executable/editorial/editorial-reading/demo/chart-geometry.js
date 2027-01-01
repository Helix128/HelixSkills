/* Original Chromium getBBox/getScreenCTM exporter for every chart hour/tick pair. */
(function (global) {
  "use strict";

  function screenRect(element, box) {
    const matrix = element.getScreenCTM();
    if (!matrix) throw new Error("SVG element has no screen transform");
    const corners = [
      new DOMPoint(box.x, box.y).matrixTransform(matrix),
      new DOMPoint(box.x + box.width, box.y).matrixTransform(matrix),
      new DOMPoint(box.x + box.width, box.y + box.height).matrixTransform(matrix),
      new DOMPoint(box.x, box.y + box.height).matrixTransform(matrix),
    ];
    const xs = corners.map((point) => point.x);
    const ys = corners.map((point) => point.y);
    const left = Math.min(...xs);
    const right = Math.max(...xs);
    const top = Math.min(...ys);
    const bottom = Math.max(...ys);
    return { left, top, right, bottom, width: right - left, height: bottom - top };
  }

  function measuredBox(element) {
    const box = element.getBBox();
    const style = getComputedStyle(element);
    const inset = style.stroke === "none" ? 0 : parseFloat(style.strokeWidth || "0") / 2;
    const user = {
      x: box.x - inset,
      y: box.y - inset,
      width: box.width + 2 * inset,
      height: box.height + 2 * inset,
    };
    return { user, css: screenRect(element, user) };
  }

  function overlaps(first, second) {
    return first.left < second.right && first.right > second.left && first.top < second.bottom && first.bottom > second.top;
  }

  function verticalGap(label, tick) {
    if (tick.bottom <= label.top) return label.top - tick.bottom;
    if (label.bottom <= tick.top) return tick.top - label.bottom;
    return -Math.min(label.bottom - tick.top, tick.bottom - label.top);
  }

  function collect(variant) {
    const labels = [...document.querySelectorAll(".wake-chart .chart-time-label")];
    const ticks = new Map([...document.querySelectorAll(".wake-chart .chart-disturbance-tick")].map((tick) => [
      Number(tick.dataset.observationIndex), tick,
    ]));
    if (labels.length !== 9) throw new Error("Expected nine measured time labels");
    return labels.map((label) => {
      const index = Number(label.dataset.observationIndex);
      const labelBox = measuredBox(label);
      const tick = ticks.get(index) || null;
      const tickBox = tick ? measuredBox(tick) : null;
      return {
        variant,
        observation_index: index,
        time: label.textContent,
        tick_expected: Boolean(tick),
        label_bbox_css: labelBox.css,
        label_bbox_user: labelBox.user,
        tick_bbox_css: tickBox ? tickBox.css : null,
        tick_bbox_user: tickBox ? tickBox.user : null,
        horizontal_overlap: tickBox ? (labelBox.css.left < tickBox.css.right && labelBox.css.right > tickBox.css.left) : null,
        vertical_gap_css_px: tickBox ? verticalGap(labelBox.css, tickBox.css) : null,
        overlap: tickBox ? overlaps(labelBox.css, tickBox.css) : false,
      };
    });
  }

  global.EditorialChartGeometry = { collect, measuredBox, overlaps, verticalGap };
}(window));
