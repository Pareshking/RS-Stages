"""Polite NSE downloader: few workers, spacing per worker, resumable, stops for good on any refusal (401/403/429)."""
from __future__ import annotations
import gzip, subprocess, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"
STOP = threading.Event()


def get(url: str, out: Path, gap: float = 0.5) -> str:
    """Save url gzipped at out. Returns ok / have / missing / fail / refused."""
    if out.exists():
        return "have"
    miss = out.with_suffix(out.suffix + ".404")
    if miss.exists():
        return "missing"
    for attempt in range(4):
        if STOP.is_set():
            return "refused"
        r = subprocess.run(["curl", "-sSL", "--compressed", "-m", "60", "-A", UA, "-H", "Accept: */*", "-w", "\n%{http_code}", url],
                           capture_output=True)
        body, _, code = r.stdout.rpartition(b"\n")
        code = code.decode() or "000"
        time.sleep(gap)
        if code == "200" and body:
            tmp = out.with_suffix(".tmp%d" % threading.get_ident())
            tmp.write_bytes(gzip.compress(body, 6))
            tmp.rename(out)
            return "ok"
        if code == "404":
            miss.touch()
            return "missing"
        if code in ("401", "403", "429"):
            STOP.set()
            return "refused"
        time.sleep(4 * 2 ** attempt)
    return "fail"


def run(jobs, workers: int = 4, gap: float = 0.5, every: int = 500):
    """jobs: iterable of (url, Path)."""
    jobs = [(u, p) for u, p in jobs if not p.exists() and not Path(str(p) + ".404").exists()]
    n, t0, count = 0, time.time(), {}
    print("to fetch", len(jobs), flush=True)
    with ThreadPoolExecutor(workers) as ex:
        for res in ex.map(lambda j: get(*j, gap), jobs):
            n += 1
            count[res] = count.get(res, 0) + 1
            if n % every == 0:
                print(n, count, round(time.time() - t0), "s", flush=True)
    print("done", count, round(time.time() - t0), "s", flush=True)
    return count
