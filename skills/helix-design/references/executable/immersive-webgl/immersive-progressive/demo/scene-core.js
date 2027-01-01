/* Original dependency-free browser mirror of the Calder normalized scene model. */
(function (global) {
  "use strict";
  const VIEW_IDS = Object.freeze(["overview", "flow", "service"]);
  const QUALITY_IDS = Object.freeze(["draft", "balanced", "detail"]);
  const LAYERS = Object.freeze({
    overview: ["shell", "inlet", "mixing-volume", "sensor-rack", "dimensions"],
    flow: ["shell", "inlet", "mixing-volume", "sensor-rack", "tracer-route", "dimensions"],
    service: ["shell-ghost", "inlet", "mixing-volume", "sensor-rack", "service-zone", "dimensions"],
  });
  function clone(value) { return JSON.parse(JSON.stringify(value)); }
  function fail(message) { throw new Error(message); }
  function validateFixture(fixture) {
    if (!fixture || fixture.schema_version !== 1 || fixture.fixture_id !== "calder-c3-air-corridor") fail("invalid scene fixture");
    if (!Array.isArray(fixture.views) || fixture.views.map((view) => view.id).join(",") !== VIEW_IDS.join(",")) fail("invalid scene view order");
    fixture.views.forEach((view) => {
      if (view.layers.join(",") !== LAYERS[view.id].join(",")) fail("invalid scene layers for " + view.id);
      if (view.camera.yaw < -55 || view.camera.yaw > 55 || view.camera.pitch < 5 || view.camera.pitch > 55 || view.camera.zoom < 0.7 || view.camera.zoom > 1.8) fail("invalid scene camera");
    });
    if (fixture.ports.length !== 6 || fixture.dimensions.service_clearance_mm !== 900) fail("invalid scene dimensions or ports");
    if (QUALITY_IDS.some((id) => !fixture.quality_tiers[id])) fail("invalid quality tiers");
    return fixture;
  }
  function initialState(fixture, requested) {
    validateFixture(fixture);
    const options = requested || {};
    const view = options.view || "overview";
    const quality = options.quality || "balanced";
    if (!VIEW_IDS.includes(view) || !QUALITY_IDS.includes(quality)) fail("invalid initial view or quality");
    const selected = fixture.views.find((item) => item.id === view);
    return {
      schema: "calder-scene-state/v1", fixture_id: fixture.fixture_id,
      view, quality,
      camera: {yaw: selected.camera.yaw, pitch: selected.camera.pitch, zoom: selected.camera.zoom},
      revision: 0, motion: options.motion || "still", renderer_request: options.renderer_request || "auto",
    };
  }
  function apply(fixture, state, event) {
    validateFixture(fixture);
    if (!state || state.schema !== "calder-scene-state/v1" || !event || typeof event.type !== "string") fail("invalid scene state or event");
    const next = clone(state);
    if (event.type === "reset") return initialState(fixture, state);
    if (event.type === "renderer_downshift") return next;
    if (event.type === "select_view") {
      if (!VIEW_IDS.includes(event.view)) fail("unknown scene view: " + event.view);
      const selected = fixture.views.find((item) => item.id === event.view);
      next.view = event.view;
      next.camera = {yaw: selected.camera.yaw, pitch: selected.camera.pitch, zoom: selected.camera.zoom};
    } else if (event.type === "select_quality") {
      if (!QUALITY_IDS.includes(event.quality)) fail("invalid quality tier: " + event.quality);
      next.quality = event.quality;
    } else if (event.type === "orbit") {
      if (!event.delta || !Number.isInteger(event.delta.yaw) || !Number.isInteger(event.delta.pitch)) fail("orbit delta requires integer degrees");
      next.camera.yaw = Math.max(-55, Math.min(55, next.camera.yaw + event.delta.yaw));
      next.camera.pitch = Math.max(5, Math.min(55, next.camera.pitch + event.delta.pitch));
    } else if (event.type === "zoom") {
      if (!Number.isInteger(event.steps) || Math.abs(event.steps) > 4) fail("invalid zoom steps");
      next.camera.zoom = Math.round(Math.max(0.7, Math.min(1.8, next.camera.zoom + event.steps * 0.1)) * 1000) / 1000;
    } else fail("unknown scene event: " + event.type);
    next.revision += 1;
    return next;
  }
  function routeSamples(fixture, quality) {
    if (!QUALITY_IDS.includes(quality)) fail("invalid quality tier: " + quality);
    const segments = fixture.quality_tiers[quality].route_segments;
    return Array.from({length: segments + 1}, (_, index) => [index / segments, Math.sin(index * Math.PI / segments)]);
  }
  global.CalderScene = Object.freeze({VIEW_IDS, QUALITY_IDS, LAYERS, validateFixture, initialState, apply, routeSamples});
}(window));
