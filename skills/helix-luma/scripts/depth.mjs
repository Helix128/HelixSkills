#!/usr/bin/env node
import { writeFile } from "node:fs/promises";
import { extname } from "node:path";

const [input, output, ...extra] = process.argv.slice(2);
if (!input || !output || extra.length || extname(output).toLowerCase() !== ".png") {
  console.error("Usage: node depth.mjs INPUT_IMAGE OUTPUT.png");
  process.exit(2);
}

try {
  const { pipeline } = await import("@huggingface/transformers");
  const estimate = await pipeline("depth-estimation", "onnx-community/depth-anything-v2-small", {
    dtype: "q8",
    device: "cpu",
    revision: "4472b7362082ad9968fee890ca0f1e5aca36b93d",
  });
  try {
    const { depth } = await estimate(input);
    const png = await depth.toSharp().toColourspace("b-w").png().toBuffer();
    await writeFile(output, png, { flag: "wx" });
  } finally {
    await estimate.dispose();
  }
} catch (error) {
  console.error(`helix-luma depth: ${error.message}`);
  process.exitCode = 1;
}
