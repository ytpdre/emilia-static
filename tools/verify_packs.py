#!/usr/bin/env python3
"""校验站点分包：每个 tar.gz 能解包、条目数与清单一致、GLB 魔数正确。"""
import gzip
import io
import json
import sys
import tarfile
from pathlib import Path


def main() -> int:
    site = Path(sys.argv[1] if len(sys.argv) > 1 else "site")
    meta = json.loads((site / "groups.json").read_text(encoding="utf-8"))
    total = 0
    failures = []
    for p in meta["packs"]:
        data = (site / p["file"]).read_bytes()
        raw = gzip.decompress(data)
        tf = tarfile.open(fileobj=io.BytesIO(raw))
        members = [m for m in tf.getmembers() if m.isfile()]
        names = {m.name for m in members}
        bad = 0
        for m in members:
            head = tf.extractfile(m).read(4)
            if head != b"glTF":
                bad += 1
        missing = [it["path"] for it in p["items"] if it["path"] not in names]
        status = "OK" if (not bad and not missing and len(members) == p["count"]) else "FAIL"
        if status == "FAIL":
            failures.append(p["id"])
        print(
            f"[verify] {p['id']} {status} entries={len(members)} declared={p['count']} "
            f"glb={len(members) - bad} badMagic={bad} missing={len(missing)}",
            flush=True,
        )
        total += len(members)
    print(f"[verify] packs={len(meta['packs'])} entries={total} declaredTotal={meta['count']}", flush=True)
    if failures or total != meta["count"]:
        print(f"[verify] FAILED packs={failures}", flush=True)
        return 1
    print("[verify] ALL OK", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
