import { readFile, writeFile } from "node:fs/promises";
import { build } from "esbuild";

const output = "dist/evidence-timeline.js";
await build({
  entryPoints: ["evidence-timeline.mjs"],
  outfile: output,
  bundle: true,
  minify: true,
  format: "iife",
  legalComments: "linked"
});

const notice = `${output}.LEGAL.txt`;
const text = await readFile(notice, "utf8");
await writeFile(notice, text.replace(/^[ \t]+/gm, (indent) => indent.replace(/\t/g, "  ")));
