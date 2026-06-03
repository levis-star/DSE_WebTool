/*
 * Sandbox/CPU workaround.
 *
 * On some machines (including the kernel this project was built on) the native
 * Next.js SWC compiler binary crashes with SIGBUS during compilation. Next has a
 * pure-WASM SWC fallback (@next/swc-wasm-nodejs), but on "supported" platforms its
 * loader (a) never prefers WASM and (b) has a bug that turns the in-tree WASM load
 * into a network download. This script patches node_modules/next so that:
 *
 *   1. Setting NEXT_FORCE_WASM=1 makes Next load the WASM SWC bindings first.
 *   2. The in-tree WASM package is imported directly instead of being re-downloaded.
 *
 * It runs automatically via "postinstall" and is a no-op once applied, so it is safe
 * to re-run. If your machine's native SWC works fine, this changes nothing unless you
 * set NEXT_FORCE_WASM=1 (the npm scripts do).
 */
const fs = require("fs");
const path = require("path");

const target = path.join(__dirname, "..", "node_modules", "next", "dist", "build", "swc", "index.js");

if (!fs.existsSync(target)) {
  // next not installed yet (e.g. running before deps) — nothing to do.
  process.exit(0);
}

let src = fs.readFileSync(target, "utf8");
let changed = false;

// 1) Allow NEXT_FORCE_WASM to force the WASM fallback first.
const gateOld =
  "const shouldLoadWasmFallbackFirst = !disableWasmFallback && unsupportedPlatform && useWasmBinary || isWebContainer;";
const gateNew =
  "const shouldLoadWasmFallbackFirst = !disableWasmFallback && unsupportedPlatform && useWasmBinary || isWebContainer || !!process.env.NEXT_FORCE_WASM;";
if (src.includes(gateOld)) {
  src = src.replace(gateOld, gateNew);
  changed = true;
}

// 2) Import the installed WASM package directly (bare specifier) instead of via
//    pathToFileURL on a bare name, which fails and triggers a network download.
const loadOld = `            let pkgPath = pkg;
            if (importPath) {
                // the import path must be exact when not in node_modules
                pkgPath = _path.default.join(importPath, pkg, "wasm.js");
            }
            let bindings = await import((0, _url.pathToFileURL)(pkgPath).toString());`;
const loadNew = `            let bindings;
            if (importPath) {
                // the import path must be exact when not in node_modules
                const pkgPath = _path.default.join(importPath, pkg, "wasm.js");
                bindings = await import((0, _url.pathToFileURL)(pkgPath).toString());
            } else {
                // load the package installed in node_modules directly (bare specifier)
                bindings = await import(pkg);
            }`;
if (src.includes(loadOld)) {
  src = src.replace(loadOld, loadNew);
  changed = true;
}

if (changed) {
  fs.writeFileSync(target, src);
  console.log("[fix-next-swc] Patched Next SWC loader for WASM fallback.");
} else {
  console.log("[fix-next-swc] Next SWC loader already patched (or layout changed) — skipping.");
}
