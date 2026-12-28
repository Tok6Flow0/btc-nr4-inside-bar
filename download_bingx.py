"""Fetch the pinned BingX BTC-USDT perpetual sample with no account or API keys."""

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal, InvalidOperation
from http.client import IncompleteRead
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from download import BAR, check_hashes, encode_csv, utc

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "bingx"
REFERENCE = ROOT / "reports" / "bingx" / "data.json"
API = "https://open-api.bingx.com/openApi/swap/"
FIRST_BAR = 1_668_787_200_000
FIRST_RATE = 1_679_558_400_000  # first continuous 8h history after the March 2023 gap
FUNDING_SPLIT = 1_740_787_200_000  # 2025-03-01, inside the overlap of BingX archive responses
END = 1_798_416_000_000  # 2026-12-28 00:00 UTC, exclusive
HEADERS = {
    "bars.csv": ["open_time", "open", "high", "low", "close", "volume"],
    "funding.csv": ["time", "rate", "mark"],
}


def pages():
    # Fixed time ranges prevent partial older pages from shifting subsequent requests.
    for name, first, end, step, size in (
        ("bars.csv", FIRST_BAR, END, BAR, 1000),
        ("funding.csv", FIRST_RATE, FUNDING_SPLIT, 2 * BAR, 500),
        ("funding.csv", FUNDING_SPLIT, END, 2 * BAR, 500),
    ):
        for start in range(first, end, size * step):
            yield name, range(start, min(end, start + size * step), step)


def fetch(name, times):
    query = {"symbol": "BTC-USDT", "limit": len(times), "endTime": times[-1]}
    if name == "bars.csv":
        endpoint = "v3/quote/klines"
        query.update(interval="4h", timeZone=0)
    else:
        endpoint = "v2/quote/fundingRate"
        query.update(startTime=times[0])
    with urlopen(API + endpoint + "?" + urlencode(query), timeout=20) as response:
        result = json.load(response)
    if result.get("code") != 0:
        raise RuntimeError(f"BingX {endpoint} error {result.get('code')}")
    return result.get("data") or []


def normalize(name, times, records):
    def number(value):
        x = Decimal(str(value))
        if not x.is_finite():
            raise ValueError("non-finite market data")
        return x

    rows = []
    for r in records:
        if name == "bars.csv":
            t = r["time"]
            o, h, low, c, v = (number(r[key]) for key in HEADERS[name][1:])
            if not (0 < low <= min(o, c) <= max(o, c) <= h and v > 0):
                raise ValueError(f"invalid OHLCV at {t}")
            values = [o, h, low, c, v]
        else:
            t = r["fundingTime"]
            rate, mark = number(r["fundingRate"]), number(r["markPrice"])
            if r["symbol"] != "BTC-USDT" or abs(rate) >= 1 or mark <= 0:
                raise ValueError(f"invalid funding record at {t}")
            values = [rate, mark]
        rows.append((t, *(format(n.normalize(), "f") for n in values)))
    rows.sort()
    if [r[0] for r in rows] != list(times):
        raise ValueError("incomplete page, duplicate or unexpected timestamp")
    return rows


def get_page(task, attempts=32):
    name, times, expected = task
    # Historical funding sometimes arrives as null, a partial page or a revised
    # record. Require a complete, independently checksum-matched page every time.
    for attempt in range(attempts):
        try:
            rows = normalize(name, times, fetch(name, times))
            digest = encode_csv(HEADERS[name], rows)[1]["sha256"]
            if digest != expected:
                raise ValueError("page differs from published checksum")
            return name, rows, digest
        except HTTPError as exc:
            if exc.code < 500:
                raise
            problem = str(exc)
        except (URLError, IncompleteRead, TimeoutError, InvalidOperation, ValueError) as exc:
            problem = str(exc)
        if attempt + 1 < attempts:
            time.sleep(min(0.25 * (attempt + 1), 1.5))
    raise RuntimeError(f"BingX {name} from {utc(times[0])} unavailable after "
                       f"{attempts} attempts ({problem}). No CSV replaced.")


def download(reference):
    tasks = []
    for name, times in pages():
        expected = reference[name]["page_sha256"][utc(times[0])]
        tasks.append((name, times, expected))
    records = {name: [] for name in HEADERS}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for name, rows, _ in pool.map(get_page, tasks):
            records[name].extend(rows)
    payloads = {name: encode_csv(columns, records[name])[0] for name, columns in HEADERS.items()}
    check_hashes(payloads, reference)
    return payloads


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify both local files offline")
    args = parser.parse_args()
    reference = json.loads(REFERENCE.read_text(encoding="utf-8"))
    if args.check:
        check_hashes({n: (DATA / n).read_bytes() for n in HEADERS}, reference)
    else:
        payloads = download(reference)
        DATA.mkdir(exist_ok=True, parents=True)
        for name, payload in payloads.items():
            tmp = DATA / (name + ".tmp")
            tmp.write_bytes(payload)
            tmp.replace(DATA / name)
    print("BingX data matches both pinned CSV hashes.")


if __name__ == "__main__":
    main()
