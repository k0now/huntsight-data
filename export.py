"""Exports CrUX origins ranked below the top 1M into small sharded files.

Each site goes to shard sha256(site)[:3] (4096 shards). A shard is a gzipped
text file: a "#YYYYMM" line, then "site,rank" lines sorted by site, where site
is the host without "www." and rank is 5, 10 or 50 (top 5M, 10M, 50M).
"""

import argparse
import gzip
import json
import shutil
import urllib.request
from datetime import date
from pathlib import Path

from google.cloud import bigquery

SQL = r"""
WITH sites AS (
  SELECT REGEXP_REPLACE(NET.HOST(origin), r'^www\.', '') AS site,
         MIN(experimental.popularity.rank) AS rank
  FROM `chrome-ux-report.experimental.global`
  WHERE yyyymm = @month AND experimental.popularity.rank > 1000000
  GROUP BY site
)
SELECT SUBSTR(TO_HEX(SHA256(site)), 1, 3) AS shard,
       STRING_AGG(CONCAT(site, ',', CAST(DIV(rank, 1000000) AS STRING)), '\n' ORDER BY site) AS body,
       COUNT(*) AS n
FROM sites
WHERE site IS NOT NULL
GROUP BY shard
"""

# The top 1M list is published a few days after a CrUX release; use it as the
# cheap signal that a month is out instead of scanning the BigQuery table.
RELEASED = "https://raw.githubusercontent.com/zakird/crux-top-lists/main/data/global/{}.csv.gz"
MAX_BYTES = 200 * 10**9


def next_month(yyyymm):
    y, m = divmod(yyyymm, 100)
    return (y + 1) * 100 + 1 if m == 12 else yyyymm + 1


def released(yyyymm):
    req = urllib.request.Request(RELEASED.format(yyyymm), method="HEAD")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status == 200
    except Exception:
        return False


def latest_released(after):
    month, today = after, date.today()
    found = None
    while True:
        month = next_month(month)
        if month > today.year * 100 + today.month:
            return found
        if released(month):
            found = month


def export(month, out):
    client = bigquery.Client()
    config = bigquery.QueryJobConfig(
        query_parameters=[bigquery.ScalarQueryParameter("month", "INT64", month)],
        maximum_bytes_billed=MAX_BYTES,
    )
    job = client.query(SQL, job_config=config)
    rows = list(job.result(page_size=64))
    print(f"{month}: {sum(r.n for r in rows)} sites, {job.total_bytes_processed / 1e9:.1f} GB scanned")

    if out.exists():
        shutil.rmtree(out)
    (out / "shards").mkdir(parents=True)
    for r in rows:
        data = f"#{month}\n{r.body}\n".encode()
        (out / "shards" / f"{r.shard}.gz").write_bytes(gzip.compress(data, 9, mtime=0))
    (out / "meta.json").write_text(json.dumps({"month": month, "sites": sum(r.n for r in rows)}) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("out"))
    ap.add_argument("--current", type=int, default=0, help="month already published (YYYYMM)")
    ap.add_argument("--month", type=int, help="export this month instead of the latest new one")
    args = ap.parse_args()

    month = args.month or latest_released(args.current or 202501)
    if not month or month <= args.current and not args.month:
        print("No new month")
        return
    export(month, args.out)


if __name__ == "__main__":
    main()
