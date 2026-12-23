"""An offline discovery adapter for one operator-approved company directory.

Try: uv run --locked python -m examples.partner_directory examples/partners.csv "US design studios"
The operator supplies an open stream. No HTTP input can choose a file.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
from pathlib import Path
from typing import TextIO

from pydantic import ValidationError

from engine.crm import Lead
from engine.sources import SourceError, parse_icp, score_lead

FIELDS = ("name", "domain", "country", "industry", "employees", "description")


def discover(query: str, *, stream: TextIO, limit: int = 10) -> list[dict]:
    """Match the result shape of engine.sources.discover without making requests."""
    if type(limit) is not int or not 1 <= limit <= 30:
        raise SourceError("Choose between 1 and 30 companies.")
    text = stream.read(1_000_001)
    if len(text) > 1_000_000:
        raise SourceError("Choose a smaller directory.")
    criteria = parse_icp(query)
    domains = {}
    reader = csv.DictReader(io.StringIO(text), strict=True)
    try:
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise SourceError("Use the column names in examples/partners.csv in their original order.")
        for number, row in enumerate(reader, 2):
            if number > 5001 or None in row or None in row.values():
                raise SourceError("Use up to 5,000 rows with the same columns.")
            row["employees"] = row["employees"].strip() or None
            lead = Lead.model_validate(row)
            candidate = {
                "company": lead.name,
                "domain": lead.domain,
                "website": "https://" + lead.domain,
                "source": f"Partner directory record {number}",
                "country": lead.country,
                "industry": lead.industry,
                "employees": lead.employees,
                "description": lead.description,
                "provider": "directory",
            }
            candidate.update(score_lead(candidate, criteria))
            existing = domains.get(lead.domain)
            if not existing or candidate["score"] > existing["score"]:
                domains[lead.domain] = candidate
    except (ValidationError, csv.Error):
        raise SourceError(f"Check the directory at line {reader.line_num}.") from None
    return sorted(domains.values(), key=lambda item: (-item["score"], item["domain"]))[:limit]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("query")
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args()
    try:
        with args.file.open("r", encoding="utf-8-sig", newline="") as source:
            print(json.dumps(discover(args.query, stream=source, limit=args.limit), indent=2))
    except (OSError, UnicodeError, SourceError) as exc:
        parser.error(str(exc) if isinstance(exc, SourceError) else "Cannot read this UTF-8 directory.")
