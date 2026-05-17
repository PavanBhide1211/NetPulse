# NetPulse - User Guide

A single-file Python tool that measures the quality of your internet connection.
No third-party libraries required - runs on Python 3.9+ on Windows, macOS, and Linux.

---

## 1. Install

1. Make sure you have Python 3.9 or newer:
   ```
   python --version
   ```
2. Drop `netpulse.py` and the launcher for your OS into the same folder.
3. (Optional) Make the launcher executable on macOS/Linux:
   ```
   chmod +x netpulse.sh
   ```

That's it - no `pip install`. NetPulse uses only Python's standard library.

---

## 2. Quick start

### Continuous monitoring (recommended)

This is the "start it and leave it running" mode. NetPulse checks the network
every 60 seconds, runs a full speed test every 15th cycle (about every 15
minutes), and logs every row to a dated CSV inside `logs/`. Press **Ctrl+C**
in the window to stop.

- **Windows (double-click or CMD):**
  ```
  netpulse.bat
  ```
- **Windows PowerShell:**
  ```
  .\netpulse.ps1
  ```
- **macOS / Linux:**
  ```
  chmod +x netpulse.sh   # one-time
  ./netpulse.sh
  ```

Each launcher writes to `logs/netpulse_YYYY-MM-DD.csv` next to itself. Open the
CSV in Excel any time - the file grows as NetPulse runs.

To change the cadence, edit the variables at the top of the launcher
(`INTERVAL`, `SPEED_EVERY`, `LOG_DIR`), or pass them as PowerShell parameters:
```
.\netpulse.ps1 -Interval 30 -SpeedEvery 30
```

### One-off runs

```
python netpulse.py                # one-shot, pretty table
python netpulse.py --quick        # skip speed test, ~3 seconds
python netpulse.py --json         # machine-readable
python netpulse.py --csv          # one CSV row to stdout
python netpulse.py --append history.csv --watch 300
                                  # log every 5 min to a CSV
```

Press **Ctrl+C** to stop a `--watch` run.

---

## 3. What it measures

| Parameter            | What it means                                                                                         | Good             | Concerning              |
|----------------------|-------------------------------------------------------------------------------------------------------|------------------|-------------------------|
| **Public IPv4**      | Your external IPv4 address as seen by the internet.                                                   | Present          | Missing -> no connectivity |
| **Public IPv6**      | Your external IPv6 address (if your ISP supports IPv6).                                               | Present          | Missing is fine, just no v6 |
| **IPv6 supported**   | `true` if a public IPv6 address resolves end-to-end.                                                  | `true`           | `false` (modern services may be slower) |
| **ISP / ASN**        | Your provider name and Autonomous System number.                                                      | Informational    | -                       |
| **Location**         | City / region / country from your IP - geographic, not exact.                                         | Informational    | -                       |
| **DNS median (ms)**  | Median time to resolve several well-known domains using your system resolver.                         | < 30 ms          | > 100 ms                |
| **DNS max (ms)**     | Slowest single domain resolution in the sample.                                                       | < 80 ms          | > 250 ms                |
| **DNS failures**     | Count of domains that failed to resolve.                                                              | 0                | >= 1                    |
| **Ping avg (ms)**    | Average ICMP round-trip time across all targets (Cloudflare, Google, Quad9 by default).               | < 30 ms          | > 80 ms                 |
| **Jitter (ms)**      | Standard deviation of ping samples - how *unsteady* the latency is.                                   | < 5 ms           | > 20 ms (bad for VoIP/games) |
| **Packet loss (%)**  | Fraction of pings that never came back.                                                               | 0 %              | >= 1 %                  |
| **HTTP TTFB (ms)**   | Median time-to-first-byte for a small HTTPS GET to Google / Cloudflare / GitHub.                      | < 200 ms         | > 800 ms                |
| **TLS handshake (ms)** | Time to complete the TLS handshake to `www.google.com:443`.                                         | < 150 ms         | > 600 ms                |
| **TLS version**      | Negotiated TLS protocol (should be 1.3, 1.2 is acceptable).                                           | `TLSv1.3`        | `TLSv1.1` or lower      |
| **Download (Mbps)**  | Bulk download speed from `speed.cloudflare.com` (default 25 MB).                                      | Depends on plan  | Far below contracted speed |
| **Upload (Mbps)**    | Bulk upload speed to `speed.cloudflare.com` (default 5 MB).                                           | Depends on plan  | Far below contracted speed |
| **Traceroute hops**  | Number of hops to the first ping target (only with `--full`).                                         | < 15 typical     | Sudden jumps over time  |
| **Elapsed seconds**  | Total wall time the run took.                                                                         | Informational    | -                       |

The thresholds are rules of thumb for a typical broadband connection - your own
baseline matters more than absolute numbers.

---

## 4. Command reference

```
python netpulse.py [options]
```

| Flag                          | Default                | Effect                                                                 |
|-------------------------------|------------------------|------------------------------------------------------------------------|
| `--json`                      | off                    | Emit JSON instead of the pretty table.                                 |
| `--csv`                       | off                    | Emit a single CSV row (with header) to stdout.                         |
| `--append PATH`               | -                      | Append a CSV row to `PATH`. Header is written automatically if new.    |
| `--watch SECONDS`             | -                      | Run continuously, sleeping `SECONDS` between runs.                     |
| `--quick`                     | off                    | Skip the download/upload tests (~3 s total runtime).                   |
| `--full`                      | off                    | Also run a traceroute (requires system `traceroute` / `tracert`).      |
| `--no-geo`                    | off                    | Skip the `ip-api.com` ISP/geo lookup.                                  |
| `--targets HOST,HOST,...`     | `1.1.1.1,8.8.8.8,9.9.9.9` | Ping targets.                                                       |
| `--dns-domains NAME,NAME,...` | `google.com,github.com,cloudflare.com,wikipedia.org` | Domains for DNS timing.                       |
| `--ping-count N`              | `5`                    | ICMP echoes per target.                                                |
| `--ping-timeout SECONDS`      | `2`                    | Per-ping timeout.                                                      |
| `--download-bytes N`          | `25000000` (25 MB)     | Size of the download speed probe.                                      |
| `--upload-bytes N`            | `5000000` (5 MB)       | Size of the upload speed probe.                                        |
| `--speed-every N`             | `1`                    | In `--watch` mode, run the speed test only every Nth cycle. Saves bandwidth. |

---

## 5. Recipes

**Run every 5 minutes and log to a CSV (good for "is my ISP flaky?" investigations):**
```
python netpulse.py --append history.csv --watch 300
```

**Fast hourly health check, no speed test:**
```
python netpulse.py --quick --append health.csv --watch 3600
```

**Pipe a JSON result into another tool:**
```
python netpulse.py --json | jq .ping
```

**Compare two ISPs without geo lookup (privacy-friendly):**
```
python netpulse.py --no-geo --csv --append isp_a.csv
```

**Deep dive when something is wrong:**
```
python netpulse.py --full --ping-count 20 --json > diag.json
```

---

## 6. CSV columns

When you use `--csv` or `--append`, the row contains these columns in order:

```
timestamp, host, os,
ipv4, ipv6, ipv6_supported, isp, asn, country, city,
dns_median_ms, dns_max_ms, dns_failures,
ping_avg_ms, jitter_ms, loss_pct,
http_median_ttfb_ms, tls_handshake_ms, tls_version,
download_mbps, upload_mbps,
traceroute_hops, elapsed_seconds
```

This format is friendly to Excel, pandas, and most plotting tools.

---

## 7. Troubleshooting

- **"ping failed: [WinError 5]" on Windows** - open the terminal as your normal
  user; ping should not need admin. If it persists, ensure `C:\Windows\System32`
  is on `PATH`.
- **Speed numbers look low** - Wi-Fi can cap well below your ISP plan.
  Re-run on Ethernet. Cloudflare endpoints can also rate-limit; try
  `--download-bytes 100000000` once to push harder.
- **No IPv6 address shown** - that's normal if your ISP/router doesn't hand
  out IPv6. `ipv6_supported` will be `false`.
- **"traceroute/tracert not installed"** - install it (`sudo apt install
  traceroute`) or run without `--full`.
- **`ip-api.com` lookup failed** - they rate-limit free use to 45 req/min.
  Pass `--no-geo` if you hit that.

---

## 8. Privacy note

By default NetPulse makes outbound requests to:

- `api.ipify.org`, `api64.ipify.org` - to learn your public IPs
- `ip-api.com` - to learn ISP, ASN, city (disable with `--no-geo`)
- `speed.cloudflare.com` - for the speed test
- `www.google.com`, `github.com`, `www.cloudflare.com` - for HTTP/TLS timing
- The ping/DNS targets you configure (default Cloudflare, Google, Quad9)

No data is sent anywhere else. NetPulse does not phone home.

---

## 9. Exit codes

| Code | Meaning                           |
|------|-----------------------------------|
| 0    | Successful run.                   |
| 130  | Stopped with Ctrl+C (`--watch`).  |
| != 0 | Uncaught Python exception.        |
