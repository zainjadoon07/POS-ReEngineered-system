"""Pull every ```mermaid block out of docs/*.md and render it to a PNG.

    python docs/diagrams/render.py <path to mmdc> [<puppeteer config json>]

The optional puppeteer config can point mmdc at an installed Chrome, e.g.
{"executablePath": "C:/Program Files/Google/Chrome/Application/chrome.exe"}

The PNGs are used in the Word report and the slides. mmdc is the
mermaid-cli tool (npm package @mermaid-js/mermaid-cli).
"""
import re
import subprocess
import sys
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent
BLOCK = re.compile(r"```mermaid\n(.*?)```", re.S)


def main():
    mmdc = sys.argv[1]
    config = sys.argv[2] if len(sys.argv) > 2 else None
    for md in sorted(DOCS.glob("0*.md")):
        for i, match in enumerate(BLOCK.finditer(md.read_text(encoding="utf-8")), start=1):
            name = f"{md.stem}-{i}"
            src = OUT / f"{name}.mmd"
            src.write_text(match.group(1), encoding="utf-8")
            cmd = [mmdc, "-i", str(src), "-o", str(OUT / f"{name}.png"), "-b", "white", "-s", "2", "-w", "1400"]
            if config:
                cmd += ["-p", config]
            subprocess.run(cmd, check=True)
            src.unlink()
            print("rendered", name)


if __name__ == "__main__":
    main()
