# Smooth finite-support aperture helper

`skills/helix-luma/scripts/flagship/aperture.py` is a standalone numerical helper for a future bokeh consumer. It does **not** register an operation, change Luma, or replace the version 1 golden-angle sampled recipe. Existing canonical recipes must retain that original path until T402 deliberately selects a separate aperture version.

## Public interface

- `aperture_kernel(radius)` returns a finite, odd-square, nonnegative `float64` kernel whose complete-kernel sum is 1.
- `filter_aperture(data, radius)` accepts a nonempty finite straight linear-RGBA `float32` array of shape `H x W x 4` and returns a new, same-shaped `float32` array. It never mutates the source.
- Radius is finite and in `[0, 32]` pixels. Booleans, strings, complex values, arrays used as scalar parameters, NaN, infinities, and integers that overflow conversion are rejected with `ValueError`.
- Radius zero is a bit-exact identity copy, including hidden RGB in transparent pixels.

The input/output array convention matches `flagship.common`: linear-light straight RGBA, integer raster sample centers, x increasing right, and y increasing down. No color-space conversion is performed by the aperture helper.

## Selection rationale

Three alternatives were compared on the read-only BOK-01 previous image, in addition to the existing sparse sampler:

| Candidate | Result of the investigation |
| --- | --- |
| More golden-angle samples | The supplied 64-pair probe still shows sparse pinwheel/rosette copies. Increasing count changes their density but does not make the support continuous. The implementation does not tune rotation or seeds to hide this artifact. |
| Flat circular disk | Its area coverage is simple and bounded, but density jumps from a positive value to zero at the rim. The visual probe retained a firm aperture edge. This is useful as a comparison, not a claim that real lenses have an ideal hard disk PSF. |
| Gaussian | A probe with matched continuous per-axis variance `sigma^2 = R^2 / 6`, hence component standard deviation `sigma = R / sqrt(6)`, was smooth, but a Gaussian has infinite support. The existing three-sigma truncation is another cutoff, not a finite-radius aperture, and its center-weighted appearance answers a different visual requirement. This per-axis sigma is not the radial RMS radius. |
| Quadratic radial density | Selected: it is nonnegative, center-weighted, continuous to zero at a finite rim, radially symmetric, and cheap to tabulate. Its continuous per-axis variance is `E[x^2] = E[y^2] = R^2 / 6`, while `E[r^2] = R^2 / 3` and radial RMS is `R / sqrt(3)`. It avoids discrete spiral placement altogether rather than accumulating more point samples. |

The visual read-only probe contained the source, untouched canonical 64-pair output, an area-integrated flat disk, the matched-variance Gaussian, and the selected aperture. The quadratic aperture produced continuous highlight bodies and lines rather than repeated rosettes. This observation is limited to that probe; it is not a universal quality or physical-accuracy claim.

## Exact discrete construction

For `R > 0`, define the continuous radial density in pixel units:

```text
q_R(x, y) = max(1 - (x*x + y*y) / (R*R), 0)
```

This is the two-dimensional Epanechnikov (quadratic) radial profile. Its nominal continuous support is `x*x + y*y <= R*R`, and its analytic integral over the plane is `Z = pi*R*R/2`. The implementation integrates over raster cells instead of assuming that point samples represent area.

The continuous normalization and radial second moment are

```text
Z   = integral(q_R(x,y) dA)           = pi*R^2/2
I_r = integral((x^2+y^2)*q_R(x,y) dA) = pi*R^4/6.
```

Therefore `E[r^2] = I_r/Z = R^2/3`. Isotropy gives the distinct component quantity `E[x^2] = E[y^2] = E[r^2]/2 = R^2/6`. A two-component Gaussian with matching per-axis variance has `sigma_R_axis = R/sqrt(6)`; the radial RMS of the quadratic profile is separately `sqrt(E[r^2]) = R/sqrt(3)`. Neither quantity is `R/sqrt(12)`, and per-axis sigma must not be conflated with radial RMS.

For the discrete area kernel, integration over a centered unit cell adds that cell's component variance. A uniform unit square has variance `1/12` on each axis, so the centered pixel-area moment targets are approximately

```text
Sum(K*x^2) = Sum(K*y^2) ~= R^2/6 + 1/12
Sum(K*(x^2+y^2))       ~= R^2/3 + 1/6.
```

These are effective discrete pixel-area targets, not altered continuous moments or a new claim about camera optics. Curved-rim Gauss-Legendre integration leaves a radius-dependent approximation. On the recorded kernel, radius 10 gives `Sum(K*x^2) = 16.74923138780062` versus the centered-cell target `16.75`; radius 2 gives `0.7452708779156766` versus `0.75`. The respective absolute errors are about `0.0007686122` and `0.0047291221`. Regression tolerances `0.001` at radius 10 and `0.005` at radius 2 allow this documented quadrature error without changing the exact RGBA, normalization, or impulse tolerances.

For integer offsets `(dx, dy)`, pixel area is the unit square

```text
[dx - 1/2, dx + 1/2] x [dy - 1/2, dy + 1/2].
```

These are **area-cell coordinates around integer sample centers**, not corner-centered samples. Set `e = ceil(R)` and enumerate `dx, dy` in `[-e, e]`. Cell mass is approximated by a fixed 48-point Gauss-Legendre tensor product:

```text
A[dy, dx] = 1/4 * sum(a=1..48, b=1..48,
    g[a] * g[b] * q_R(dx + u[a]/2, dy + u[b]/2)).
```

`u` and `g` are NumPy's deterministic Gauss-Legendre nodes and weights on `[-1,1]`; `1/4` is the unit-cell Jacobian. Fully interior quadratic cells are integrated exactly. Curved-rim cells are deterministic approximations, not exact circle/square intersections. The complete kernel is normalized once:

```text
K = A / sum(A).
```

There is no per-output-pixel kernel normalization. Zero-mass cells are skipped by the filter.

### Unresolved tiny radii

Fixed quadrature can miss every point when a positive radius is far below one pixel. If all `A` are zero, `aperture_kernel` returns the `1 x 1` identity kernel rather than dividing by zero, generating NaN, or attempting unstable subpixel normalization. This is an explicit unresolved-subpixel fallback, not area accuracy or a second identity guarantee. Radius zero alone is guaranteed to bypass arithmetic bit-exactly.

## RGBA convolution and boundaries

For valid source `(y,x)`, let premultiplication be `M(P) = (a*R, a*G, a*B, a)`. Outside the source, `M(P) = (0,0,0,0)` with the corresponding global kernel weight still present. The filter computes in `float64`:

```text
F(y,x) = sum(dy,dx, K[dy,dx] * M(source[y-dy, x-dx])).
```

The output alpha is `F.a`. Where `F.a > 0`, straight RGB is `F.rgb / F.a`; where alpha is zero, RGB is exactly zero. Final RGB and alpha are clipped to `[0,1]` and emitted as `float32`. Thus hidden RGB at source alpha zero cannot leak into visible pixels, and source RGB zero with nonzero alpha cannot create a color fringe. The impulse energy and alpha coverage therefore follow the fixed kernel, including deliberate transparent-edge loss.

An opaque flat interior stays flat. At an image or alpha boundary, alpha and RGB premultiplied coverage may decrease; they are not renormalized using local output alpha. Protected-mask pixels are not special-cased here: masks remain the compositor's responsibility.

## Resource bounds and local measurements

For `R > 0`, kernel geometry has at most `(2*ceil(R)+1)^2 <= 4225` cells at radius 32. Fixed 48-by-48 quadrature bounds setup work per cell. At radius 32, 3357 cells have nonzero weight on the recorded runtime; zero-weight cells cost no image accumulation.

For image size `N = H*W` and `T` nonzero weights, filtering is `O(N*T)` time. Output rows are processed in tiles of at most 64. Float64 premultiplied source, float32 output, the kernel, one padded tile, and one tile accumulator are retained. Tile storage is `O((64 + 2R) * (W + 2R) * 4)`; full-array storage is `O(H*W*4 + R^2)`. Radius is capped, and no image-dependent subdivision, history, recursion, temporary image files, or secondary output files exist.

Recorded locally with CPU Python 3.14.10 and NumPy 2.6.0 (three warm repetitions after related probes; elapsed times are observations, not latency guarantees):

| Input | Radius | Nonzero taps | Three repetitions |
| --- | ---: | ---: | --- |
| 161 x 161 float32 RGBA | 10 | 357 | 0.0366 s, 0.0377 s, 0.0360 s |
| 64 x 64 float32 RGBA, including setup each call | 32 | 3357 | 0.0852 s, 0.0857 s, 0.0872 s |

Dense quadratic cost grows with aperture area; a large radius is not promised to be interactive on a multi-megapixel image. Memory-bandwidth and vectorized-allocation costs dominate. Tiling caps temporary rows, not the mathematical tap count.

## Honest limits and compatibility

- This is a rasterized radial image filter, not a measured camera/lens PSF, inferred optics model, depth simulation, occlusion solution, or disocclusion method.
- Finite support and continuous radial density do not make sampling alias-free. Curved-rim quadrature error, pixel-grid anisotropy at small radii, and boundary clipping remain possible. The profile is value-continuous at the rim but is not claimed to have a continuous derivative there.
- The tiny-radius fallback cannot recover true subpixel coverage. Large-radius CPU cost remains substantial.
- No registry, effect, catalog, recipe, fixture, or CLI selection is included in this slice. T402 owns that integration and its three fixtures. Keeping this module independent preserves the canonical sparse version 1 recipe and avoids silently changing old outputs.
- Tests use independent scalar RGBA and midpoint-area references, analytic cell-mass ratios, opaque/semitransparent impulses, energy, coordinate/shape, transparent hidden-RGB, exact-identity, input-validation, read-only source, runtime dtype, and repeatability checks. They make no GPU, external-service, or exact-camera claims.
