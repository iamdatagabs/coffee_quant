#!/usr/bin/env python3
"""Fetch daily CEPEA coffee indicators through DataX and publish a public snapshot.

The API key is read only from the CI secret DATA_X_API_KEY; it is never written
into the repository or generated JSON.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

API = "https://www.piranot.com.br/datax/api/v1/agro/cepea"
OUT = Path("coffee-live.json")


def main() -> None:
    key = os.environ.get("DATA_X_API_KEY")
    if not key:
        raise SystemExit("Missing DATA_X_API_KEY repository secret.")

    url = API + "?" + urlencode({"indicador": "cafe", "limite": 5000})
    request = Request(url, headers={"X-Api-Key": key, "Accept": "application/json",
                                    "User-Agent": "CoffeeQuant/1.0"})
    with urlopen(request, timeout=30) as response:
        payload = json.load(response)

    series_out = []
    for item in payload.get("series", []):
        title = str(item.get("titulo", "")).lower()
        if "arábica" not in title and "arabica" not in title and "robusta" not in title:
            continue
        rows = []
        for row in item.get("linhas", []):
            date = row.get("data")
            brl = row.get("brl")
            usd = row.get("usd")
            if date and isinstance(brl, (int, float)) and brl > 0:
                rows.append({"date": date, "brl": brl, "usd": usd})
        rows.sort(key=lambda row: row["date"])
        if rows:
            series_out.append({
                "id": item.get("id"),
                "title": item.get("titulo"),
                "frequency": item.get("periodicidade"),
                "source_url": item.get("source_url"),
                "notes": item.get("notas", []),
                "rows": rows,
            })

    if not series_out:
        raise SystemExit("API response contained no valid Arabica/Robusta coffee rows.")

    result = {
        "dataset": "CEPEA/ESALQ-USP coffee indicators",
        "provider": "DataX PIRANOT",
        "license": payload.get("licenca", "CEPEA (CC BY-NC 4.0)"),
        "source": "CEPEA/ESALQ-USP",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "api_last_updated": payload.get("last_updated"),
        "series": series_out,
        "caveat": "Daily reference indicator, not an intraday exchange quote or a transaction offer.",
    }
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Published {sum(len(s['rows']) for s in series_out)} observations across {len(series_out)} series.")


if __name__ == "__main__":
    main()
