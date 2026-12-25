---
name: helix-luma
description: >-
  Edit, retouch and composite images locally with versioned editable recipes.
  Use for masked tone and color adjustments, layer composition, text, collages,
  cloning, restoration, depth-assisted masking, textures, distortion,
  procedural images, GLSL, or
  optional PSD and XCF handoff. Edita imágenes por zonas, retoca fotografías
  y crea composiciones por capas con recetas reproducibles.
metadata:
  version: "2.0"
---

# HelixLuma

Deliver the rendered image with the source assets and the recipe that reproduces it. The portable pipeline uses local Pillow and NumPy. Use procedural geometry or shaders for authored effects.

| Deliverable | Start here |
| --- | --- |
| Local retouch, color adjustment, layer composition or reusable effect | [Local recipe workflow and catalog](references/local.md) |
| Connected-color selection, assisted masks and vectors | [Selection masks](references/local.md#selection-masks) · [Masked editing](references/editing.md) |
| Optional relative depth for a still image | [Depth-assisted editing](references/editing.md#depth-assisted-editing) |
| Original procedural still, texture or GLSL | [Procedural images](references/procedural.md) |
| Native layered document requested by the user | [Photoshop UXP](references/photoshop.md) or [GIMP handoff](references/local.md#optional-editor-handoff) |
| Choose an image library or backend | [Image and shader tools](references/tools.md) |

## Run the local workflow

1. Inspect the source with `python -B scripts/luma.py inspect INPUT`. Record orientation, size, profile and alpha as applicable, the target appearance and which areas must remain protected. Read the local guide for runtime setup.
2. Find operations with `python -B scripts/luma.py catalog search NAME`. Read the operation status and gap. Start from a catalog recipe or make a version 1 JSON recipe. Capture source paths, live text and font choices, order of layers, and masks. Use the connected-color wand, optional GrabCut, vector shapes or a combination to build a mask. Clarify consequential boundaries and native-file requirements.
3. Render with `python -B scripts/luma.py render recipe.json preview.png --preview 720 --backend cpu`. For image edits, run the [visual review](references/editing.md#visual-review) against the source and previous stage. Correct visible problems before rendering the final.
4. Render the approved recipe at full size with `python -B scripts/luma.py render recipe.json final.png`. Verify the output actually exists and review it at the intended viewing size. Inspect backend events and report the fallback reason where relevant. Use the optional editors only when the user asks for a native file or an editor-specific feature.
5. Hand off the final PNG, recipe, masks and other inputs needed to edit it. Reopen the recipe and change one editable decision for layered handoffs. Report any unrun format, hardware, editor or client checks.

Use [Marea](references/local.md#marea) to practice selective grading, protected pixels, an editable collage and CPU/GPU exposure validation with the same source art. HelixDesign can provide visual direction when available. Both skills run independently.
