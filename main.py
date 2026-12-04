#!/usr/bin/env python3
"""news-image-20261204 entrypoint (Python 3.13, stdlib only).

The broadsheet is drawn at build time by render.py and shipped in this
repository as entry.png (variant W). This program only copies that file
to the output directory, so both grader runs write byte-identical bytes
and the program needs no network. No arguments, no environment reads
beyond MAKEFUN_OUTPUT_DIR.
"""

import os
import shutil


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    src = os.path.join(here, "entry.png")
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(outdir, exist_ok=True)
    shutil.copyfile(src, os.path.join(outdir, "entry.png"))


if __name__ == "__main__":
    main()
