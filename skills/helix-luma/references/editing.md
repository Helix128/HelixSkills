# Masked image editing

Start with the visual boundary. Use the [connected-color wand or optional GrabCut selection](local.md#selection-masks) when color and edge information can help build the region. Combine a selection with a vector mask to constrain it and inspect the actual edge. A path follows a product edge. A luminance mask follows tonal detail. A combination can keep a bright reflection inside a product while protecting an equally bright background. Use the simplest geometry that describes the boundary at delivery size. Save Bézier paths as SVG or native document paths. Record their coordinate system, including any EXIF rotation, crop or scaling that precedes masking.

For a raster effect, render the mask at target dimensions. White applies the effect, black preserves the source, gray gives partial coverage. Use antialiasing for curved geometry and choose feather based on the edge in the image. Feathering for a hard object edge and for a defocused background may differ. For spatial filters, decide whether surrounding pixels are permitted to influence the result near the boundary. If not, handle the filter's sampling at the edge before compositing.

For opaque images the conceptual blend is `original * (1 - mask) + filtered * mask`. For transparent images, explicitly preserve or change alpha as the brief requires and check premultiplication and hidden RGB at the edges. Work in a documented color space. For profile-sensitive work, convert through a color-managed pipeline and verify the tagged export, rather than stripping or merely relabeling the profile.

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
