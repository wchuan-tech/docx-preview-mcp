import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import * as esbuild from "esbuild";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const staticDir = path.resolve(__dirname, "../src/docx_preview/static");
const templatePath = path.resolve(__dirname, "src/template.html");
const entryPath = path.resolve(__dirname, "src/app.js");
const outPath = path.resolve(staticDir, "app_viewer.html");

function escapeInlineScript(code) {
  return code.replace(/<\/script>/gi, "<\\/script>");
}

async function build() {
  const result = await esbuild.build({
    entryPoints: [entryPath],
    bundle: true,
    minify: true,
    format: "iife",
    target: ["es2020"],
    write: false,
    legalComments: "none",
  });

  const appBundle = result.outputFiles[0].text;
  const jszipCode = fs.readFileSync(path.join(staticDir, "jszip.min.js"), "utf8");
  const docxPreviewCode = fs.readFileSync(path.join(staticDir, "docx-preview.min.js"), "utf8");
  const template = fs.readFileSync(templatePath, "utf8");

  const html = template
    .replace("/*__JSZIP_INLINE__*/", () => escapeInlineScript(jszipCode))
    .replace("/*__DOCX_PREVIEW_INLINE__*/", () => escapeInlineScript(docxPreviewCode))
    .replace("/*__APP_BUNDLE_INLINE__*/", () => escapeInlineScript(appBundle));

  fs.writeFileSync(outPath, html, "utf8");
  const sizeKb = (Buffer.byteLength(html, "utf8") / 1024).toFixed(1);
  console.log(`Built ${outPath} (${sizeKb} KB)`);
}

build().catch((err) => {
  console.error(err);
  process.exit(1);
});
