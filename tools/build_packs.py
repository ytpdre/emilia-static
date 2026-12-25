#!/usr/bin/env python3
"""把已解压的 GLB 树打包成分组 tar.gz，供前端按需解包；并生成 groups.json。

用法: build_packs.py --src <glb_root> --out <site_dir> --pack-mb 120 --title XXX
"""
import argparse
import json
import os
import subprocess
import sys
import tarfile


def collect(src):
    files = []
    for root, _, fs in os.walk(src):
        for f in fs:
            if f.lower().endswith(".glb"):
                p = os.path.join(root, f)
                rel = os.path.relpath(p, src).replace(os.sep, "/")
                files.append((rel, os.path.getsize(p)))
    files.sort()
    return files


def group_key(rel):
    parts = rel.split("/")
    if len(parts) >= 3:
        return "/".join(parts[:3])
    if len(parts) == 2:
        return rel
    return parts[0]


def pack(files, max_bytes):
    """按 group 聚合，再按 max_bytes 切成多个包。"""
    by_group = {}
    for rel, size in files:
        by_group.setdefault(group_key(rel), []).append((rel, size))

    units = []
    for g, items in sorted(by_group.items()):
        chunk, cur = [], 0
        for rel, size in items:
            if chunk and cur + size > max_bytes:
                units.append((g, chunk))
                chunk, cur = [], 0
            chunk.append((rel, size))
            cur += size
        if chunk:
            units.append((g, chunk))

    packs, cur, cur_bytes = [], [], 0
    for g, chunk in units:
        csize = sum(s for _, s in chunk)
        if cur and cur_bytes + csize > max_bytes:
            packs.append(cur)
            cur, cur_bytes = [], 0
        cur.append((g, chunk))
        cur_bytes += csize
    if cur:
        packs.append(cur)
    return packs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--pack-mb", type=int, default=120)
    ap.add_argument("--title", default="StaticMesh Browser")
    ap.add_argument("--release-url", default="")
    ap.add_argument("--mirror-repo", default="ytpdre/emilia-static")
    ap.add_argument("--pack-tag", default="")
    ap.add_argument("--atomgit-repo", default="aztcd/motion")
    ap.add_argument("--atomgit-tag", default="")
    ap.add_argument("--max-site-mb", type=int, default=950)
    ap.add_argument("--plain-tar-dir", default="")
    a = ap.parse_args()

    files = collect(a.src)
    if not files:
        print("no glb found", file=sys.stderr)
        return 2
    total_bytes = sum(s for _, s in files)
    packs = pack(files, a.pack_mb * 1024 * 1024)

    pdir = os.path.join(a.out, "packs")
    os.makedirs(pdir, exist_ok=True)
    meta_packs = []
    for i, pk in enumerate(packs):
        pid = "p%02d" % i
        names = [rel for _, chunk in pk for rel, _ in chunk]
        lst = os.path.join(a.out, "_list.txt")
        with open(lst, "w", encoding="utf-8") as fh:
            fh.write("\n".join(names) + "\n")
        out_tar = os.path.join(pdir, pid + ".tar.gz")
        subprocess.run(
            ["tar", "-czf", out_tar, "-C", a.src, "-T", lst], check=True
        )
        tar_name = ""
        offs = {}
        if a.plain_tar_dir:
            os.makedirs(a.plain_tar_dir, exist_ok=True)
            plain = os.path.join(a.plain_tar_dir, pid + ".tar")
            subprocess.run(
                ["tar", "-cf", plain, "-C", a.src, "-T", lst], check=True
            )
            tar_name = pid + ".tar"
            with tarfile.open(plain, "r:") as tf:
                for m in tf:
                    if m.isfile():
                        offs[m.name] = (m.offset_data, m.size)
        os.remove(lst)
        raw = sum(s for _, chunk in pk for _, s in chunk)
        items = []
        for _, chunk in pk:
            for rel, s in chunk:
                it = {"path": rel, "title": os.path.basename(rel)[:-4], "bytes": s}
                if rel in offs:
                    it["off"] = offs[rel][0]
                    it["tarLen"] = offs[rel][1]
                items.append(it)
        meta_packs.append(
            {
                "id": pid,
                "file": "packs/%s.tar.gz" % pid,
                "tarName": tar_name,
                "bytes": raw,
                "packedBytes": os.path.getsize(out_tar),
                "count": len(names),
                "groups": sorted({g for g, _ in pk}),
                "items": items,
            }
        )

    site_bytes = total_bytes
    meta = {
        "title": a.title,
        "count": len(files),
        "totalBytes": total_bytes,
        "packCount": len(meta_packs),
        "releaseUrl": a.release_url,
        "fullTag": a.release_url.rsplit("/", 1)[-1] if a.release_url else "",
        "mirror": {
            "gh": a.mirror_repo,
            "packTag": a.pack_tag,
            "atomgitRepo": a.atomgit_repo,
            "atomgitTag": a.atomgit_tag,
            "atomgitBase": (
                "https://atomgit.com/%s/releases/download/%s/"
                % (a.atomgit_repo, a.atomgit_tag)
                if a.atomgit_tag
                else ""
            ),
        },
        "packs": meta_packs,
    }
    with open(os.path.join(a.out, "groups.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, ensure_ascii=False, separators=(",", ":"))

    packed = sum(p["packedBytes"] for p in meta_packs)
    print(
        "[packs] files=%d packs=%d rawMB=%.1f packedMB=%.1f"
        % (len(files), len(meta_packs), total_bytes / 1048576, packed / 1048576)
    )
    for p in meta_packs:
        print(
            "  %s count=%4d rawMB=%6.1f gzMB=%6.1f groups=%s"
            % (
                p["id"],
                p["count"],
                p["bytes"] / 1048576,
                p["packedBytes"] / 1048576,
                ",".join(p["groups"])[:70],
            )
        )
    if packed / 1048576 > a.max_site_mb:
        print("[warn] packed size exceeds %dMB" % a.max_site_mb, file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
