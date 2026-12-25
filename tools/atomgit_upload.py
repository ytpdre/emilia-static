#!/usr/bin/env python3
"""把目录内文件上传到 AtomGit Release（v5 API）。token 只从环境变量 ATOMGIT_TOKEN 读取。

用法:
  ATOMGIT_TOKEN=xxx python3 tools/atomgit_upload.py \
      --repo aztcd/motion --tag emilia-static --dir site/packs \
      [--name "emilia-static" --notes "..."] [--skip-existing]

行为:
  - release 不存在则创建；
  - 同名且字节数一致的附件跳过；同名不同大小先删除旧附件再传；
  - 每个文件用 upload_url 返回的预签名 URL + headers 通过 curl PUT 上传；
  - 上传后回读 assets 校验字节数。
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request

API = "https://atomgit.com/api/v5/repos"


def token():
    t = os.environ.get("ATOMGIT_TOKEN", "").strip()
    if not t:
        print("[err] ATOMGIT_TOKEN 未设置", file=sys.stderr)
        sys.exit(2)
    return t


def api(method, url, tok, data=None, timeout=120):
    hdr = {"PRIVATE-TOKEN": tok, "User-Agent": "marvis-atomgit-upload"}
    if data is not None:
        hdr["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=hdr, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def ensure_release(repo, tag, tok, name, notes, target):
    base = "%s/%s" % (API, repo)
    st, body = api("GET", "%s/releases/tags/%s" % (base, tag), tok)
    if st == 200:
        print("[release] 已存在 tag=%s" % tag)
        return
    payload = {
        "tag_name": tag,
        "name": name or tag,
        "body": notes or tag,
        "target_commitish": target or "main",
    }
    st, body = api("POST", "%s/releases" % base, tok, json.dumps(payload).encode())
    print("[release] create tag=%s -> HTTP %s" % (tag, st))
    if st not in (200, 201):
        print(body[:400], file=sys.stderr)
        sys.exit(3)


def list_assets(repo, tag, tok):
    st, body = api("GET", "%s/%s/releases/tags/%s" % (API, repo, tag), tok)
    if st != 200:
        return {}
    rel = json.loads(body)
    out = {}
    for a in rel.get("assets") or []:
        out[a.get("name")] = a
    return out


def delete_asset(repo, tag, tok, asset_id):
    for url in (
        "%s/%s/releases/%s/attach_files/%s" % (API, repo, tag, asset_id),
        "%s/%s/releases/assets/%s" % (API, repo, asset_id),
    ):
        st, _ = api("DELETE", url, tok)
        if st in (200, 204):
            return True
    return False


def upload(path, repo, tag, tok):
    name = os.path.basename(path)
    size = os.path.getsize(path)
    q = urllib.parse.quote(name)
    st, body = api(
        "GET", "%s/%s/releases/%s/upload_url?file_name=%s" % (API, repo, tag, q), tok
    )
    if st != 200:
        raise RuntimeError("upload_url HTTP %d %s" % (st, body[:200]))
    info = json.loads(body)
    url = info["url"]
    with tempfile.NamedTemporaryFile(delete=False) as fh:
        respf = fh.name
    cmd = ["curl", "-sS", "-X", "PUT", "--data-binary", "@" + path,
           "-H", "Expect:", "-o", respf, "-w", "%{http_code}", "--max-time", "1800"]
    for k, v in (info.get("headers") or {}).items():
        cmd += ["-H", "%s: %s" % (k, v)]
    cmd.append(url)
    out = subprocess.run(cmd, capture_output=True, text=True)
    code = (out.stdout or "").strip()
    resp = ""
    try:
        resp = open(respf, "r", errors="replace").read()[:160]
    except OSError:
        pass
    finally:
        try:
            os.unlink(respf)
        except OSError:
            pass
    ok = code == "200" and "success" in resp.lower()
    print("[put] %-24s %10d bytes -> HTTP %s" % (name, size, code))
    if not ok:
        raise RuntimeError("上传失败 %s: HTTP %s resp=%r stderr=%s" % (name, code, resp, (out.stderr or "")[:160]))
    return size


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default="aztcd/motion")
    ap.add_argument("--tag", required=True)
    ap.add_argument("--dir", required=True)
    ap.add_argument("--name", default="")
    ap.add_argument("--notes", default="")
    ap.add_argument("--target", default="")
    ap.add_argument("--only", default="", help="逗号分隔的文件名白名单")
    a = ap.parse_args()
    tok = token()

    ensure_release(a.repo, a.tag, tok, a.name, a.notes, a.target)
    files = []
    for root, _, fs in os.walk(a.dir):
        for f in sorted(fs):
            files.append(os.path.join(root, f))
    if a.only:
        keep = {x.strip() for x in a.only.split(",") if x.strip()}
        files = [p for p in files if os.path.basename(p) in keep]
    files.sort()
    if not files:
        print("[warn] 目录为空: %s" % a.dir)
        return 0

    assets = list_assets(a.repo, a.tag, tok)
    failed = []
    for p in files:
        name = os.path.basename(p)
        size = os.path.getsize(p)
        cur = assets.get(name)
        if cur and int(cur.get("size") or 0) == size:
            print("[skip] %-24s 远端已存在同尺寸 %d" % (name, size))
            continue
        if cur:
            print("[dup ] %s 远端尺寸 %s != 本地 %d，先删除" % (name, cur.get("size"), size))
            delete_asset(a.repo, a.tag, tok, cur.get("id"))
        try:
            upload(p, a.repo, a.tag, tok)
        except Exception as e:  # noqa: BLE001
            print("[fail] %s: %s" % (name, e), file=sys.stderr)
            failed.append(name)

    assets = list_assets(a.repo, a.tag, tok)
    print("--- 远端校验 ---")
    bad = 0
    for p in files:
        name = os.path.basename(p)
        size = os.path.getsize(p)
        cur = assets.get(name)
        rs = int((cur or {}).get("size") or -1)
        flag = "OK" if rs == size else "MISMATCH"
        if rs != size:
            bad += 1
        print("  %-24s local=%10d remote=%10d %s" % (name, size, rs, flag))
    if failed or bad:
        print("[err] 失败 %d 个，尺寸不一致 %d 个" % (len(failed), bad), file=sys.stderr)
        return 1
    print("[ok] 全部 %d 个文件已就位 tag=%s" % (len(files), a.tag))
    return 0


if __name__ == "__main__":
    sys.exit(main())
