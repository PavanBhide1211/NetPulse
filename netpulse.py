#!/usr/bin/env python3
"""
NetPulse - measure the quality of your internet connection.

Pure-stdlib (no pip install needed). Works on Windows, macOS, and Linux.

Quick start:
    python netpulse.py                # one-shot, pretty output
    python netpulse.py --json         # machine-readable
    python netpulse.py --csv          # one CSV row
    python netpulse.py --watch 60     # every 60s forever
    python netpulse.py --append log.csv --watch 300

See NETPULSE_GUIDE.md for the full reference.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import platform
import re
import socket
import ssl
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any

# --------------------------------------------------------------------------- #
# Constants
# --------------------------------------------------------------------------- #

DEFAULT_PING_TARGETS = ["1.1.1.1", "8.8.8.8", "9.9.9.9"]
DEFAULT_DNS_DOMAINS = ["google.com", "github.com", "cloudflare.com", "wikipedia.org"]
DEFAULT_HTTP_TARGETS = [
    "https://www.google.com/generate_204",
    "https://www.cloudflare.com/cdn-cgi/trace",
    "https://github.com",
]

CF_DOWN_URL = "https://speed.cloudflare.com/__down?bytes={bytes}"
CF_UP_URL = "https://speed.cloudflare.com/__up"
CF_TRACE_URL = "https://www.cloudflare.com/cdn-cgi/trace"

IP_API_V4 = "http://ip-api.com/json/?fields=status,country,regionName,city,isp,as,query"
IPV6_CHECK_URL = "https://api64.ipify.org?format=json"
IPV4_CHECK_URL = "https://api.ipify.org?format=json"

USER_AGENT = "NetPulse/1.0"
DEFAULT_TIMEOUT = 10  # seconds for HTTP / DNS / ping calls

# --------------------------------------------------------------------------- #
# Small utilities
# --------------------------------------------------------------------------- #


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _http_get(url: str, timeout: int = DEFAULT_TIMEOUT):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    start = time.perf_counter()
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read()
        elapsed = time.perf_counter() - start
        return resp.status, body, elapsed


def _http_head_time(url: str, timeout: int = DEFAULT_TIMEOUT):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        start = time.perf_counter()
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp.read(1)
        return (time.perf_counter() - start) * 1000.0
    except Exception:
        return None


def _round(x, digits: int = 2):
    return None if x is None else round(x, digits)


# --------------------------------------------------------------------------- #
# Ping (latency, jitter, loss)
# --------------------------------------------------------------------------- #


def _ping_once(target: str, count: int, timeout: int) -> dict:
    is_windows = platform.system().lower().startswith("win")
    if is_windows:
        cmd = ["ping", "-n", str(count), "-w", str(timeout * 1000), target]
    else:
        cmd = ["ping", "-c", str(count), "-W", str(timeout), target]

    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout * count + 5,
        )
        out = (proc.stdout or "") + "\n" + (proc.stderr or "")
    except Exception as exc:
        return {"target": target, "error": "ping failed: " + str(exc)}

    times = [float(m) for m in re.findall(r"time[=<]\s*([\d.]+)\s*ms", out)]
    sent = count
    received = len(times)
    m_recv = re.search(r"Received\s*=\s*(\d+)", out) or re.search(r"(\d+)\s+received", out)
    if m_recv:
        received = int(m_recv.group(1))

    loss_pct = 0.0 if sent == 0 else (sent - received) * 100.0 / sent

    return {
        "target": target,
        "sent": sent,
        "received": received,
        "loss_pct": _round(loss_pct, 1),
        "min_ms": _round(min(times)) if times else None,
        "avg_ms": _round(statistics.fmean(times)) if times else None,
        "max_ms": _round(max(times)) if times else None,
        "jitter_ms": _round(statistics.pstdev(times)) if len(times) > 1 else (0.0 if times else None),
        "samples": [round(t, 2) for t in times],
    }


def ping_targets(targets, count: int = 5, timeout: int = 2) -> dict:
    results = []
    with ThreadPoolExecutor(max_workers=min(8, max(1, len(targets)))) as pool:
        futs = {pool.submit(_ping_once, t, count, timeout): t for t in targets}
        for f in as_completed(futs):
            results.append(f.result())

    all_avg = [r["avg_ms"] for r in results if r.get("avg_ms") is not None]
    all_jit = [r["jitter_ms"] for r in results if r.get("jitter_ms") is not None]
    all_loss = [r["loss_pct"] for r in results if r.get("loss_pct") is not None]
    return {
        "targets": results,
        "avg_latency_ms": _round(statistics.fmean(all_avg)) if all_avg else None,
        "avg_jitter_ms": _round(statistics.fmean(all_jit)) if all_jit else None,
        "avg_loss_pct": _round(statistics.fmean(all_loss), 1) if all_loss else None,
    }


# --------------------------------------------------------------------------- #
# DNS
# --------------------------------------------------------------------------- #


def measure_dns(domains) -> dict:
    per_domain = []
    for d in domains:
        try:
            start = time.perf_counter()
            socket.getaddrinfo(d, None)
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            per_domain.append({"domain": d, "ms": round(elapsed_ms, 2), "ok": True})
        except Exception as exc:
            per_domain.append({"domain": d, "ms": None, "ok": False, "error": str(exc)})
    oks = [r["ms"] for r in per_domain if r["ok"]]
    return {
        "per_domain": per_domain,
        "median_ms": _round(statistics.median(oks)) if oks else None,
        "max_ms": _round(max(oks)) if oks else None,
        "failures": sum(1 for r in per_domain if not r["ok"]),
    }


# --------------------------------------------------------------------------- #
# IPv4 / IPv6 / ISP / Geo
# --------------------------------------------------------------------------- #


def measure_ip_info(skip_geo: bool = False) -> dict:
    info = {"ipv4": None, "ipv6": None, "ipv6_supported": False}

    try:
        _, body, _ = _http_get(IPV4_CHECK_URL, timeout=5)
        info["ipv4"] = json.loads(body.decode()).get("ip")
    except Exception:
        pass

    try:
        _, body, _ = _http_get(IPV6_CHECK_URL, timeout=5)
        ip = json.loads(body.decode()).get("ip", "")
        if ":" in ip:
            info["ipv6"] = ip
            info["ipv6_supported"] = True
    except Exception:
        pass

    if not skip_geo:
        try:
            _, body, _ = _http_get(IP_API_V4, timeout=5)
            d = json.loads(body.decode())
            if d.get("status") == "success":
                info["isp"] = d.get("isp")
                info["asn"] = d.get("as")
                info["country"] = d.get("country")
                info["region"] = d.get("regionName")
                info["city"] = d.get("city")
        except Exception:
            pass

    return info


# --------------------------------------------------------------------------- #
# HTTP latency & TLS handshake
# --------------------------------------------------------------------------- #


def measure_http_latency(urls) -> dict:
    rows = []
    for u in urls:
        ms = _http_head_time(u, timeout=5)
        rows.append({"url": u, "ttfb_ms": _round(ms) if ms is not None else None,
                     "ok": ms is not None})
    oks = [r["ttfb_ms"] for r in rows if r["ok"]]
    return {
        "per_url": rows,
        "median_ttfb_ms": _round(statistics.median(oks)) if oks else None,
    }


def measure_tls_handshake(host: str = "www.google.com", port: int = 443) -> dict:
    ctx = ssl.create_default_context()
    try:
        with socket.create_connection((host, port), timeout=5) as sock:
            start = time.perf_counter()
            with ctx.wrap_socket(sock, server_hostname=host) as ssock:
                handshake_ms = (time.perf_counter() - start) * 1000.0
                cipher = ssock.cipher()
                version = ssock.version()
        return {
            "host": host,
            "handshake_ms": round(handshake_ms, 2),
            "tls_version": version,
            "cipher": cipher[0] if cipher else None,
        }
    except Exception as exc:
        return {"host": host, "error": str(exc)}


# --------------------------------------------------------------------------- #
# Speed (download & upload via Cloudflare's speed endpoints)
# --------------------------------------------------------------------------- #


def measure_download(num_bytes: int = 25_000_000, timeout: int = 30) -> dict:
    url = CF_DOWN_URL.format(bytes=num_bytes)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        start = time.perf_counter()
        total = 0
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                total += len(chunk)
        elapsed = time.perf_counter() - start
        mbps = (total * 8) / (elapsed * 1_000_000) if elapsed > 0 else None
        return {"bytes": total, "seconds": round(elapsed, 3), "mbps": _round(mbps)}
    except Exception as exc:
        return {"error": str(exc)}


def measure_upload(num_bytes: int = 5_000_000, timeout: int = 30) -> dict:
    payload = b"0" * num_bytes
    req = urllib.request.Request(
        CF_UP_URL,
        data=payload,
        method="POST",
        headers={
            "User-Agent": USER_AGENT,
            "Content-Type": "application/octet-stream",
            "Content-Length": str(num_bytes),
        },
    )
    try:
        start = time.perf_counter()
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp.read()
        elapsed = time.perf_counter() - start
        mbps = (num_bytes * 8) / (elapsed * 1_000_000) if elapsed > 0 else None
        return {"bytes": num_bytes, "seconds": round(elapsed, 3), "mbps": _round(mbps)}
    except Exception as exc:
        return {"error": str(exc)}


# --------------------------------------------------------------------------- #
# Traceroute (optional)
# --------------------------------------------------------------------------- #


def measure_traceroute(target: str = "1.1.1.1", max_hops: int = 20) -> dict:
    is_windows = platform.system().lower().startswith("win")
    cmd = (["tracert", "-d", "-h", str(max_hops), target] if is_windows
           else ["traceroute", "-n", "-m", str(max_hops), target])
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    except FileNotFoundError:
        return {"target": target, "error": "traceroute/tracert not installed"}
    except Exception as exc:
        return {"target": target, "error": str(exc)}

    out = proc.stdout or ""
    hops = [ln for ln in out.splitlines() if re.match(r"\s*\d+\s", ln)]
    return {"target": target, "hops": len(hops), "raw_lines": len(out.splitlines())}


# --------------------------------------------------------------------------- #
# Orchestration
# --------------------------------------------------------------------------- #


def run_once(args, include_speed: bool = True) -> dict:
    started = time.perf_counter()
    targets = [t.strip() for t in args.targets.split(",") if t.strip()]
    domains = [d.strip() for d in args.dns_domains.split(",") if d.strip()]
    http_urls = DEFAULT_HTTP_TARGETS

    result = {
        "timestamp": _now_iso(),
        "host": platform.node(),
        "os": platform.system() + " " + platform.release(),
    }

    result["ip_info"] = measure_ip_info(skip_geo=args.no_geo)
    result["dns"] = measure_dns(domains)
    result["ping"] = ping_targets(targets, count=args.ping_count, timeout=args.ping_timeout)
    result["http"] = measure_http_latency(http_urls)
    result["tls"] = measure_tls_handshake()

    if include_speed and not args.quick:
        result["download"] = measure_download(num_bytes=args.download_bytes)
        result["upload"] = measure_upload(num_bytes=args.upload_bytes)

    if args.full:
        result["traceroute"] = measure_traceroute(target=targets[0] if targets else "1.1.1.1")

    result["elapsed_seconds"] = round(time.perf_counter() - started, 2)
    return result


# --------------------------------------------------------------------------- #
# Output formatting
# --------------------------------------------------------------------------- #


def _flatten_for_csv(r: dict) -> dict:
    ip = r.get("ip_info", {}) or {}
    dns = r.get("dns", {}) or {}
    ping = r.get("ping", {}) or {}
    http = r.get("http", {}) or {}
    tls = r.get("tls", {}) or {}
    down = r.get("download", {}) or {}
    up = r.get("upload", {}) or {}
    tr = r.get("traceroute", {}) or {}

    return {
        "timestamp": r.get("timestamp"),
        "host": r.get("host"),
        "os": r.get("os"),
        "ipv4": ip.get("ipv4"),
        "ipv6": ip.get("ipv6"),
        "ipv6_supported": ip.get("ipv6_supported"),
        "isp": ip.get("isp"),
        "asn": ip.get("asn"),
        "country": ip.get("country"),
        "city": ip.get("city"),
        "dns_median_ms": dns.get("median_ms"),
        "dns_max_ms": dns.get("max_ms"),
        "dns_failures": dns.get("failures"),
        "ping_avg_ms": ping.get("avg_latency_ms"),
        "jitter_ms": ping.get("avg_jitter_ms"),
        "loss_pct": ping.get("avg_loss_pct"),
        "http_median_ttfb_ms": http.get("median_ttfb_ms"),
        "tls_handshake_ms": tls.get("handshake_ms"),
        "tls_version": tls.get("tls_version"),
        "download_mbps": down.get("mbps"),
        "upload_mbps": up.get("mbps"),
        "traceroute_hops": tr.get("hops"),
        "elapsed_seconds": r.get("elapsed_seconds"),
    }


def render_pretty(r: dict) -> str:
    flat = _flatten_for_csv(r)
    lines = []
    lines.append("NetPulse Report - " + str(flat["timestamp"]))
    lines.append("=" * 60)
    lines.append("Host:        " + str(flat["host"]) + "  (" + str(flat["os"]) + ")")
    lines.append("Public IPv4: " + str(flat["ipv4"]))
    lines.append("Public IPv6: " + (str(flat["ipv6"]) if flat["ipv6"] else "(not available)"))
    lines.append("ISP:         " + str(flat["isp"]) + "  (" + str(flat["asn"]) + ")")
    lines.append("Location:    " + str(flat["city"]) + ", " + str(flat["country"]))
    lines.append("-" * 60)
    lines.append("DNS median:        " + str(flat["dns_median_ms"]) + " ms   (max " +
                 str(flat["dns_max_ms"]) + " ms, failures " + str(flat["dns_failures"]) + ")")
    lines.append("Ping avg:          " + str(flat["ping_avg_ms"]) + " ms")
    lines.append("Jitter:            " + str(flat["jitter_ms"]) + " ms")
    lines.append("Packet loss:       " + str(flat["loss_pct"]) + " %")
    lines.append("HTTP TTFB median:  " + str(flat["http_median_ttfb_ms"]) + " ms")
    lines.append("TLS handshake:     " + str(flat["tls_handshake_ms"]) + " ms  (" +
                 str(flat["tls_version"]) + ")")
    if flat["download_mbps"] is not None:
        lines.append("Download:          " + str(flat["download_mbps"]) + " Mbps")
    if flat["upload_mbps"] is not None:
        lines.append("Upload:            " + str(flat["upload_mbps"]) + " Mbps")
    if flat["traceroute_hops"] is not None:
        lines.append("Traceroute hops:   " + str(flat["traceroute_hops"]))
    lines.append("-" * 60)
    lines.append("Total run time:    " + str(flat["elapsed_seconds"]) + " s")
    return "\n".join(lines)


def write_csv_row(r: dict, path) -> str:
    flat = _flatten_for_csv(r)
    fieldnames = list(flat.keys())
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    write_header = path is None or not os.path.exists(path) or os.path.getsize(path) == 0
    if write_header:
        writer.writeheader()
    writer.writerow(flat)
    csv_text = buf.getvalue()

    if path:
        new_file = not os.path.exists(path) or os.path.getsize(path) == 0
        with open(path, "a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames)
            if new_file:
                w.writeheader()
            w.writerow(flat)
    return csv_text


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="netpulse.py",
        description="NetPulse: measure latency, jitter, loss, DNS, HTTP, TLS, and Cloudflare speed.",
    )
    p.add_argument("--json", action="store_true", help="Output JSON instead of a table.")
    p.add_argument("--csv", action="store_true", help="Output a single CSV row.")
    p.add_argument("--append", metavar="PATH",
                   help="Append the CSV row to this file (creates header if new).")
    p.add_argument("--watch", type=int, metavar="SECONDS",
                   help="Run forever, sleeping SECONDS between runs.")
    p.add_argument("--quick", action="store_true",
                   help="Skip download/upload speed tests for a fast check.")
    p.add_argument("--full", action="store_true",
                   help="Also run traceroute (slower; needs system traceroute/tracert).")
    p.add_argument("--no-geo", action="store_true",
                   help="Skip the ip-api.com lookup (no ISP/city info).")
    p.add_argument("--targets", default=",".join(DEFAULT_PING_TARGETS),
                   help="Comma-separated ping targets.")
    p.add_argument("--dns-domains", default=",".join(DEFAULT_DNS_DOMAINS),
                   help="Comma-separated domains for DNS timing.")
    p.add_argument("--ping-count", type=int, default=5,
                   help="ICMP echoes per target (default 5).")
    p.add_argument("--ping-timeout", type=int, default=2,
                   help="Per-ping timeout in seconds (default 2).")
    p.add_argument("--download-bytes", type=int, default=25_000_000,
                   help="Bytes to download for the speed test (default 25 MB).")
    p.add_argument("--upload-bytes", type=int, default=5_000_000,
                   help="Bytes to upload for the speed test (default 5 MB).")
    p.add_argument("--speed-every", type=int, default=1, metavar="N",
                   help="In --watch mode, run download/upload only every Nth cycle "
                        "(default 1 = every cycle). Use e.g. 15 to save bandwidth.")
    return p


def emit(r: dict, args) -> None:
    if args.json:
        print(json.dumps(r, indent=2))
    elif args.csv or args.append:
        print(write_csv_row(r, args.append).rstrip())
    else:
        print(render_pretty(r))
        if args.append:
            write_csv_row(r, args.append)


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)

    try:
        if args.watch:
            speed_every = max(1, args.speed_every)
            msg = ("[NetPulse] watch mode: cycle every " + str(args.watch) +
                   "s, speed test every " + str(speed_every) +
                   " cycle(s). Press Ctrl+C to stop.")
            print(msg, file=sys.stderr)
            cycle = 0
            while True:
                cycle += 1
                include_speed = (cycle == 1) or (cycle % speed_every == 0)
                r = run_once(args, include_speed=include_speed)
                emit(r, args)
                sys.stdout.flush()
                time.sleep(args.watch)
        else:
            r = run_once(args)
            emit(r, args)
    except KeyboardInterrupt:
        print("\n[NetPulse] stopped.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
