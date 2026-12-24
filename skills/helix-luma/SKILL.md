---
name: helix-luma
description: >-
  Edit and generate images with reproducible local code, without image models.
  Use for regional adjustments, vector masks, batch retouching, compositing,
  Photoshop UXP automation, procedural textures, mathematical graphics and
  GLSL shaders. Edita imágenes por zonas, automatiza Photoshop o genera
  imágenes mediante ecuaciones, geometría y shaders.
metadata:
  version: "1.0"
---

# HelixLuma

Produce an image and the editable instructions that reproduce it. Use existing pixels for edits and explicit geometry, equations or shaders for new pixels. Use local, non-generative tools throughout.

## Choose the path

| Deliverable | Read |
| --- | --- |
| Local raster edit, vector mask, repeatable batch or composite | [Masked editing](references/editing.md) |
| Original procedural still, texture, vector or GLSL render | [Procedural images](references/procedural.md) |
| Layered Photoshop document with reusable paths | [Photoshop UXP](references/photoshop.md) |
| Choose an image library, renderer or GPU backend | [Image and shader tools](references/tools.md) |

HelixLuma works on its own. If the user already has a brief or decisions from HelixDesign, use that material as visual direction. Neither skill is required to install or run the other.

## Work from the intended image

1. Identify the input, intended use, pixel dimensions or physical output size, editable deliverables and protected content. Inspect orientation, alpha, bit depth and color profile when applicable. Ask about choices that materially affect the result, such as a mask that cuts across a subject or whether the handoff requires live PSD adjustments.
2. Specify what should change visually and how it will be judged. For edits, keep the vector path, raster mask and effect parameters separate. For procedural work, tie each exposed parameter to a visible change and fix the seed, phase or frame for an approved still.
3. Work on a copy or in a fresh output directory. Preview with the same framing and size. For open directions, vary a property that changes the result, such as the density of contour lines around the focal region or the softness of a mask edge. Pick using the intended reading size and preserve the approved parameters.
4. Verify the actual export. Check edited and protected areas, geometry, edges, alpha and color as applicable. Confirm dimensions and file format and inspect at intended size. For layered files, reopen the file and exercise the editability requested.
5. Deliver the image, relevant source paths or code, the final settings and verification results. Label unrun visual or runtime checks as pending.

## Work with available tools

Use ImageMagick for local raster recipes, a vector editor or SVG for path geometry, Python for a CPU still, WebGL2 for the supplied GLSL example, and UXP when installed Photoshop is the target. If a GPU or browser is missing, run the CPU example for an equivalent field and record shader verification as pending. If Photoshop is unavailable, deliver the local preview, source and mask, with the PSD check pending. If pixels cannot be inspected, provide exact sample points or manual checks. If execution is unavailable, provide the editable recipe and runnable commands and report that no export was produced.
