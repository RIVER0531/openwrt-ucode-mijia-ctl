#!/usr/bin/env python3
"""Mi Home (Xiaomi account) QR login helper for mijia-ctl.

Fetches a sid=xiaomiio QR login, waits for you to scan it with the Mi Home app,
exchanges the result for a serviceToken, and stores the resulting credentials
either locally (--output-auth) and/or directly on an OpenWrt router over SSH
(--ssh-host), without keeping a local copy in the SSH-only case.

The credentials are equivalent to a logged-in Mi Home session: keep them
private (chmod 600) and never commit them to git.

Examples:
  # Save credentials locally only
  ./mijia-qr-login.py --output-auth ./.mijia-auth.json

  # Upload straight to a router (no local copy kept)
  ./mijia-qr-login.py --ssh-host root@192.0.2.1 --run-list

  # Upload using a specific SSH key, custom remote path
  ./mijia-qr-login.py --ssh-host root@router.example --ssh-key ~/.ssh/id_router --remote-auth /root/.mijia-auth.json

  # Only fetch a fresh QR image, do not poll or save anything
  ./mijia-qr-login.py --check-only
"""

import argparse
import json
import os
import random
import shlex
import string
import subprocess
import sys
import time
from urllib.parse import urlparse

try:
    import requests
except ImportError:  # pragma: no cover
    raise SystemExit("Python module 'requests' is required: pip install requests")

QR_URL = "https://account.xiaomi.com/longPolling/loginUrl"
DEFAULT_REMOTE_AUTH = "/root/.mijia-auth.json"
DEFAULT_REMOTE_BIN = "/root/mijia-ctl"
PREFIX = "&&&START&&&"


def parse_mi(text: str) -> dict:
    if text.startswith(PREFIX):
        text = text[len(PREFIX):]
    return json.loads(text)


def rand_id(n: int) -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(random.SystemRandom().choice(alphabet) for _ in range(n))


def fetch_qr(session: requests.Session) -> dict:
    params = {
        "_qrsize": "480",
        "qs": "%3Fsid%3Dxiaomiio%26_json%3Dtrue",
        "callback": "https://sts.api.io.mi.com/sts",
        "_hasLogo": "false",
        "sid": "xiaomiio",
        "serviceParam": "",
        "_locale": "zh_CN",
        "_dc": str(int(time.time() * 1000)),
    }
    r = session.get(QR_URL, params=params, timeout=30)
    r.raise_for_status()
    data = parse_mi(r.text)
    if "lp" not in data or "loginUrl" not in data:
        raise SystemExit("QR login URL response missing lp/loginUrl")
    return data


def save_qr_png(session: requests.Session, data: dict, png_path: str) -> None:
    qr = data.get("qr")
    if qr:
        img = session.get(qr, timeout=30)
        img.raise_for_status()
        with open(png_path, "wb") as f:
            f.write(img.content)
        return
    # Fallback: render loginUrl locally if the image URL is absent.
    try:
        import qrcode
    except ImportError:
        print("loginUrl:", data["loginUrl"])
        raise SystemExit(
            "QR image URL missing and python module 'qrcode' is not installed; "
            "install it (pip install qrcode) or turn the loginUrl above into a QR code yourself"
        )
    qrcode.make(data["loginUrl"]).save(png_path)


def poll_lp(session: requests.Session, lp: str, timeout_s: float) -> dict:
    start = time.time()
    while True:
        if time.time() - start > timeout_s:
            raise SystemExit("QR login timed out before confirmation")
        try:
            r = session.get(lp, timeout=10)
        except requests.exceptions.Timeout:
            continue
        except requests.exceptions.RequestException:
            time.sleep(2)
            continue
        if r.status_code == 200:
            return parse_mi(r.text)
        time.sleep(1)


def extract_service_token(session: requests.Session, location: str) -> str:
    r = session.get(location, headers={"content-type": "application/x-www-form-urlencoded"}, timeout=30)
    if r.status_code != 200:
        raise SystemExit(f"serviceToken exchange failed: HTTP {r.status_code}")
    token = session.cookies.get("serviceToken")
    if not token:
        for c in session.cookies:
            if c.name == "serviceToken" and c.value:
                token = c.value
                break
    if not token:
        raise SystemExit("serviceToken cookie missing after location exchange")
    return token


def ssh_base(args) -> list:
    cmd = ["ssh", "-o", "ConnectTimeout=25", "-o", "BatchMode=yes"]
    if args.ssh_port:
        cmd += ["-p", str(args.ssh_port)]
    if args.ssh_key:
        cmd += ["-i", os.path.expanduser(args.ssh_key)]
    cmd.append(args.ssh_host)
    return cmd


def save_local(auth: dict, path: str) -> None:
    path = os.path.expanduser(path)
    payload = json.dumps(auth, ensure_ascii=False, indent=2).encode()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(payload)
    os.chmod(path, 0o600)
    print("saved local auth:", path, "bytes:", os.path.getsize(path))


def upload_auth(args, auth: dict) -> None:
    payload = json.dumps(auth, ensure_ascii=False, indent=2).encode()
    remote_path = shlex.quote(args.remote_auth)
    remote = f"umask 077; cat > {remote_path} && chmod 600 {remote_path} && wc -c {remote_path}"
    p = subprocess.run(ssh_base(args) + [remote], input=payload, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode != 0:
        sys.stderr.write(p.stderr.decode(errors="replace"))
        raise SystemExit("failed to upload auth to router")
    # size only, no secrets
    print("uploaded auth to", args.ssh_host + ":" + args.remote_auth, "bytes:", p.stdout.decode().strip())


def run_list(args) -> int:
    remote = shlex.quote(args.remote_bin) + " list"
    p = subprocess.run(ssh_base(args) + [remote], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    sys.stdout.write(p.stdout.decode(errors="replace"))
    if p.returncode != 0:
        sys.stderr.write(p.stderr.decode(errors="replace"))
    return p.returncode


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Mi Home QR login helper for mijia-ctl (OpenWrt).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Examples:" + __doc__.split("Examples:", 1)[1],
    )
    ap.add_argument("--ssh-host", help="router SSH target, e.g. root@192.0.2.1; uploads auth directly")
    ap.add_argument("--ssh-key", help="SSH private key for --ssh-host (default: ssh defaults/agent)")
    ap.add_argument("--ssh-port", type=int, help="SSH port for --ssh-host (default: 22)")
    ap.add_argument("--remote-auth", default=DEFAULT_REMOTE_AUTH,
                    help=f"remote auth path on the router (default: {DEFAULT_REMOTE_AUTH})")
    ap.add_argument("--remote-bin", default=DEFAULT_REMOTE_BIN,
                    help=f"remote mijia-ctl path used by --run-list (default: {DEFAULT_REMOTE_BIN})")
    ap.add_argument("--output-auth", help="save auth to this local file (chmod 600)")
    ap.add_argument("--run-list", action="store_true",
                    help="after upload, run '<remote-bin> list' on the router as a post-login test")
    ap.add_argument("--qr-path", default="mijia-qr.png", help="where to save the QR PNG (default: ./mijia-qr.png)")
    ap.add_argument("--check-only", action="store_true", help="fetch QR only; do not poll or save auth")
    ap.add_argument("--timeout", type=int, default=0, help="override poll timeout seconds")
    args = ap.parse_args()

    if not args.check_only and not args.ssh_host and not args.output_auth:
        ap.error("choose where to store credentials: --ssh-host and/or --output-auth (or use --check-only)")
    if args.run_list and not args.ssh_host:
        ap.error("--run-list requires --ssh-host")

    session = requests.Session()
    session.headers.update({
        "User-Agent": "Android-7.1.1-1.0.0-ONEPLUS A3010-136-ABCDEF APP/com.xiaomi.mihome APPV/10.5.201",
    })
    data = fetch_qr(session)
    save_qr_png(session, data, args.qr_path)
    host = urlparse(data.get("loginUrl", "")).netloc
    print("QR login endpoint: ok")
    print("loginUrl host:", host)
    print("timeout:", data.get("timeout"))
    print("png:", args.qr_path, "bytes:", os.path.getsize(args.qr_path))
    print("Scan the QR code with the Mi Home app (+ -> Scan).")
    if args.check_only:
        print("check-only: no polling, no auth saved")
        return

    timeout_s = args.timeout or float(data.get("timeout") or 300)
    print("waiting for Mi Home scan...")
    lp_data = poll_lp(session, data["lp"], timeout_s)
    for key in ("userId", "ssecurity", "location"):
        if key not in lp_data:
            raise SystemExit(f"long poll response missing {key}")
    service_token = extract_service_token(session, lp_data["location"])
    auth = {
        "userId": str(lp_data["userId"]),
        "ssecurity": lp_data["ssecurity"],
        "serviceToken": service_token,
        "cUserId": lp_data.get("cUserId", ""),
        "deviceId": rand_id(16),
        "ua": session.headers.get("User-Agent", ""),
        "sid": "xiaomiio",
    }
    if lp_data.get("passToken"):
        auth["passToken"] = lp_data["passToken"]

    rc = 0
    try:
        if args.output_auth:
            save_local(auth, args.output_auth)
        if args.ssh_host:
            upload_auth(args, auth)
            if args.run_list:
                rc = run_list(args)
    finally:
        auth.clear()
    sys.exit(rc)


if __name__ == "__main__":
    main()
