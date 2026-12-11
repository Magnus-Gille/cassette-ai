#!/usr/bin/env python3
"""Build 'Den talande samlingen': Swedish texts + Swedish TTS engine as ONE self-contained HTML.

The tape carries only the texts and the engine (no pre-rendered audio). At playback the
player speaks each sentence with eSpeak-ng (WASM, Swedish-only data) and turns it into
"speaking piano" frames (as in synth's `fm1 speak`) for a browser sine bank or an FM-1 over
Web MIDI. Engine source: Magnus-Gille/synth speech/tape/live/build.sh, which writes
_work/espeak_sv.js (~300 KB xz; eSpeak-ng GPL-3.0+, its source must ship with the tape).

  python3 build_talande_samling.py --engine ../../../synth/speech/tape/live/_work/espeak_sv.js \
      --corpus ../built/corpus_lagerlof/corpus_lagerlof.txt.xz          # [SV] works by default

Output: dist/talande_samlingen.html + a size/tape-time report (budget: one C90 side).

Re-skin a previous build with the current player_template.html (e.g. after a player fix), keeping
its exact engine and texts -- no corpus or synth checkout needed:

  python3 build_talande_samling.py --reuse old/talande_samlingen.html
"""
from __future__ import annotations

import argparse
import base64
import json
import lzma
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
NET_BPS = 4910                       # real-tape-proven d2x mono rung (m10doom3)
C90_SIDE_BYTES = 1_657_125           # 45 min @ 4910 bps
ENGINE_BUDGET_XZ = 330_000           # engine + player, same gate as synth build.sh

# DX7 single-voice SysEx of synth/src/fm1/voices/sine_vel.json (pure sine, vel sens 7), channel 1.
SINE_VEL_SYX = HERE / "sine_vel.syx"

SEC_RE = re.compile(r"\n\n===== (.+?) =====\n\n")


def read_corpus(path: pathlib.Path) -> list[tuple[str, str]]:
    """cassette-ai corpus format (payloads/built/_build_new_corpora.py::assemble) -> [(label, text)]."""
    raw = path.read_bytes()
    if path.suffix == ".xz":
        raw = lzma.decompress(raw)
    s = raw.decode("utf-8")
    if not s.startswith("CASSETTE-AI-CORPUS"):
        sys.exit(f"{path}: not a cassette-ai corpus file")
    s = s.split("\n===== TEXTS =====\n", 1)[1]
    parts = SEC_RE.split(s)
    return [(parts[i], parts[i + 1]) for i in range(1, len(parts) - 1, 2)]


def paragraphs(text: str) -> list[str]:
    out = []
    for b in re.split(r"\n\s*\n+", text):
        t = re.sub(r"\s+", " ", b).strip()
        if len(t) >= 2:
            out.append(t)
    return out


def book_from_label(label: str, text: str) -> dict:
    # "[SV] Gösta Berlings saga (1891)  ·  Selma Lagerlöf  ·  Project Runeberg /berling/"
    bits = [b.strip() for b in label.split("·")]
    title = re.sub(r"^\[\w\w\]\s*", "", bits[0])
    author = bits[1] if len(bits) > 2 else ""
    return {"title": title, "author": author, "source": bits[-1], "paras": paragraphs(text)}


def xz(b: bytes) -> int:
    return len(lzma.compress(b, preset=9 | lzma.PRESET_EXTREME))


LIB_OPEN = '<script id="library" type="application/json">'
ENGINE_OPEN = "</script>\n<script>"
ENGINE_CLOSE = '</script>\n<script>\n"use strict";'


def split_build(html: str) -> tuple[dict, str]:
    """A previous build -> (library dict, engine JS), via the template's fixed script tags."""
    i = html.index(LIB_OPEN) + len(LIB_OPEN)
    j = html.index(ENGINE_OPEN, i)
    k = html.index(ENGINE_CLOSE, j)
    return json.loads(html[i:j]), html[j + len(ENGINE_OPEN):k]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--engine", type=pathlib.Path, help="espeak_sv.js from synth live/build.sh")
    ap.add_argument("--reuse", type=pathlib.Path,
                    help="previous build HTML: reuse its engine (unless --engine) and its books (prepended)")
    ap.add_argument("--corpus", type=pathlib.Path, action="append",
                    help="cassette-ai corpus .txt/.txt.xz (repeatable)")
    ap.add_argument("--text", type=pathlib.Path, action="append",
                    help="plain UTF-8 text file, one work per file; first line = title (repeatable)")
    ap.add_argument("--lang", default="SV", help="keep corpus sections tagged [LANG] (default SV; '' = all)")
    ap.add_argument("--works", action="append", default=[],
                    help="keep only corpus works whose title contains this (case-insensitive; repeatable; "
                         "the books are ordered as the --works are given)")
    ap.add_argument("--title", default="Den talande samlingen")
    ap.add_argument("--out", type=pathlib.Path, default=HERE / "dist" / "talande_samlingen.html")
    a = ap.parse_args()

    books, engine_js = [], None
    if a.reuse:
        prev_lib, engine_js = split_build(a.reuse.read_text(encoding="utf-8"))
        books = list(prev_lib["books"])
    if a.engine:
        engine_js = a.engine.read_text(encoding="utf-8")
    if engine_js is None:
        sys.exit("give --engine (or --reuse a previous build)")
    for c in a.corpus or []:
        for label, text in read_corpus(c):
            if a.lang and not label.startswith(f"[{a.lang}]"):
                continue
            books.append(book_from_label(label, text))
    if a.works:
        picked = []
        for w in a.works:
            hits = [b for b in books if w.casefold() in b["title"].casefold()]
            if len(hits) != 1:
                sys.exit(f"--works {w!r} matches {len(hits)} corpus works: {[b['title'] for b in hits]}")
            picked.append(hits[0])
        books = picked
    for t in a.text or []:
        lines = t.read_text(encoding="utf-8").split("\n", 1)
        books.append({"title": lines[0].strip(), "author": "", "source": t.name,
                      "paras": paragraphs(lines[1] if len(lines) > 1 else "")})
    if not books:
        sys.exit("no works selected (give --corpus and/or --text)")

    lib = {"title": a.title, "books": books}
    lib_json = json.dumps(lib, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    tpl = (HERE / "player_template.html").read_text(encoding="utf-8")
    syx = base64.b64encode(SINE_VEL_SYX.read_bytes()).decode()
    html = (tpl.replace("Den talande samlingen", a.title)
               .replace("__SYX_B64__", syx)
               .replace("__ESPEAK_JS__", engine_js))
    engine_xz = xz(html.replace("__LIBRARY_JSON__", '{"books":[]}').encode())
    html = html.replace("__LIBRARY_JSON__", lib_json)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(html, encoding="utf-8")

    total = xz(html.encode())
    mins = total * 8 / NET_BPS / 60
    rep = {
        "out": str(a.out), "works": [{"title": b["title"], "paras": len(b["paras"]),
                                      "chars": sum(map(len, b["paras"]))} for b in books],
        "raw_bytes": len(html.encode()), "xz_bytes": total, "engine_player_xz_bytes": engine_xz,
        "text_xz_bytes_alone": xz(lib_json.encode()), "tape_min_at_4910": round(mins, 1),
        "c90_side_budget_bytes": C90_SIDE_BYTES, "fits_one_c90_side": total <= C90_SIDE_BYTES,
    }
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    a.out.with_suffix(".report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1))
    if engine_xz > ENGINE_BUDGET_XZ:
        sys.exit(f"engine+player {engine_xz} B xz exceeds {ENGINE_BUDGET_XZ}")


if __name__ == "__main__":
    main()
