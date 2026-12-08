// Optional local benchmark. The boundary auditor runs without Tesseract.js.
const fs = require("node:fs");
const path = require("node:path");

async function main() {
  const [images, output, npmPrefix] = process.argv.slice(2);
  if (!images || !output || !npmPrefix) {
    throw new Error("Usage: node experiments/ayah_boundary_ocr.cjs <clips> <output> <npm-prefix>");
  }
  const {createWorker, OEM, PSM} = require(path.resolve(npmPrefix, "node_modules/tesseract.js"));
  const version = require(path.resolve(npmPrefix, "node_modules/tesseract.js/package.json")).version;
  const files = fs.readdirSync(images).filter(name => /^\d{3}-[01]-(gray|threshold|contrast)\.png$/.test(name)).sort();
  if (!files.length) throw new Error("No prepared OCR clips");
  const worker = await createWorker("ara", OEM.LSTM_ONLY, {cachePath: path.resolve(npmPrefix)});
  const results = {};
  const start = performance.now();
  try {
    for (const mode of [PSM.SINGLE_LINE, PSM.RAW_LINE]) {
      await worker.setParameters({tessedit_pageseg_mode: mode, user_defined_dpi: "300"});
      for (const name of files) {
        const {data} = await worker.recognize(path.join(images, name));
        (results[name] ??= {})[mode] = {text: data.text.trim(), confidence: data.confidence};
      }
    }
    fs.writeFileSync(output, JSON.stringify({
      engine: `tesseract.js@${version}`, language: "ara", seconds: (performance.now() - start) / 1000, results,
    }, null, 2) + "\n");
  } finally {
    await worker.terminate();
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
