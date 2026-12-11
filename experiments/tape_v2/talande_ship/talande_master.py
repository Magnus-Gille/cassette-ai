"""talande_master.py -- encode 'Den talande samlingen' (texts + Swedish TTS engine) as a tape master.

Reuses the DOOM-v3 ship machinery READ-ONLY (m10doom3_master.build_tape + the H9PC lzma
bridge), i.e. exactly the real-tape-proven r6 d2x rung (net 4910.3 bps, FB=10200), with
its own manifest/sidecar so nothing of the DOOM tape is touched.

  python3 talande_master.py --html ../../../payloads/talande/dist/talande_samlingen.html
  python3 ../doom_ship/m10doom3_decode.py talande_master.wav --manifest talande_manifest.json  # self-check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys

_HERE = pathlib.Path(__file__).resolve().parent
TAPE_V2 = _HERE.parent
sys.path.insert(0, str(TAPE_V2 / "doom_ship"))
import m10doom3_master as v3  # noqa: E402  (read-only reuse)

SECTION_NAME = "talande1_r6"
HTML_DEFAULT = TAPE_V2.parents[1] / "payloads" / "talande" / "dist" / "talande_samlingen.html"
WAV_PATH = _HERE / "talande_master.wav"
MANIFEST_PATH = _HERE / "talande_manifest.json"
SIDECAR_PATH = _HERE / f"{SECTION_NAME}.bin"


def build(html: pathlib.Path, out_wav: pathlib.Path, inband_crc: bool = True) -> dict:
    raw = html.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    packed, pm = v3.pack_doom(raw)
    assert v3.unpack_doom(packed) == raw, "H9 pack/unpack roundtrip failed"
    print(f"[talande] {html.name}: {len(raw)} B raw -> {pm['packed_len']} B packed ({pm['algo']})")
    res = v3.build_tape(
        packed, out_wav=out_wav, manifest_path=MANIFEST_PATH, sidecar_path=SIDECAR_PATH,
        payload_sidecar_rel=str(SIDECAR_PATH.relative_to(TAPE_V2)), section_name=SECTION_NAME,
        tape_id="talande1", role="talande-samlingen-text+tts", inband_crc=inband_crc,
        manifest_extra={"html_path": str(html), "html_sha256": sha},
        entry_extra={"pack": {"algo": pm["algo"], "orig_len": pm["orig_len"],
                              "packed_len": pm["packed_len"], "sha256_orig": sha,
                              "sha256_packed": hashlib.sha256(packed).hexdigest()}},
    )
    m = res["wav_minutes"]
    print(f"[talande] tape {m:.2f} min  (C90 side {v3.C90_SIDE_PHYSICAL_MIN:.0f} min: "
          f"{'OK' if m <= v3.C90_SIDE_PHYSICAL_MIN else 'OVER'}; "
          f"C60 side {v3.C60_SIDE_BUDGET_MIN:.0f} min: {'OK' if m <= v3.C60_SIDE_BUDGET_MIN else 'no'})")
    summary = {"html": str(html), "html_sha256": sha, "packed_len": pm["packed_len"],
               "wav": str(out_wav), "wav_minutes": round(m, 2), "net_bps": res["net_bps"],
               "n_codewords": res["n_codewords"], "inband_crc": inband_crc}
    (_HERE / "talande_build.json").write_text(json.dumps(summary, indent=1))
    assert m <= v3.C90_SIDE_PHYSICAL_MIN, f"{m:.2f} min exceeds a C90 side -- DO NOT PRINT"
    return summary


if __name__ == "__main__":
    import warnings
    warnings.filterwarnings("ignore")
    ap = argparse.ArgumentParser()
    ap.add_argument("--html", type=pathlib.Path, default=HTML_DEFAULT)
    ap.add_argument("--out", type=pathlib.Path, default=WAV_PATH)
    ap.add_argument("--no-inband-crc", action="store_true",
                    help="omit the self-describing per-codeword CRC (the full-DOOM real-tape pass used it)")
    a = ap.parse_args()
    build(a.html, a.out, inband_crc=not a.no_inband_crc)
