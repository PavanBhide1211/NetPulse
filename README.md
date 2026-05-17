# NetPulse

> A single-file Python tool that takes the pulse of your internet connection - continuously, quietly, and in plain text.

![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![Platforms](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)
![License](https://img.shields.io/badge/license-MIT-green)
![Dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen)

NetPulse measures the quality of your network every minute and logs it to a
dated CSV. Open the CSV in Excel any time to see when your ISP misbehaved,
when your Wi-Fi dropped, or whether that 3 PM video call was really your fault.

No `pip install`. No accounts. No daemon. Just a script and a launcher.

---

## Why NetPulse?

Most "speed test" tools answer one question once. NetPulse answers *many*
questions, *over time*, and writes the history to a file you can hand to
your ISP, your IT team, or your future self.

- **Speed tests lie when run once.** A single 9 PM speedtest doesn't tell you
  the morning was awful. NetPulse runs continuously and you see the pattern.
- **Latency, jitter and loss matter more than Mbps.** For video calls, gaming
  and remote desktops, a 200 Mbps line with 80 ms jitter is worse than 50 Mbps
  with 5 ms jitter. NetPulse captures all of it.
- **CSV beats screenshots.** Throw the log into Excel, pivot by hour, share
  with your ISP. Done.

---

## Features

- Measures **15+ network parameters** per cycle: speed, latency, jitter, packet
  loss, DNS, HTTP TTFB, TLS handshake, IPv6 reachability, ISP/ASN/geo
- **Zero dependencies** - pure Python stdlib, runs on 3.9+
- **Cross-platform** - Windows, macOS, Linux launchers included
- **Continuous mode** - one-click launcher, runs until you press Ctrl+C
- **Bandwidth-friendly** - heavy speed test runs every Nth cycle (default 15)
  so a 24-hour run doesn't burn 40 GB
- **Excel-ready CSV** - one row per cycle, daily rollover, headers included
- **Pretty / JSON / CSV** output modes for humans, scripts, and pipelines

---

## Sample output

```
NetPulse Report - 2026-05-17T14:32:01+00:00
============================================================
Host:        my-laptop  (Windows 11)
Public IPv4: 203.0.113.42
Public IPv6: 2001:db8::1
ISP:         Reliance Jio Infocomm  (AS55836)
Location:    Pune, India
------------------------------------------------------------
DNS median:        18.4 ms   (max 42.1 ms, failures 0)
Ping avg:          24.3 ms
Jitter:            2.1 ms
Packet loss:       0.0 %
HTTP TTFB median:  142.7 ms
TLS handshake:     88.5 ms  (TLSv1.3)
Download:          187.4 Mbps
Upload:            42.6 Mbps
------------------------------------------------------------
Total run time:    8.2 s
```

---

## Quick start

### 1. Download

Copy these five files into one folder:

- `netpulse.py` - the tool itself
- `netpulse.bat` - Windows double-click launcher
- `netpulse.ps1` - Windows PowerShell launcher
- `netpulse.sh` - macOS / Linux launcher
- `NETPULSE_GUIDE.md` - full reference

### 2. Make sure you have Python 3.9+

```
python --version
```
If you don't, grab it from [python.org](https://www.python.org/downloads/).
No other installs are needed.

### 3. Start it

**Windows (easiest):**
Double-click `netpulse.bat`. A console window opens and starts logging.
Press **Ctrl+C** in that window when you want to stop.

**Windows (PowerShell):**
```
.\netpulse.ps1
```

**macOS / Linux:**
```
chmod +x netpulse.sh    # one-time
./netpulse.sh
```

That's it. NetPulse will create a `logs/` folder next to itself and write
`netpulse_YYYY-MM-DD.csv` - one file per day.

---

## What's in the CSV

Each run appends one row with these columns:

```
timestamp, host, os,
ipv4, ipv6, ipv6_supported, isp, asn, country, city,
dns_median_ms, dns_max_ms, dns_failures,
ping_avg_ms, jitter_ms, loss_pct,
http_median_ttfb_ms, tls_handshake_ms, tls_version,
download_mbps, upload_mbps,
traceroute_hops, elapsed_seconds
```

Drop the file into Excel, pivot by hour-of-day, and you'll see your network's
real fingerprint.

---

## Configuration

The launchers default to:
- **Check every 60 seconds**
- **Full speed test every 15 cycles** (~every 15 min)
- **Log directory: `./logs/`**

To change those, edit the variables at the top of `netpulse.bat` /
`netpulse.sh`, or pass them as PowerShell parameters:

```
.\netpulse.ps1 -Interval 30 -SpeedEvery 30 -LogDir D:\netpulse_logs
```

For finer control (custom ping targets, JSON output, etc.) call the script
directly - see [NETPULSE_GUIDE.md](NETPULSE_GUIDE.md) for the full flag list.

---

## One-off use

If you just want a quick snapshot, skip the launcher:

```
python netpulse.py                # one-shot pretty report
python netpulse.py --quick        # skip speed test (~3 s)
python netpulse.py --json         # machine-readable
python netpulse.py --csv          # one CSV row to stdout
```

---

## FAQ

**Q: Will this use a lot of my data?**
Out of the box, NetPulse downloads ~25 MB and uploads ~5 MB every 15 minutes
(about 120 MB/hour during the speed cycles, near-zero between them).
On a metered connection, set `SPEED_EVERY=60` so it tests once an hour instead.

**Q: Does it run when my laptop is asleep?**
No. NetPulse runs locally and stops while your laptop is suspended. For
truly always-on monitoring you'd want to run it on a small VPS or a Raspberry Pi.

**Q: Why is my IPv6 column blank?**
Because your ISP or router doesn't hand out IPv6. That's normal in many
regions and not a problem.

**Q: My download speed looks much lower than my plan.**
Try a wired connection - Wi-Fi often caps well below the line rate. Also,
the default 25 MB probe finishes very fast on a gigabit link; bump
`--download-bytes 100000000` for a tougher measurement.

**Q: Where are the logs?**
Inside a `logs/` folder next to the launcher. One CSV per day.

**Q: Can I see a chart?**
NetPulse intentionally only logs to CSV - any tool you like (Excel, Google
Sheets, pandas, Grafana) can chart it.

**Q: Is anything sent anywhere besides my ISP?**
Yes - small HTTPS requests to Cloudflare (speed test), ipify (your public
IP), and ip-api (ISP/geo). You can disable the geo lookup with `--no-geo`.
See [NETPULSE_GUIDE.md](NETPULSE_GUIDE.md) for the full list.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| `wmic is not recognized` on Windows | You're on a modern Windows 11 build; update to the latest `netpulse.bat`, which uses PowerShell for the date. |
| `ping failed: [WinError 5]` | Make sure `C:\Windows\System32` is on `PATH`. Ping does not need admin. |
| `traceroute/tracert not installed` | Install `traceroute` (`sudo apt install traceroute` on Debian/Ubuntu) or omit `--full`. |
| Speed test fails sometimes | Cloudflare can briefly rate-limit; the next cycle will succeed. NetPulse handles this gracefully (writes blank speed cells, no crash). |
| Permission denied opening logs/ on macOS | `chmod -R u+rwX logs` |

---

## Roadmap ideas

- Optional Grafana / Prometheus exporter
- HTML dashboard generated from the daily CSV
- ICMPv6 ping for true IPv6 latency
- Headless service mode (Windows service / systemd unit)

PRs welcome.

---

## Contributing

NetPulse is intentionally small. If you'd like to contribute, please:

1. Keep it zero-dependency (stdlib only).
2. Keep `netpulse.py` a single file.
3. Add a row to the parameter table in `NETPULSE_GUIDE.md` for any new metric.
4. Test on at least Windows and one Unix.

---

## License

MIT. See `LICENSE`.

---

## Credits

Built by Pavan Bhide with help from Anthropic's Claude.
Speed test endpoints courtesy of [Cloudflare](https://speed.cloudflare.com/).
Geo lookup courtesy of [ip-api.com](https://ip-api.com/).
