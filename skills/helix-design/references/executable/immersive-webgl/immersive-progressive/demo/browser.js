/* Original local-only progressive renderer. No fetches, animation clock or text-in-canvas UI. */
(function () {
  "use strict";
  let fixture;
  let state;
  let backend = null;
  let pendingView = null;
  const runtimeErrors = [];
  let activeRendererError = null;
  const reducedQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
  let reduced = reducedQuery.matches;
  let viewToken = 0;
  const eventLog = [];
  const sceneElement = document.getElementById("scene");
  if (!sceneElement) return;
  let canvas = document.getElementById("scene-canvas");
  const status = document.getElementById("render-status");
  const announce = document.getElementById("scene-announcement");
  const buttons = [...document.querySelectorAll("[data-view-control]")];

  function projection(camera) {
    const yaw = camera.yaw * Math.PI / 180;
    const pitch = camera.pitch * Math.PI / 180;
    return {cy: Math.cos(yaw), sy: Math.sin(yaw), cp: Math.cos(pitch), sp: Math.sin(pitch), zoom: camera.zoom};
  }
  function box(cx, cy, cz, sx, sy, sz, color, layer) {
    const x0 = cx - sx / 2, x1 = cx + sx / 2, y0 = cy - sy / 2, y1 = cy + sy / 2, z0 = cz - sz / 2, z1 = cz + sz / 2;
    const faces = [
      [[x0,y0,z1],[x1,y0,z1],[x1,y1,z1],[x0,y1,z1],[0,0,1]],
      [[x1,y0,z0],[x0,y0,z0],[x0,y1,z0],[x1,y1,z0],[0,0,-1]],
      [[x1,y0,z1],[x1,y0,z0],[x1,y1,z0],[x1,y1,z1],[1,0,0]],
      [[x0,y0,z0],[x0,y0,z1],[x0,y1,z1],[x0,y1,z0],[-1,0,0]],
      [[x0,y1,z1],[x1,y1,z1],[x1,y1,z0],[x0,y1,z0],[0,1,0]],
      [[x0,y0,z0],[x1,y0,z0],[x1,y0,z1],[x0,y0,z1],[0,-1,0]],
    ];
    const vertices = [];
    faces.forEach((face, faceIndex) => {
      const shade = [0.82, 0.62, 0.72, 0.56, 1, 0.42][faceIndex];
      [0,1,2,0,2,3].forEach((index) => vertices.push({position: face[index].slice(0,3), normal: face[4], color: color.map((channel) => channel * shade), layer}));
    });
    return vertices;
  }
  function modelPrimitives(view, quality) {
    const shell = view === "service" ? [0.065,0.16,0.19] : [0.10,0.28,0.32];
    const vertices = [
      ...box(-1.20,0,0,0.46,0.48,0.74,[0.28,0.62,0.66],"inlet"),
      ...box(-0.10,0,0,1.55,0.84,1.15,shell,"mixing-volume"),
      ...box(1.13,0,0,0.42,0.92,1.0,[0.31,0.57,0.56],"sensor-rack"),
      ...box(0,-0.51,0,3.25,0.06,1.6,[0.055,0.13,0.16],"floor"),
    ];
    for (let port = 0; port < 6; port += 1) {
      vertices.push(...box(1.04 + (port % 2) * 0.18,0.60 - Math.floor(port / 2) * 0.26,0.53,0.12,0.12,0.08,[0.91,0.76,0.39],"ports"));
    }
    const layers = window.CalderScene.LAYERS[view];
    if (layers.includes("tracer-route")) {
      const samples = window.CalderScene.routeSamples(fixture, quality);
      samples.slice(0,-1).forEach((sample, index) => {
        const next = samples[index + 1];
        const x = -1.25 + (sample[0] + next[0]) * 0.5 * 2.45;
        const y = 0.03 + (sample[1] + next[1]) * 0.5 * 0.26;
        // Explanatory route is an overlay just in front of the mixing shell, not a fluid simulation.
        vertices.push(...box(x,y,0.64,2.45 / (samples.length - 1) * 1.1,0.035,0.035,[0.98,0.67,0.25],"tracer-route"));
      });
    }
    if (layers.includes("service-zone")) vertices.push(...box(1.10,-0.47,0.87,1.08,0.035,0.65,[0.66,0.27,0.22],"service-zone"));
    return vertices;
  }
  function createWebGL() {
    const gl = canvas.getContext("webgl2", {alpha: false, antialias: true, preserveDrawingBuffer: true, powerPreference: "low-power"});
    if (!gl) return null;
    const vertexSource = `#version 300 es
      precision highp float;
      layout(location=0) in vec3 a_position;
      layout(location=1) in vec3 a_color;
      uniform vec4 u_camera;
      uniform vec2 u_depth;
      out vec3 v_color;
      void main() {
        float x1 = u_camera.x*a_position.x + u_camera.y*a_position.z;
        float z2 = -u_camera.y*a_position.x + u_camera.x*a_position.z;
        float y2 = u_camera.z*a_position.y - u_camera.w*z2;
        float depth = u_camera.w*a_position.y + u_camera.z*z2;
        gl_Position = vec4(x1*u_depth.x/u_depth.y, y2*u_depth.x/u_depth.y, -depth/8.0, 1.0);
        v_color = a_color;
      }`;
    const fragmentSource = `#version 300 es
      precision highp float;
      in vec3 v_color;
      out vec4 out_color;
      void main() { out_color = vec4(v_color, 1.0); }`;
    function shader(type, source) {
      const value = gl.createShader(type);
      gl.shaderSource(value, source);
      gl.compileShader(value);
      if (!gl.getShaderParameter(value, gl.COMPILE_STATUS)) throw new Error("Local shader compilation failed: " + gl.getShaderInfoLog(value));
      return value;
    }
    const program = gl.createProgram();
    gl.attachShader(program, shader(gl.VERTEX_SHADER, vertexSource));
    gl.attachShader(program, shader(gl.FRAGMENT_SHADER, fragmentSource));
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error("Local shader link failed: " + gl.getProgramInfoLog(program));
    const buffer = gl.createBuffer();
    const vao = gl.createVertexArray();
    gl.bindVertexArray(vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.enableVertexAttribArray(0);
    gl.enableVertexAttribArray(1);
    gl.vertexAttribPointer(0,3,gl.FLOAT,false,24,0);
    gl.vertexAttribPointer(1,3,gl.FLOAT,false,24,12);
    gl.useProgram(program);
    gl.enable(gl.DEPTH_TEST);
    gl.disable(gl.CULL_FACE);
    const debug = gl.getExtension("WEBGL_debug_renderer_info");
    const timer = gl.getExtension("EXT_disjoint_timer_query_webgl2");
    return {
      kind: "webgl2", gl, program, buffer, vao,
      uniforms: {camera: gl.getUniformLocation(program,"u_camera"), depth: gl.getUniformLocation(program,"u_depth"), zoom: gl.getUniformLocation(program,"u_zoom")},
      info: {vendor: gl.getParameter(gl.VENDOR), renderer: gl.getParameter(gl.RENDERER), version: gl.getParameter(gl.VERSION), shading_language: gl.getParameter(gl.SHADING_LANGUAGE_VERSION), unmasked_vendor: debug ? gl.getParameter(debug.UNMASKED_VENDOR_WEBGL) : null, unmasked_renderer: debug ? gl.getParameter(debug.UNMASKED_RENDERER_WEBGL) : null, timer_extension: Boolean(timer)}, timer, queries: [], last_gpu_timing: null,
    };
  }
  function resize() {
    const rect = sceneElement.getBoundingClientRect();
    const cap = fixture.quality_tiers[state.quality].pixel_ratio_cap;
    const ratio = Math.min(window.devicePixelRatio || 1, cap);
    const width = Math.max(1, Math.round(rect.width * ratio));
    const height = Math.max(1, Math.round(rect.height * ratio));
    if (canvas.width !== width || canvas.height !== height) { canvas.width = width; canvas.height = height; }
  }
  function drawWebGL() {
    resize();
    const gl = backend.gl;
    gl.viewport(0,0,canvas.width,canvas.height);
    gl.clearColor(0.027,0.075,0.098,1);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    const vertices = modelPrimitives(state.view,state.quality);
    const packed = new Float32Array(vertices.length * 6);
    vertices.forEach((vertex,index) => packed.set([...vertex.position,...vertex.color],index*6));
    gl.bindBuffer(gl.ARRAY_BUFFER,backend.buffer);
    gl.bufferData(gl.ARRAY_BUFFER,packed,gl.STATIC_DRAW);
    const camera = projection(state.camera);
    const aspect = canvas.width / canvas.height;
    gl.uniform4f(backend.uniforms.camera,camera.cy,camera.sy,camera.cp,camera.sp);
    gl.uniform2f(backend.uniforms.depth,state.camera.zoom/2.15,aspect);
    gl.useProgram(backend.program);
    gl.bindVertexArray(backend.vao);
    let query = null;
    if (backend.timer) { query = backend.gl.createQuery(); backend.gl.beginQuery(backend.timer.TIME_ELAPSED_EXT,query); }
    gl.drawArrays(gl.TRIANGLES,0,vertices.length);
    if (query) {
      backend.gl.endQuery(backend.timer.TIME_ELAPSED_EXT);
      backend.queries.push(query);
      if (backend.queries.length > 8) backend.gl.deleteQuery(backend.queries.shift());
    }
    return {primitive_vertices: vertices.length, draw_calls: 1, quality: state.quality};
  }
  function pointProject(point,camera,aspect) {
    const x1 = camera.cy*point[0]+camera.sy*point[2];
    const z2 = -camera.sy*point[0]+camera.cy*point[2];
    const y2 = camera.cp*point[1]-camera.sp*z2;
    return [400+x1*state.camera.zoom*145,240-y2*state.camera.zoom*145];
  }
  function drawCanvas() {
    resize();
    const ctx = backend.ctx;
    const sx = canvas.width/800, sy = canvas.height/480;
    ctx.setTransform(sx,0,0,sy,0,0);
    ctx.fillStyle = "#07171e"; ctx.fillRect(0,0,800,480);
    const camera = projection(state.camera);
    const vertices = modelPrimitives(state.view,state.quality);
    const faces = [];
    for (let index=0; index<vertices.length; index+=3) {
      const triangle = vertices.slice(index,index+3);
      const points = triangle.map((vertex) => pointProject(vertex.position,camera,800/480));
      const depth = triangle.reduce((sum,vertex) => {const z2=-camera.sy*vertex.position[0]+camera.cy*vertex.position[2];return sum+camera.sp*vertex.position[1]+camera.cp*z2;},0)/3;
      faces.push({points,depth,color:triangle[0].color});
    }
    faces.sort((a,b) => a.depth-b.depth).forEach((face) => {
      ctx.beginPath(); ctx.moveTo(...face.points[0]); ctx.lineTo(...face.points[1]); ctx.lineTo(...face.points[2]); ctx.closePath();
      ctx.fillStyle = `rgb(${face.color.map((value) => Math.round(value*255)).join(",")})`; ctx.fill();
    });
    return {primitive_vertices: vertices.length, draw_calls: faces.length, quality: state.quality};
  }
  function render() {
    if (!backend) return null;
    const rendererName = backend.kind;
    const before = {view:state.view,quality:state.quality,revision:state.revision,camera:clonePublic(state.camera)};
    const stats = rendererName === "webgl2" ? drawWebGL() : drawCanvas();
    state = Object.freeze(state);
    if (before.view !== state.view || before.quality !== state.quality || before.revision !== state.revision || JSON.stringify(before.camera) !== JSON.stringify(state.camera)) throw new Error("Renderer mutated semantic state");
    document.documentElement.dataset.renderer = rendererName;
    window.CalderDemo.last_frame = {view:state.view,quality:state.quality,revision:state.revision,camera:clonePublic(state.camera),renderer:rendererName,width:canvas.width,height:canvas.height,...stats};
    return window.CalderDemo.last_frame;
  }
  function rendererName() { return backend ? backend.kind : "inline-svg"; }
  function recordRendererError(kind,error) {
    const record = {kind,message:error && error.message ? error.message : String(error)};
    runtimeErrors.push(record);
    activeRendererError = record;
    return record;
  }
  function clearRenderer() {
    backend = null;
    canvas.hidden = true;
    window.CalderDemo.last_frame = null;
    document.documentElement.dataset.renderer = "inline-svg";
  }
  function preserveSvg(reason,error=null,kind="renderer_failure") {
    if(error) recordRendererError(kind,error);
    clearRenderer();
    status.textContent = `Inline SVG / ${reason}; reading preserved`;
    status.dataset.rendererState = "unavailable";
    publish(error ? "renderer_error" : "renderer_unavailable","inline-svg");
    return null;
  }
  function renderCurrent() {
    if(!backend) return null;
    try { return render(); }
    catch(error) { return preserveSvg("active renderer failed",error,"renderer_draw_failed"); }
  }
  function freshCanvas() {
    const next = document.createElement("canvas");
    next.id = "scene-canvas";
    next.width = 800; next.height = 480; next.hidden = true;
    next.setAttribute("aria-hidden","true");
    canvas.replaceWith(next);
    canvas = next;
    return canvas;
  }
  function publish(event, rendererName) {
    const record = {event,renderer:rendererName,state:window.CalderScene.apply(fixture,state,{type:"renderer_downshift"})};
    eventLog.push(record);
    sceneElement.dispatchEvent(new CustomEvent("calder:normalized-state",{detail:clonePublic(state)}));
  }
  function clonePublic(value) { return JSON.parse(JSON.stringify(value)); }
  function updateUI() {
    buttons.forEach((button) => button.setAttribute("aria-pressed",String(button.dataset.viewControl === state.view)));
    document.querySelectorAll("article[data-view]").forEach((article) => article.dataset.active = String(article.dataset.view === state.view));
    sceneElement.querySelectorAll("svg[data-view]").forEach((poster) => { poster.toggleAttribute("hidden", poster.dataset.view !== state.view); });
    sceneElement.dataset.activeView = state.view;
    announce.textContent = `${state.view}: ${fixture.views.find((view) => view.id === state.view).title}`;
  }
  function cancelPendingView(reason) {
    if(!pendingView) return;
    const pending = pendingView;
    pendingView = null;
    window.clearTimeout(pending.timer);
    publish("interrupted_view",rendererName());
    pending.resolve({committed:false,reason,state:clonePublic(state)});
  }
  function setView(view) {
    // Validate immediately, but apply later against the state current at completion.
    window.CalderScene.apply(fixture,state,{type:"select_view",view});
    cancelPendingView("superseded");
    if(reduced) {
      state = window.CalderScene.apply(fixture,state,{type:"select_view",view});
      updateUI();
      publish("select_view/reduced",rendererName());
      return Promise.resolve({committed:true,state:clonePublic(state)});
    }
    return new Promise((resolve) => {
      viewToken += 1;
      const pending = {token:viewToken,view,resolve,timer:null};
      pendingView = pending;
      status.textContent = `${rendererName()} / preparing ${view} / current ${state.view}/${state.quality}/rev${state.revision}`;
      status.dataset.rendererState = "staging";
      pending.timer = window.setTimeout(() => {
        if(pendingView !== pending) return;
        pendingView = null;
        state = window.CalderScene.apply(fixture,state,{type:"select_view",view});
        updateUI();
        const frame = renderCurrent();
        if(frame) {
          status.textContent = `${rendererName()} / ready / ${state.view} / ${state.quality} / rev${state.revision}`;
          status.dataset.rendererState = "ready";
        }
        publish("select_view/committed",rendererName());
        pending.resolve({committed:true,state:clonePublic(state),frame:clonePublic(window.CalderDemo.last_frame)});
      },90);
    });
  }
  function useCanvas(reason) {
    try {
      if(!backend || backend.kind !== "canvas2d") {
        // A canvas cannot switch context families after getContext succeeds.
        backend = null;
        window.CalderDemo.last_frame = null;
        freshCanvas();
        const context = canvas.getContext("2d");
        if(!context) return preserveSvg(`${reason}; Canvas2D unavailable`);
        backend = {kind:"canvas2d",ctx:context,info:{reason}};
      }
      canvas.hidden = false;
      const frame = renderCurrent();
      if(!frame) return null;
      status.textContent = `Canvas2D / ${reason} / ${state.view}/${state.quality}/rev${state.revision}`;
      status.dataset.rendererState = "fallback";
      publish("renderer_downshift","canvas2d");
      return backend;
    } catch(error) {
      return preserveSvg(`${reason}; Canvas2D unavailable`,error,"canvas_initialization_failed");
    }
  }
  function init() {
    const embedded = document.getElementById("calder-fixture");
    if (!embedded) return;
    fixture = window.CalderScene.validateFixture(JSON.parse(embedded.textContent));
    state = window.CalderScene.initialState(fixture,{motion:reduced ? "reduced" : "still"});
    updateUI();
    document.documentElement.dataset.motion = reduced ? "reduced" : "still";
    buttons.forEach((button) => button.addEventListener("click",() => setView(button.dataset.viewControl)));
    reducedQuery.addEventListener("change",(event) => { reduced = event.matches; document.documentElement.dataset.motion = reduced ? "reduced" : "still"; if(reduced)cancelPendingView("reduced-motion"); });
    if (reduced || (navigator.hardwareConcurrency && navigator.hardwareConcurrency <= 2)) {
      status.textContent = reduced ? "Static SVG / reduced motion selected before enhancement" : "Static SVG / low-concurrency downshift";
      status.dataset.rendererState = "reduced";
      publish("reduced_motion","inline-svg");
      return;
    }
    try {
      backend = createWebGL();
      if(!backend) { useCanvas("WebGL2 unavailable"); return; }
      canvas.hidden = false;
      const frame = renderCurrent();
      if(!frame) return;
      status.textContent = "WebGL2 / ready / overview / balanced / rev0";
      status.dataset.rendererState = "ready";
      canvas.addEventListener("webglcontextlost",(event) => {
        event.preventDefault();
        recordRendererError("webgl_context_lost",new Error("Actual WebGL context lost"));
        preserveSvg("WebGL context lost");
      });
      publish("initial_frame","webgl2");
    } catch(error) {
      recordRendererError("webgl_initialization_failed",error);
      useCanvas("WebGL2 initialization failed");
    }
    window.addEventListener("resize",renderCurrent);
  }
  window.CalderDemo = {
    setView,
    selectQuality(quality) {
      state = window.CalderScene.apply(fixture,state,{type:"select_quality",quality});
      updateUI();
      const frame = renderCurrent();
      if(pendingView) status.textContent = `${rendererName()} / preparing ${pendingView.view} / current ${state.view}/${state.quality}/rev${state.revision}`;
      else if(frame) { status.textContent = `${rendererName()} / ready / ${state.view} / ${state.quality} / rev${state.revision}`; status.dataset.rendererState = backend.kind === "canvas2d" ? "fallback" : "ready"; }
      publish("select_quality",rendererName());
      return clonePublic(state);
    },
    getState() {return clonePublic(state);},
    getReport() {return {state:clonePublic(state),events:clonePublic(eventLog),errors:clonePublic(runtimeErrors),renderer_error:activeRendererError?clonePublic(activeRendererError):null,pending_view:pendingView?{token:pendingView.token,view:pendingView.view}:null,backend:backend?{kind:backend.kind,info:backend.info,context_valid:Boolean(backend.ctx||backend.gl)}:null,last_frame:window.CalderDemo.last_frame||null,reduced_motion:reduced};},
    forceContextLoss() { if(backend&&backend.kind==="webgl2"){const extension=backend.gl.getExtension("WEBGL_lose_context");if(!extension)throw new Error("WEBGL_lose_context unavailable");extension.loseContext();return true;}return false; },
    pollGpuTiming() {
      if (!backend || backend.kind !== "webgl2" || !backend.timer || !backend.queries.length) return backend ? backend.last_gpu_timing : null;
      const gl = backend.gl;
      while (backend.queries.length) {
        const query = backend.queries[0];
        if (!gl.getQueryParameter(query,gl.QUERY_RESULT_AVAILABLE)) break;
        backend.queries.shift();
        const disjoint = gl.getParameter(backend.timer.GPU_DISJOINT_EXT);
        const elapsed = gl.getQueryParameter(query,gl.QUERY_RESULT);
        gl.deleteQuery(query);
        backend.last_gpu_timing = {elapsed_ns: elapsed, disjoint};
      }
      return backend.last_gpu_timing;
    },
    useCanvas,
    last_frame:null,
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded",init,{once:true}); else init();
}());
