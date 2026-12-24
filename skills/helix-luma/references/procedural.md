# Procedural images

Design a rule that is visible in the result. A signed distance field gives precise silhouettes and bands. A flow field gives directional texture. Cellular distance gives territories with controllable size. Seeded sampling gives repeatable variation. Use noise to modulate a property of the design, such as edge displacement or strand thickness, and explain how much variation belongs there.

Use SVG for geometric art that must remain editable or scale cleanly. Use Python for reproducible offline pixels and a reference implementation. Use a fragment shader for independent per-pixel evaluation with live feedback. Switch to a compute pass when the algorithm needs shared data, iterative simulation, or an explicit buffer pipeline.

## Worked example · Interference Plate

![Thin gold contour lines curl around two foci and fade into a deep teal field](../assets/interference.png)

*CPU PNG at 900 × 600 with phase 0.60. The shader uses the same field and palette.*

Brief: create a wide cover texture with tight contours near two off-center foci and quiet edges for overlaid type. A weighted sum of distances to the foci sets the contour levels. The second focus has less weight so it pulls the lines without splitting the composition in two. A sine term warps the levels, a central falloff darkens the perimeter, and a resolution-dependent smoothstep softens the thin bands.

From the skill directory, run the [CPU renderer](../examples/interference.py) with Python 3:

```sh
python3 examples/interference.py plate.png --width 900 --height 600 --phase 0.6
```

Open the self-contained [GLSL / WebGL2 example](../examples/interference.html) in a WebGL2-capable browser. Move **Contour warp** through zero and back to 0.60. Save the PNG at the chosen value. The CPU and shader use the same field, pixel centers and palette. The Python loop flips its image rows to match WebGL's lower-left origin. Compare structure and color with a small tolerance for GPU floating-point and quantization differences.

Check contour placement at both foci, quiet edges, stripe thickness at delivery scale, and exported width and height. On a portrait crop, look for clipped foci before changing the field. For animation, record the time and frame rate, then inspect any seam where the loop restarts. For production shaders, surface compile/link failures and check capture at the requested drawing-buffer size. If WebGL2 is absent, the CPU still preserves the fixed phase and dimensions.

[WebGL2 reference](https://developer.mozilla.org/en-US/docs/Web/API/WebGL2RenderingContext) · [WebGL best practices](https://developer.mozilla.org/en-US/docs/Web/API/WebGL_API/WebGL_best_practices)
