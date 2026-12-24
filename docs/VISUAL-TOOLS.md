# Choosing visual tools for the current environment

These are portable recommendations for [HelixDesign](../skills/helix-design/references/tools.md) and [HelixLuma](../skills/helix-luma/references/tools.md). Choose the tool and backend at runtime from the user's deliverable, available software and target platform. Keep the session inventory out of shared project documentation and generated assets.

## Detect what can run

1. **Identify the execution layer.** Check the current OS, architecture, shell and whether execution is native, in WSL, in a container or in CI. Check where the final viewer or desktop application runs. A tool found in one layer may be unavailable in another.
2. **Check the minimum toolchain.** Confirm tool versions and the actual capabilities required by the job, such as the input codec, vector export, PSD host, browser context or GPU kernel support. Do not infer support from an executable name or Python import.
3. **Select CPU or GPU.** For stills, batches, tests and unattended sessions, establish a small CPU reference first. Use GPU when live interaction, image size or throughput requires it. Handle missing, software-only or blocked acceleration.
4. **Verify with representative work.** Run an edit or render for a representative crop using the selected backend. Check dimensions, color, alpha and the protected region, or check the intended interaction in the real browser or native app. Compare accelerated output with the CPU reference using a tolerance suited to precision and bit depth.
5. **Record the result.** State the backend used and any unverified target. Keep serial numbers, usernames, home paths and host identifiers out of deliverables. If an optional dependency is missing, prefer an available fallback or ask before installing tools or changing drivers.

## Backend routes

| Available environment | Starting route | Capability to confirm |
| --- | --- | --- |
| CPU on supported Windows, Linux, macOS or CI | Python arithmetic for procedural stills. ImageMagick, Pillow or OpenCV CPU for image processing when installed. SVG or a CPU proof for design assets. | Decoder and encoder, required color depth, memory at target resolution and output inspection. |
| Browser GPU across vendors | Canvas/SVG where sufficient, WebGL2 for GLSL preview, WebGPU/WGSL for required compute or rendering features. Use a static proof or CPU version when needed. | Request an adapter in the actual target browser, check its features and limits, and run a representative operation. Driver presence alone does not establish browser support. [WebGPU adapter selection](https://developer.mozilla.org/en-US/docs/Web/API/GPU/requestAdapter) |
| Native GPU across vendors | Rust/wgpu for portable render or compute when appropriate. Select a backend compatible with the OS and driver. | Test on the actual backend, such as Vulkan, DX12 or Metal. Check the specific feature and output readback. [wgpu](https://wgpu.rs/doc/wgpu/index.html) |
| NVIDIA | CUDA, CuPy or NPP for supported compute pipelines. Use a supported CUDA/OptiX device in Blender Cycles when needed. | Check device visibility and toolkit/library compatibility, then run an operation on the target. In WSL, use the supported Windows host driver and WSL toolkit arrangement. [CUDA on WSL](https://docs.nvidia.com/cuda/wsl-user-guide/) · [Cycles GPU rendering](https://docs.blender.org/manual/en/latest/render/cycles/gpu_rendering.html) |
| AMD | HIP/ROCm for supported devices and workloads, or a portable graphics route. Use Blender Cycles HIP only on supported combinations. | Check the matrix for the GPU, OS and runtime release. A native Linux, Windows or WSL configuration has its own requirements. [HIP](https://rocm.docs.amd.com/projects/HIP/en/latest/) · [AMD Windows HIP SDK](https://rocm.docs.amd.com/projects/install-on-windows/en/latest/reference/system-requirements.html) · [AMD WSL matrix](https://rocm.docs.amd.com/projects/radeon-ryzen/en/docs-7.1/docs/compatibility/compatibilityrad/wsl/wsl_compatibility.html) |
| Intel | Prefer browser WebGL2/WebGPU or native wgpu when available. Use oneAPI/SYCL or Level Zero for a native compute workload that calls for it, or Cycles oneAPI on supported Intel GPUs. | Confirm device and OS/driver support, then check that the actual Intel GPU executes the operation. Intel CPU support does not imply GPU support. [Intel compute runtime](https://github.com/intel/compute-runtime) · [Cycles GPU rendering](https://docs.blender.org/manual/en/latest/render/cycles/gpu_rendering.html) |

In CI, exercise the portable CPU artifacts and static package checks. Add GPU coverage only when a suitable runner exists. Keep native desktop, Photoshop and browser-specific checks pending until performed on a corresponding target.
