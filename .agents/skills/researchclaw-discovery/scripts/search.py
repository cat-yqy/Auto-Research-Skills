"""Collect a bounded page per query/source, or merge local paper exports. Standard library only."""

import argparse
import hashlib
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path


def fetch(url, params=None, headers=None):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(
        url, headers={"User-Agent": "ResearchClawCodex/1.0", **(headers or {})}
    )
    for attempt in range(2):
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            delay = error.headers.get("Retry-After", "2")
            if (
                attempt == 0
                and error.code in (429, 502, 503, 504)
                and delay.isdigit()
                and int(delay) <= 10
            ):
                time.sleep(max(1, int(delay)))
                continue
            raise ValueError(f"HTTP {error.code}") from None


def openalex(query, limit):
    params = {"search": query, "per_page": limit}
    if key := os.getenv("OPENALEX_API_KEY"):
        params["api_key"] = key
    works = json.loads(fetch("https://api.openalex.org/works", params))["results"]
    for w in works:
        words = sorted(
            (pos, word)
            for word, positions in (w.get("abstract_inverted_index") or {}).items()
            for pos in positions
        )
        yield {
            "title": w.get("display_name"),
            "authors": [a["author"]["display_name"] for a in w["authorships"]],
            "year": w.get("publication_year"),
            "doi": w.get("doi"),
            "url": w.get("id"),
            "abstract": " ".join(word for pos, word in words),
        }


def semantic_scholar(query, limit):
    headers = {"x-api-key": key} if (key := os.getenv("S2_API_KEY")) else {}
    params = {"query": query, "limit": limit, "fields": "title,authors,year,abstract,externalIds,url"}
    papers = json.loads(
        fetch("https://api.semanticscholar.org/graph/v1/paper/search", params, headers)
    )["data"]
    for p in papers:
        ids = p.get("externalIds") or {}
        yield {
            "title": p["title"],
            "authors": [a["name"] for a in p["authors"]],
            "year": p.get("year"),
            "doi": ids.get("DOI"),
            "arxiv": ids.get("ArXiv"),
            "url": p["url"],
            "abstract": p.get("abstract"),
        }


def arxiv_records(params):
    atom = "{http://www.w3.org/2005/Atom}"
    raw = fetch("https://export.arxiv.org/api/query", params)
    for item in ET.fromstring(raw).findall(atom + "entry"):
        url = item.findtext(atom + "id", "")
        if "/abs/" not in url:
            raise ValueError("arXiv returned a non-paper feed entry")
        yield {
            "title": item.findtext(atom + "title"),
            "authors": [a.text for a in item.findall(atom + "author/" + atom + "name")],
            "year": item.findtext(atom + "published", "")[:4],
            "doi": item.findtext("{http://arxiv.org/schemas/atom}doi"),
            "arxiv": url.split("/abs/")[-1],
            "url": url,
            "abstract": item.findtext(atom + "summary"),
        }


def arxiv(query, limit):
    return arxiv_records({"search_query": "all:" + query, "max_results": limit})


BACKENDS = {"openalex": openalex, "semantic_scholar": semantic_scholar, "arxiv": arxiv}


def normalize(s):
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", str(s or "")).casefold()))


def doi_key(value):
    return re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", (value or "").strip().lower())


def add(records, paper, hit):
    title = " ".join((paper.get("title") or "").split())
    if not title or not any(paper.get(k) for k in ("doi", "arxiv", "url")):
        raise ValueError(
            "Paper needs a title and DOI, arXiv ID or retrievable URL/local path (url field)"
        )
    paper = {**paper, "title": title}
    doi = doi_key(paper.get("doi"))
    preprint = re.sub(r"v\d+$", "", (paper.get("arxiv") or "").strip().lower())
    paper.update(doi=doi, arxiv=preprint)
    authors = paper.get("authors") or []
    if not isinstance(authors, list) or not all(isinstance(a, str) for a in authors):
        raise ValueError("authors must be a list of names")
    paper["authors"] = authors
    similar = []
    for old in records:
        same_url = paper.get("url") and paper["url"] == old.get("url")
        if (doi and doi == old["doi"]) or (preprint and preprint == old["arxiv"]) or same_url:
            similar = [old]
            break
        if doi and old["doi"] and doi != old["doi"]:
            continue
        if (
            normalize(title) == normalize(old["title"])
            and paper.get("year")
            and str(paper["year"]) == str(old.get("year"))
            and authors
            and old["authors"]
            and normalize(authors[0]) == normalize(old["authors"][0])
        ):
            similar.append(old)
    hits = list(paper.get("hits") or []) + [hit]
    if len(similar) == 1:
        old = similar[0]
        old["hits"].extend(h for h in hits if h not in old["hits"])
        for key in ("doi", "arxiv", "abstract", "authors", "year"):
            if not old.get(key) and paper.get(key):
                old[key] = paper[key]
        return
    identity = doi or preprint or paper["url"]
    key = paper.get("id") or "w-" + hashlib.sha256(identity.encode()).hexdigest()[:16]
    if any(old["id"] == key for old in records):
        raise ValueError(f"Conflicting paper ID {key}. Reconcile versions in the source export.")
    records.append({**paper, "id": key, "source": paper.get("source") or hit["source"], "hits": hits})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", action="append", default=[])
    parser.add_argument("--sources", choices=BACKENDS, nargs="+", default=list(BACKENDS))
    parser.add_argument("--limit", type=int, default=12, help="Hits per query per source, 1–50")
    parser.add_argument("--import-jsonl", type=Path, action="append", default=[])
    parser.add_argument(
        "--out", type=Path, required=True, help="Directory for new candidates.jsonl and search_log.json"
    )
    args = parser.parse_args()
    if not 1 <= args.limit <= 50 or not (args.import_jsonl or args.query):
        parser.error("Supply a query or local JSONL export, with limit between 1 and 50")
    args.out.mkdir(parents=True, exist_ok=True)
    report, candidates = args.out / "search_log.json", args.out / "candidates.jsonl"
    if report.exists() or candidates.exists():
        parser.exit(
            1, "Search output already exists. Use a fresh batch directory and import earlier results.\n"
        )
    records, logs = [], []
    try:
        for path in args.import_jsonl:
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if line.strip():
                    add(
                        records,
                        json.loads(line),
                        {"source": "import", "file": str(path), "line": number},
                    )
        for query in args.query:
            for source in args.sources:
                hit = {"source": source, "query": query, "time": datetime.now(timezone.utc).isoformat()}
                try:
                    batch = list(BACKENDS[source](query, args.limit))
                    for paper in batch:
                        if paper.get("title"):
                            add(records, paper, hit)
                    logs.append({**hit, "hits": len(batch), "status": "ok"})
                except (OSError, ValueError, KeyError, TypeError, ET.ParseError) as error:
                    logs.append({**hit, "status": "error", "error": str(error)})
                if source == "arxiv" and len(args.query) > 1:
                    time.sleep(3)
        with report.open("x", encoding="utf-8") as f:
            json.dump(
                {"queries": logs, "imports": list(map(str, args.import_jsonl)), "unique": len(records)},
                f,
                indent=2,
                ensure_ascii=False,
            )
        if not records:
            parser.exit(1, f"No candidates. Inspect {report} for empty results or source errors.\n")
        with candidates.open("x", encoding="utf-8") as f:
            for paper in records:
                f.write(json.dumps(paper, ensure_ascii=False) + "\n")
    except (OSError, ValueError, TypeError, AttributeError) as error:
        sys.exit(f"search: {error}")
    print(f"{len(records)} candidates written to {candidates}. Source outcomes: {report}")


if __name__ == "__main__":
    main()
