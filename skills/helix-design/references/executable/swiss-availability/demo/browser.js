/* Original no-build interaction for the two structural availability views. */
(function () {
  "use strict";
  const fixture = window.AVAILABILITY_FIXTURE;
  const root = document.getElementById("availability");
  const status = document.getElementById("status");
  const days = Object.fromEntries(fixture.days.map((day) => [day.date, day.label]));
  const slots = Object.fromEntries(fixture.slots.map((slot) => [slot.slot_id, slot]));
  let selectedId = "mon-0900-brake";
  let focusId = selectedId;

  function announcement(slot, collision) {
    const position = `${days[slot.date]} at ${slot.time}`;
    if (collision) {
      return `${position} is unavailable: ${slot.reason}. ${days[slots[selectedId].date]} at ${slots[selectedId].time} remains selected.`;
    }
    return `Selected ${position}: ${slot.service}, ${slot.bench}.`;
  }

  function choose(slot) {
    focusId = slot.slot_id;
    if (slot.availability === "available") {
      selectedId = slot.slot_id;
      status.textContent = announcement(slot, false);
    } else {
      status.textContent = announcement(slot, true);
    }
    render();
    const target = document.querySelector(`[data-slot-id="${focusId}"]`);
    if (target) target.focus();
  }

  function slotControl(slot) {
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.slotId = slot.slot_id;
    button.className = slot.availability === "available" ? "slot available" : "slot unavailable";
    button.setAttribute("aria-pressed", String(slot.slot_id === selectedId));
    button.setAttribute("aria-disabled", String(slot.availability !== "available"));
    button.setAttribute("aria-label", `${days[slot.date]} ${slot.time}, ${slot.service}, ${slot.bench}, ${slot.availability === "available" ? "available" : slot.reason}`);
    button.innerHTML = `<span class="time">${slot.time}</span><span class="service">${slot.service}</span><span class="bench">${slot.bench}</span><span class="cue">${slot.slot_id === selectedId ? "Selected" : slot.availability === "available" ? "Available" : slot.reason}</span>`;
    button.addEventListener("click", () => choose(slot));
    return button;
  }

  function renderRows() {
    const grid = document.createElement("div");
    grid.setAttribute("role", "grid");
    grid.setAttribute("aria-label", "Repair slots grouped by time");
    const times = [...new Set(fixture.slots.map((slot) => slot.time))].sort();
    const matrix = times.map((time) => fixture.days.map((day) => (
      fixture.slots.find((slot) => slot.date === day.date && slot.time === time)
    )));
    const head = document.createElement("div");
    head.setAttribute("role", "row");
    head.className = "grid-row grid-head";
    head.innerHTML = '<span role="columnheader">Time</span>' + fixture.days.map((day) => `<span role="columnheader">${day.label}</span>`).join("");
    grid.appendChild(head);
    times.forEach((time, rowIndex) => {
      const row = document.createElement("div");
      row.setAttribute("role", "row");
      row.className = "grid-row";
      const label = document.createElement("span");
      label.setAttribute("role", "rowheader");
      label.className = "row-label";
      label.textContent = time;
      row.appendChild(label);
      fixture.days.forEach((day, columnIndex) => {
        const slot = matrix[rowIndex][columnIndex];
        const cell = document.createElement("div");
        cell.setAttribute("role", "gridcell");
        cell.setAttribute("aria-selected", String(slot.slot_id === selectedId));
        const control = slotControl(slot);
        control.tabIndex = slot.slot_id === focusId ? 0 : -1;
        control.addEventListener("keydown", (event) => {
          const offsets = {
            ArrowRight: [0, 1],
            ArrowLeft: [0, -1],
            ArrowDown: [1, 0],
            ArrowUp: [-1, 0],
          };
          const offset = offsets[event.key];
          if (!offset) return;
          event.preventDefault();
          const nextRow = rowIndex + offset[0];
          const nextColumn = columnIndex + offset[1];
          const nextSlot = matrix[nextRow] && matrix[nextRow][nextColumn];
          if (nextSlot) {
            focusId = nextSlot.slot_id;
            render();
            document.querySelector(`[data-slot-id="${focusId}"]`).focus();
          }
        });
        cell.appendChild(control);
        row.appendChild(cell);
      });
      grid.appendChild(row);
    });
    return grid;
  }

  function renderDays() {
    const wrapper = document.createElement("div");
    wrapper.className = "day-sections";
    fixture.days.forEach((day) => {
      const section = document.createElement("section");
      const heading = document.createElement("h2");
      heading.textContent = day.label;
      section.appendChild(heading);
      const list = document.createElement("ul");
      fixture.slots.filter((slot) => slot.date === day.date).forEach((slot) => {
        const item = document.createElement("li");
        item.appendChild(slotControl(slot));
        list.appendChild(item);
      });
      section.appendChild(list);
      wrapper.appendChild(section);
    });
    return wrapper;
  }

  function render() {
    root.replaceChildren(root.dataset.layout === "row" ? renderRows() : renderDays());
  }

  status.textContent = announcement(slots[selectedId], false);
  render();
}());
