"""Frontend bundle sizes from the build output: ``python -m bench.frontend [dist]``.

"Initial" = everything ``index.html`` loads before the first render: entry script, its
static imports/modulepreloads, CSS and preloaded fonts. Run ``npm run build`` first.
"""

from __future__ import annotations

import gzip
import re
import sys
from pathlib import Path


def _gz(data: bytes) -> int:
    return len(gzip.compress(data, compresslevel=9))


def _static_imports(js: str) -> list[str]:
    # Vite emits static imports like: import{a as b}from"./vendor-xyz.js";
    return re.findall(r"""(?:^|[;\s])import(?:[^'"()]*?from)?\s*["'](\./[^"']+\.js)["']""", js)


def report(dist: Path) -> dict[str, int]:
    html = (dist / "index.html").read_text()
    refs = re.findall(r'(?:src|href)="/?(assets/[^"]+)"', html)
    initial: set[str] = set()
    queue = [r for r in refs if r.endswith((".js", ".css", ".woff2", ".woff"))]
    while queue:
        ref = queue.pop()
        if ref in initial:
            continue
        initial.add(ref)
        if ref.endswith(".js"):
            text = (dist / ref).read_text()
            queue += [f"assets/{Path(m).name}" for m in _static_imports(text)]
    sizes: dict[str, int] = {}
    for kind, ext in (("js", (".js",)), ("css", (".css",)), ("font", (".woff2", ".woff"))):
        files = [dist / r for r in initial if r.endswith(ext)]
        sizes[f"initial_{kind}"] = sum(f.stat().st_size for f in files)
        sizes[f"initial_{kind}_gzip"] = sum(_gz(f.read_bytes()) for f in files)
    assets = list((dist / "assets").iterdir())
    js = [f for f in assets if f.suffix == ".js"]
    fonts = [f for f in assets if f.suffix in (".woff", ".woff2")]
    sizes["all_js"] = sum(f.stat().st_size for f in js)
    sizes["all_js_gzip"] = sum(_gz(f.read_bytes()) for f in js)
    sizes["js_files"] = len(js)
    sizes["font_files"] = len(fonts)
    sizes["fonts"] = sum(f.stat().st_size for f in fonts)
    return sizes


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    dist = Path(args[0]) if args else Path(__file__).resolve().parents[2] / "frontend" / "dist"
    sizes = report(dist)
    kb = 1000  # same unit as the Vite build output
    for label, key in (("Initial-JS: ", "initial_js"), ("Initial-CSS:", "initial_css")):
        print(f"{label} {sizes[key] / kb:.1f} kB ({sizes[key + '_gzip'] / kb:.1f} kB gzip)")
    print(f"Initial-Fonts (preload): {sizes['initial_font'] / kb:.1f} kB")
    print(
        f"Alle JS: {sizes['all_js'] / kb:.1f} kB ({sizes['all_js_gzip'] / kb:.1f} kB gzip) "
        f"in {sizes['js_files']} Dateien"
    )
    print(f"Schriftdateien: {sizes['font_files']} ({sizes['fonts'] / kb:.1f} kB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
