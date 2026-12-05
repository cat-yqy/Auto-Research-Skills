"""Look up one cited work. Identity evidence and passage-level support are recorded separately."""

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from urllib.parse import quote
from xml.etree.ElementTree import ParseError

from search import arxiv_records, doi_key, fetch, normalize, openalex, semantic_scholar


def crossref(doi):
    work = json.loads(fetch("https://api.crossref.org/works/" + quote(doi, safe="")))["message"]
    date = work.get("published", {}).get("date-parts")
    return [
        {
            "title": work["title"][0],
            "authors": [
                " ".join(filter(None, (a.get("given"), a.get("family"), a.get("name"))))
                for a in work.get("author", [])
            ],
            "year": date[0][0] if date else None,
            "doi": work["DOI"],
            "url": work.get("URL"),
        }
    ]


def datacite(doi):
    work = json.loads(fetch("https://api.datacite.org/dois/" + quote(doi, safe="")))["data"][
        "attributes"
    ]
    return [
        {
            "title": work["titles"][0]["title"],
            "authors": [a.get("name") for a in work.get("creators", [])],
            "year": work.get("publicationYear"),
            "doi": work["doi"],
            "url": work.get("url"),
        }
    ]


def lookup(title, doi="", arxiv="", year=None):
    doi = doi_key(doi)
    arxiv = re.sub(r"v\d+$", "", arxiv.strip().lower())
    routes = []
    if doi:
        routes.extend([("crossref", lambda: crossref(doi)), ("datacite", lambda: datacite(doi))])
    routes.append(("openalex", lambda: openalex(title, 3)))
    if arxiv:
        routes.append(("arxiv", lambda: arxiv_records({"id_list": arxiv, "max_results": 1})))
    routes.append(("semantic_scholar", lambda: semantic_scholar(title, 3)))
    report = {
        "expected": {"title": title, "doi": doi, "arxiv": arxiv, "year": year},
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "status": "unresolved",
        "attempts": [],
    }
    for name, retrieve in routes:
        try:
            papers = list(retrieve())
        except (OSError, ValueError, TypeError, KeyError, IndexError, ParseError) as error:
            report["attempts"].append({"source": name, "error": str(error)})
            continue
        records = []
        for item in papers:
            record = {k: item.get(k) for k in ("title", "authors", "year", "doi", "arxiv", "url")}
            record["title_match"] = normalize(title) == normalize(record["title"])
            record["year_match"] = year is None or str(year) == str(record["year"])
            record["doi_match"] = not doi or doi == doi_key(record["doi"])
            record["arxiv_match"] = not arxiv or arxiv == re.sub(
                r"v\d+$", "", (record["arxiv"] or "").lower()
            )
            records.append(record)
        report["attempts"].append({"source": name, "candidates": records})
        matches = [
            r
            for r in records
            if all(r[k] for k in ("title_match", "year_match", "doi_match", "arxiv_match"))
        ]
        if len(matches) == 1:
            report.update(status="metadata_match", matched=matches[0])
            break
        if records:
            report["status"] = "needs_review"
        # An identifier resolving to a different work is itself material evidence.
        if name in ("crossref", "datacite") and any(
            not r["title_match"] or not r["doi_match"] for r in records
        ):
            break
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--title", required=True)
    parser.add_argument("--doi", default="")
    parser.add_argument("--arxiv", default="")
    parser.add_argument("--year", type=int)
    args = parser.parse_args()
    result = lookup(args.title, args.doi, args.arxiv, args.year)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if result["status"] == "metadata_match" else 1)
