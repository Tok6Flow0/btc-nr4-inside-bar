"""Download BTCUSDT USD-M perpetual history with the Python standard library."""

import argparse
import csv
import hashlib
import io
import json
import math
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
CACHE = DATA / "cache"
REFERENCE = ROOT / "reports" / "data.json"
REST = "https://fapi.binance.com/fapi/v1"
VISION = "https://data.binance.vision/data/futures/um/monthly/klines/BTCUSDT/4h"
BAR = 14_400_000
INTERVAL = 2 * BAR
SINCE = 1_567_296_000_000  # 2019-09-01 UTC, before the first contract candle
FIRST_BAR = 1_567_958_400_000
FIRST_RATE = 1_568_102_400_000
FIRST_MARK = 1_577_088_000_000
# The first mark candle has just 117 observations, near the end of the bar.
USABLE_FROM = FIRST_MARK + INTERVAL
DEFAULT_END = "2026-12-28"


def utc(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat().replace("+00:00", "Z")


def midnight(day):
    return int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp()) * 1000


def fetch(url, filename):
    path = CACHE / filename
    if path.is_file():
        return path.read_bytes()
    for attempt in range(4):
        try:
            with urlopen(url, timeout=30) as response:
                payload = response.read()
            tmp = path.with_suffix(path.suffix + ".tmp")
            tmp.write_bytes(payload)
            tmp.replace(path)
            return payload
        except (URLError, TimeoutError) as exc:
            if isinstance(exc, HTTPError) and 400 <= exc.code < 500:
                raise  # Respect rate limits and regional availability.
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


def history(endpoint, end):
    funding = endpoint == "fundingRate"
    span = 1000 * (INTERVAL if funding else BAR)
    url = f"{REST}/{endpoint}?symbol=BTCUSDT&" + ("" if funding else "interval=4h&")
    for start in range(SINCE, end, span):
        stop = min(start + span, end)
        raw = fetch(
            f"{url}startTime={start}&endTime={stop - 1}&limit=1000",
            f"{endpoint}-{start}-{stop}.json",
        )
        page = json.loads(raw)
        if not isinstance(page, list):
            raise ValueError(f"Unexpected {endpoint} response at {utc(start)}")
        yield from page


def checked_candles(rows, first, end, *, mark=False):
    expected = first
    for row in rows:
        if row[0] != expected or row[6] != expected + BAR - 1 or expected >= end:
            raise ValueError(f"Unexpected candle at {utc(expected)}")
        op, high, low, close, volume = map(float, row[1:6])
        if not (all(math.isfinite(x) for x in (op, high, low, close, volume))
                and 0 < low <= min(op, close) <= max(op, close) <= high
                and (volume >= 0 if mark else volume > 0)):
            raise ValueError(f"Invalid OHLCV at {utc(expected)}")
        yield row[:6]
        expected += BAR
    if expected != end:
        raise ValueError(f"Candle data ends early at {utc(expected)}")


def checked_funding(rows, marks, end):
    expected = FIRST_RATE
    for row in rows:
        # BTCUSDT fundingTime can lag the scheduled boundary by milliseconds.
        if not (row["symbol"] == "BTCUSDT" and expected < end
                and 0 <= row["fundingTime"] - expected < 1000
                and math.isfinite(float(row["fundingRate"]))):
            raise ValueError(f"Unexpected funding at {utc(expected)}")
        if expected >= USABLE_FROM:
            reported = row.get("markPrice")
            mark = reported or marks.get(expected)
            if mark is None or not math.isfinite(float(mark)) or float(mark) <= 0:
                raise ValueError(f"Missing or invalid funding mark at {utc(expected)}")
            yield (expected, row["fundingRate"], mark, bool(reported))
        expected += INTERVAL
    if expected != end:
        raise ValueError(f"Funding data ends early at {utc(expected)}")


def archive_month(month):
    name = f"BTCUSDT-4h-{month}.zip"
    checksum = fetch(f"{VISION}/{name}.CHECKSUM", name + ".CHECKSUM").decode().split()[0]
    raw = fetch(f"{VISION}/{name}", name)
    if hashlib.sha256(raw).hexdigest() != checksum:
        raise ValueError(f"Checksum mismatch for {name}")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        text = archive.read(name.removesuffix(".zip") + ".csv").decode()
    return [r[:6] for r in csv.reader(io.StringIO(text)) if r and r[0] != "open_time"]


def check_volume(row):
    # Resolve archive/REST volume disagreements against a finer REST interval.
    start = row[0]
    raw = fetch(
        f"{REST}/klines?symbol=BTCUSDT&interval=1h&startTime={start}"
        f"&endTime={start + BAR - 1}&limit=4",
        f"hourly-{start}.json",
    )
    hourly = json.loads(raw)
    if ([r[0] for r in hourly] != list(range(start, start + BAR, BAR // 4))
            or sum(Decimal(r[5]) for r in hourly) != Decimal(row[5])):
        raise ValueError(f"Inconsistent volume at {utc(start)}")


def verify_archives(bars, end):
    verified_volumes = 0
    months = {}
    for row in bars:
        key = utc(row[0])[:7]
        if "2020-01" <= key < utc(end)[:7]:
            months.setdefault(key, []).append(row)
    with ThreadPoolExecutor(5) as pool:
        for key, archived in zip(months, pool.map(archive_month, months)):
            current = months[key]
            if len(current) != len(archived):
                raise ValueError(f"Archive coverage differs in {key}")
            for api_row, zip_row in zip(current, archived):
                if list(map(Decimal, api_row[:5])) != list(map(Decimal, zip_row[:5])):
                    raise ValueError(f"Archive OHLC differs at {utc(api_row[0])}")
                if Decimal(api_row[5]) != Decimal(zip_row[5]):
                    check_volume(api_row)
                    verified_volumes += 1
    print(f"Verified {len(months)} archived months. Resolved {verified_volumes} "
          "volume differences using hourly REST data.")


def encode_csv(columns, rows):
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(columns)
    writer.writerows(rows)
    payload = stream.getvalue().encode("utf-8")
    return payload, {
        "first_utc": utc(rows[0][0]), "last_utc": utc(rows[-1][0]),
        "rows": len(rows), "sha256": hashlib.sha256(payload).hexdigest(),
    }


def check_hashes(payloads, reference):
    for name, payload in payloads.items():
        if hashlib.sha256(payload).hexdigest() != reference[name]["sha256"]:
            raise ValueError(f"{name} differs from the pinned dataset. Check the cutoff, "
                             "cache and source revisions before comparing results.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--end", default=DEFAULT_END, help="exclusive UTC date (YYYY-MM-DD)")
    parser.add_argument("--verify-archives", action="store_true",
                        help="cross-check complete calendar months since 2020 on Binance Vision")
    parser.add_argument("--check", action="store_true",
                        help="only verify local CSV hashes against reports/data.json")
    args = parser.parse_args()
    reference = json.loads(REFERENCE.read_text(encoding="utf-8"))
    if args.check:
        if args.verify_archives or args.end != DEFAULT_END:
            parser.error("--check expects the pinned dataset without other options.")
        check_hashes({n: (DATA / n).read_bytes() for n in ("bars.csv", "funding.csv")}, reference)
        print("Local data matches both pinned CSV hashes.")
        return
    if not date(2020, 1, 1) <= date.fromisoformat(args.end) <= datetime.now(timezone.utc).date():
        parser.error("Use a UTC cutoff between 2020-01-01 and today, inclusive.")
    end = midnight(args.end)
    CACHE.mkdir(parents=True, exist_ok=True)
    bars = list(checked_candles(history("klines", end), FIRST_BAR, end))
    marks = {r[0]: r[1] for r in checked_candles(
        history("markPriceKlines", end), FIRST_MARK, end, mark=True)}
    raw_rates = list(history("fundingRate", end))
    events = list(checked_funding(raw_rates, marks, end))
    if args.verify_archives:
        verify_archives(bars, end)
    reported = sum(r[3] for r in events)
    bars_csv, bar_summary = encode_csv(["open_time", "open", "high", "low", "close", "volume"], bars)
    rates_csv, rate_summary = encode_csv(["time", "rate", "mark"], [r[:3] for r in events])
    payloads = {"bars.csv": bars_csv, "funding.csv": rates_csv}
    if end == midnight(DEFAULT_END):
        check_hashes(payloads, reference)
    report = {
        "market": "Binance USD-M BTCUSDT perpetual",
        "source": REST,
        "end_exclusive_utc": utc(end),
        "bars.csv": bar_summary,
        "funding.csv": rate_summary,
        "raw_mark_bars": len(marks),
        "raw_rates": len(raw_rates),
        "rates_before_usable_marks": len(raw_rates) - len(events),
        "reported_settlement_marks": reported,
        "mark_open_estimates": len(events) - reported,
    }
    output = json.dumps(report, indent=2) + "\n"
    for name, payload in payloads.items():
        tmp = DATA / (name + ".tmp")
        tmp.write_bytes(payload)
        tmp.replace(DATA / name)
    (DATA / "data.json").write_text(output, encoding="utf-8")
    print(output, end="")


if __name__ == "__main__":
    main()
