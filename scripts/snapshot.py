"""Capture an API catalog and create a small static-site index."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


SOURCE = "https://hzdata.coze.site/api/tables"
PAGE_SIZE = 100
OPEN_NAMES = {"A": "无条件开放", "B": "受限开放"}
PUBLIC_FIELDS = ("sourceCode", "title", "provider", "regionName", "dataType", "dataCount")


def write_json(path, value, *, compact=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as file:
        if compact:
            json.dump(value, file, ensure_ascii=False, separators=(",", ":"))
        else:
            json.dump(value, file, ensure_ascii=False, indent=2)
        file.write("\n")
    temporary.replace(path)


def read_json(path):
    with path.open(encoding="utf-8") as file:
        return json.load(file)


def request(page):
    url = f"{SOURCE}?{urlencode({'page': page, 'size': PAGE_SIZE})}"
    for attempt in range(4):
        try:
            with urlopen(Request(url, headers={"Accept": "application/json"}), timeout=25) as reply:
                return json.load(reply)
        except HTTPError as error:
            if error.code not in (408, 429, 500, 502, 503, 504) or attempt == 3:
                raise
        except (URLError, TimeoutError) as error:
            if attempt == 3:
                raise
        time.sleep(2 ** attempt)


def validate(payload, page, total, pages):
    expected = min(PAGE_SIZE, max(0, total - (page - 1) * PAGE_SIZE))
    if (
        payload.get("success") is not True
        or payload.get("page") != page
        or payload.get("size") != PAGE_SIZE
        or payload.get("total") != total
        or payload.get("pages") != pages
        or not isinstance(payload.get("records"), list)
        or len(payload["records"]) != expected
    ):
        raise ValueError(f"Unexpected pagination or record count on page {page}")


def fetch(cache, destination, workers):
    first = request(1)
    total, pages = first["total"], first["pages"]
    if pages < 1 or pages != (total + PAGE_SIZE - 1) // PAGE_SIZE:
        raise ValueError("Invalid catalog pagination")
    validate(first, 1, total, pages)
    cache_id = cache / "head.json"
    if cache_id.exists() and read_json(cache_id) != first:
        raise ValueError("The first page changed. Use a fresh cache directory.")
    write_json(cache_id, first, compact=True)
    print(f"Catalog reports {total:,} resources across {pages} pages", flush=True)

    def load_page(page):
        path = cache / f"{page:04}.json"
        payload = read_json(path) if path.exists() else request(page)
        validate(payload, page, total, pages)
        if not path.exists():
            write_json(path, payload, compact=True)
        return payload["records"]

    records = list(first["records"])
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for page, rows in enumerate(pool.map(load_page, range(2, pages + 1)), start=2):
            records.extend(rows)
            if page % 40 == 0 or page == pages:
                print(f"{page}/{pages} pages, {len(records):,} records", flush=True)

    if request(1) != first:
        raise ValueError("The first page changed while fetching. Use a fresh cache directory.")
    identities = Counter((item.get("sourceCode"), item.get("resourceId")) for item in records)
    if len(records) != total or len(identities) != total or any(None in key for key in identities):
        raise ValueError(f"Expected {total:,} records and distinct identifiers, found {len(identities):,} identifiers")
    write_json(destination, {
        "source": SOURCE,
        "retrievedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "total": total,
        "apiPages": pages,
        "apiPageSize": PAGE_SIZE,
        "records": records,
    })
    print(f"Verified {total:,} distinct resources and wrote {destination}", flush=True)


def clean_text(value):
    return " ".join(value.split()) if isinstance(value, str) else ""


def open_label(record):
    code = record.get("openType")
    if code in OPEN_NAMES:
        return OPEN_NAMES[code]
    return f"开放代码 {clean_text(code)}" if clean_text(code) else "开放方式未标注"


def export(source, destination):
    snapshot = read_json(source)
    output = []
    for raw in snapshot["records"]:
        row = {key: clean_text(raw.get(key)) for key in PUBLIC_FIELDS if key != "dataCount"}
        count = raw.get("dataCount")
        row["dataCount"] = count if type(count) is int and count >= 0 else None
        row["access"] = open_label(raw)
        output.append(row)
    if len(output) != snapshot["total"]:
        raise ValueError("Export does not match snapshot total")
    write_json(destination, {
        "source": snapshot["source"],
        "retrievedAt": snapshot["retrievedAt"],
        "total": snapshot["total"],
        "records": output,
    }, compact=True)
    print(json.dumps({
        "records": len(output),
        "access": Counter(row["access"] for row in output),
        "uniqueProviders": len({row["provider"] for row in output if row["provider"]}),
        "uniqueSourceCodes": len({row["sourceCode"] for row in output}),
    }, ensure_ascii=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    fetch_parser = commands.add_parser("fetch")
    fetch_parser.add_argument("--cache", required=True, type=Path)
    fetch_parser.add_argument("--output", required=True, type=Path)
    fetch_parser.add_argument("--workers", default=4, type=int)
    export_parser = commands.add_parser("export")
    export_parser.add_argument("--input", required=True, type=Path)
    export_parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.command == "fetch":
        fetch(args.cache, args.output, args.workers)
    else:
        export(args.input, args.output)


if __name__ == "__main__":
    main()
