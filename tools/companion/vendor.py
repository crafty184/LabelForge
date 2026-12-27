"""Stage locked readers and license notices for a completely offline MV3 build."""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = HERE.parents[1] / "extension/vendor"
MODULES = HERE / "node_modules"


def bundle():
    deps = json.loads((HERE / "package.json").read_text())["dependencies"]
    for name, version in deps.items():
        if (
            json.loads((MODULES / name / "package.json").read_text())["version"]
            != version
        ):
            raise ValueError(
                "Run npm ci --prefix tools/companion --ignore-scripts --omit=optional"
            )
    files = {
        "pdf.mjs": "pdfjs-dist/build/pdf.min.mjs",
        "pdf.worker.mjs": "pdfjs-dist/build/pdf.worker.min.mjs",
        "LICENSE-PDFJS": "pdfjs-dist/LICENSE",
        "LICENSE-ZXING-WASM": "zxing-wasm/LICENSE",
        "reader.js": "zxing-wasm/dist/iife/reader/index.js",
        "zxing_reader.wasm": "zxing-wasm/dist/reader/zxing_reader.wasm",
    }
    for f in (MODULES / "pdfjs-dist/standard_fonts").iterdir():
        if f.suffix in (".ttf", ".pfb") or f.name.startswith("LICENSE"):
            files["fonts/" + f.name] = str(f.relative_to(MODULES))
    for f in (MODULES / "pdfjs-dist/wasm").iterdir():
        if "quickjs" not in f.name.lower() and (
            f.suffix == ".wasm" or f.name.startswith("LICENSE")
        ):
            files["wasm/" + f.name] = str(f.relative_to(MODULES))
    for dest, source in files.items():
        target = TARGET / dest
        target.parent.mkdir(parents=True, exist_ok=True)
        data = (MODULES / source).read_bytes()
        if dest == "reader.js":
            # Remove upstream CDN fallback as well as overriding locateFile at runtime.
            old = b"https://fastly.jsdelivr.net/npm/zxing-wasm@3.1.9/dist/${n[1]}/${e}"
            if data.count(old) != 1:
                raise ValueError("Review new ZXing asset loader")
            data = data.replace(old, b"./vendor/zxing_reader.wasm")
        target.write_bytes(data)
    return ["vendor/" + name for name in files]


if __name__ == "__main__":
    print("Staged", len(bundle()), "offline assets")
