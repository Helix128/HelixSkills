# Masked image editing

Start with the visual boundary. Use the [connected-color wand or optional GrabCut selection](local.md#selection-masks) when color and edge information can help build the region. Combine a selection with a vector mask to constrain it and inspect the actual edge. A path follows a product edge. A luminance mask follows tonal detail. A combination can keep a bright reflection inside a product while protecting an equally bright background. Use the simplest geometry that describes the boundary at delivery size. Save Bézier paths as SVG or native document paths. Record their coordinate system, including any EXIF rotation, crop or scaling that precedes masking.

For a raster effect, render the mask at target dimensions. White applies the effect, black preserves the source, gray gives partial coverage. Use antialiasing for curved geometry and choose feather based on the edge in the image. Feathering for a hard object edge and for a defocused background may differ. For spatial filters, decide whether surrounding pixels are permitted to influence the result near the boundary. If not, handle the filter's sampling at the edge before compositing.

For opaque images the conceptual blend is `original * (1 - mask) + filtered * mask`. For transparent images, explicitly preserve or change alpha as the brief requires and check premultiplication and hidden RGB at the edges. Work in a documented color space. For profile-sensitive work, convert through a color-managed pipeline and verify the tagged export, rather than stripping or merely relabeling the profile.

## Visual review

Decide what the edit should change in the scene and what detail must survive. For a sequence, compare the source, the previous edit and the new edit at matching coordinates. Look at the whole image at delivery size, then check edges and critical details at 100%. View the mask over the source as well as the rendered result.

- **Edges and texture.** Keep the detail that gives a surface its identity. Look for cutout halos, mask spill, hard fill at a soft edge, distorted texture and sharpening outlines. Review glass, hair and chrome separately when they meet the mask.
- **Light and materials.** Identify the emitter and the receiving surface before adding a glow or reflection. Check direction, position, falloff and occlusion against the scene. Keep window frames, reflections already in the glass and the underlying surface texture. If the geometry cannot support an added reflection, grade the existing highlights.
- **Color and depth.** Compare colors across neighboring materials and neutral areas. Keep contrast and detail in the shadows and highlights. For focus effects, inspect near and far transitions and protect the sharp subject from background blur. Treat predicted depth or normals as relative guidance, inspect their boundaries and refine them with real masks before using them.
- **Decide from the image.** Compare plausible variants at the same zoom and exposure. Keep a stage when its purpose is legible and it survives comparison with the previous stage. Fix or remove a stage with visible artifacts, then check the complete edit again.

Protected-pixel checks and reproducible recipes verify the render. Record the visual changes you checked separately and disclose any visual check you could not perform.

For a brief-to-output flagship workflow, including editable case copies and the handoff manifest, read [Executable flagship workflow](flagship.md). It connects the visual review above to actual CPU cases and real single-image outputs without suggesting implicit semantic masks, artistic approval or extra outports.

## Depth-assisted editing

Use relative depth when an effect depends on distance. A GrabCut or wand mask answers what belongs to a subject or color region. A depth map helps describe how focus or atmosphere falls off through the rest of the scene. Combine them when a predicted boundary crosses an edge that should stay sharp.

For an oriented local RGB still, the optional helper runs [Depth Anything V2 Small q8](https://huggingface.co/onnx-community/depth-anything-v2-small) on CPU through Transformers.js. From the skill folder, set the input and output to absolute paths and run:

```sh
depth_tools=$(mktemp -d)
cp scripts/depth.mjs "$depth_tools/"
npm install --prefix "$depth_tools" --no-save --no-package-lock @huggingface/transformers@4.3.2
node "$depth_tools/depth.mjs" "$input_image" "$depth_png"
```

The first run downloads model weights. Inference reads the image locally. The PNG has the image dimensions, with lighter values generally closer in the scene. It encodes relative ordering. Use calibrated measurements if an edit depends on real distances. Inspect glass, sky, fine edges and reflected surfaces. For a focus mask, choose the sharp depth band, taper coverage beyond it and subtract a reviewed subject mask. Save the depth map, source dimensions, falloff settings and finished mask with the recipe. Regular renders use the saved assets with Pillow and NumPy.

Use estimated normals only when a surface-direction cue changes the edit, for example when developing relief on a known matte surface. Use observed geometry and light direction to check them. Depth and normals alone cannot establish what a mirror or a wet surface should reflect.

## Worked example · protect a colored product

![Original colored fixture, black-and-white curved mask and result with the right side desaturated](../assets/masked-comparison.png)

*Original, rasterized vector mask, and edited PNG from left to right.*

This fixture models a product with a warm badge against a busy colored background. Desaturate the right-hand background and keep the badge unchanged. The Bézier curve follows the space beside the badge, and a one-pixel Gaussian softens the transition without extending to the badge. Use ImageMagick 7 or the ImageMagick 6 `convert` command. From the installed or checked-out skill folder, with a new output directory:

```sh
sh examples/masked-edit.sh ./mask-demo
```

The [example](../examples/masked-edit.sh) writes `source.png`, `region.svg`, `mask.png` and `edited.png`. It refuses an existing output directory. The fixture is opaque RGB. For a real job substitute your source, redraw the SVG on the oriented canvas and update the effect command.

Compare both exports at 100%. At `(36,40)` the amber badge should have the same RGB values. At `(140,40)` RGB should be neutral in the edit and colored in the source. At `(81,40)` a partially covered pixel should be between the original and full grayscale. Both images should be 160 × 80. For production, sample the protected region as a whole and check each batch input's dimensions, orientation and matching path before applying a recipe.

[ImageMagick masks and composite](https://imagemagick.org/composite/) · [ImageMagick color management and options](https://imagemagick.org/command-line-options/)
