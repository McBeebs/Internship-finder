#!/usr/bin/env python3
"""Fetch internship postings from public company hiring feeds and write jobs.json.

Standard library only. Run by GitHub Actions every hour (see .github/workflows).
Each feed that fails is reported in jobs.json and keeps its previous postings,
so one flaky site never wipes your list.
"""
import json, re, time, urllib.request, urllib.error
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HEADERS = {"User-Agent": "internship-finder/1.0 (personal job watcher)", "Accept": "application/json"}
INTERN = re.compile(r"\b(intern|interns|internship|co-?op|apprentice|early career|pathways|fellowship)\b", re.I)
GRAD_ONLY = re.compile(r"\b(ph\.?d|doctoral|graduate (student|intern|research)|mba|master'?s)\b", re.I)


def get(url, tries=3):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (404, 403):  # will not fix itself by retrying
                raise
            last = e
        except Exception as e:  # network blips, bad JSON
            last = e
        time.sleep(2 * (i + 1))
    raise last


def greenhouse(tok):
    for j in get(f"https://boards-api.greenhouse.io/v1/boards/{tok}/jobs").get("jobs", []):
        yield dict(id=f"gh:{tok}:{j['id']}", title=j["title"], location=(j.get("location") or {}).get("name", ""),
                   url=j["absolute_url"], posted=j.get("first_published") or j.get("updated_at"))


def lever(tok):
    for j in get(f"https://api.lever.co/v0/postings/{tok}?mode=json"):
        posted = None
        if j.get("createdAt"):
            posted = datetime.fromtimestamp(j["createdAt"] / 1000, timezone.utc).isoformat()
        yield dict(id=f"lv:{tok}:{j['id']}", title=j["text"], location=(j.get("categories") or {}).get("location", ""),
                   url=j["hostedUrl"], posted=posted)


def ashby(tok):
    for j in get(f"https://api.ashbyhq.com/posting-api/job-board/{tok}").get("jobs", []):
        yield dict(id=f"ab:{tok}:{j['id']}", title=j["title"], location=j.get("location", ""),
                   url=j.get("jobUrl"), posted=j.get("publishedAt"))


FETCHERS = {"greenhouse": greenhouse, "lever": lever, "ashby": ashby}


def relevance(title, terms):
    t = title.lower()
    return sum(w for k, w in terms.items() if k in t)


def is_internship(title):
    return bool(INTERN.search(title))


def run(config, previous, now):
    terms = config["terms"]
    prev_jobs = {j["id"]: j for j in previous.get("jobs", [])}
    jobs, status = [], []
    for s in config["sources"]:
        co = s["company"]
        try:
            found = [dict(j, company=co) for j in FETCHERS[s["ats"]](s["token"]) if j.get("url") and is_internship(j["title"])]
            status.append({"company": co, "ok": True, "count": len(found)})
        except Exception as e:
            reason = "feed not found (check the token in sources.json)" if getattr(e, "code", 0) == 404 else str(e)[:120]
            status.append({"company": co, "ok": False, "error": reason})
            found = [j for j in prev_jobs.values() if j["company"] == co]  # keep what we had
        for j in found:
            old = prev_jobs.get(j["id"])
            j["first_seen"] = old["first_seen"] if old else now
            j["score"] = relevance(j["title"], terms)
            j["grad_only"] = bool(GRAD_ONLY.search(j["title"]))
            jobs.append(j)
    jobs.sort(key=lambda j: j["first_seen"], reverse=True)
    return jobs, status


def main():
    config = json.loads((ROOT / "sources.json").read_text())
    out_path = ROOT / "jobs.json"
    previous = json.loads(out_path.read_text()) if out_path.exists() else {}
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    jobs, status = run(config, previous, now)
    for s in status:
        print(("ok   " if s["ok"] else "FAIL ") + s["company"], s.get("count", s.get("error")))

    changed = jobs != previous.get("jobs") or status != previous.get("sources")
    if changed:
        out_path.write_text(json.dumps({"generated_at": now, "sources": status, "jobs": jobs}, indent=1) + "\n")
        print(f"wrote jobs.json with {len(jobs)} postings")
    else:
        print("no changes")

    # Alert file: only after a real first run, only for new, relevant, undergrad-friendly roles.
    old_ids = {j["id"] for j in previous.get("jobs", [])}
    fresh = [j for j in jobs if j["id"] not in old_ids and j["score"] > 0 and not j["grad_only"]]
    alert = ROOT / "new_jobs.md"
    if previous.get("generated_at") and fresh:
        lines = [f"- [{j['title']}]({j['url']}) at **{j['company']}** ({j['location'] or 'location not listed'})" for j in fresh]
        alert.write_text("\n".join(lines) + "\n")
    elif alert.exists():
        alert.unlink()


if __name__ == "__main__":
    main()
