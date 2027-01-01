"""Nightly updater for the portfolio.

Reads my practice repos and writes data.json for the page:
  - commits per day (IST) and the latest commits, from the git history
  - every LeetCode problem and cold redo, from the daily problems_list.md files
  - titles and topic tags for problem numbers, cached in scripts/state.json
  - mistakes marked "Show: yes" in the nightly notes

Uses only the standard library. Run from the repo root:  python scripts/update_data.py
If a source fails, that part of the previous data.json is kept and a warning is printed.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

# ---------------------------------------------------------------- settings
PLAN_START = date(2026, 11, 29)          # day 1
PLAN_WEEKS = 17
ACCOUNTS = ["kukganesh", "GaneshKotyala"]
KNOWN_REPOS = [                          # always read, even if the repo list can't be fetched
    ("GaneshKotyala", "python-week1"),
    ("kukganesh", "python-week2"),
    ("kukganesh", "python-week3"),
    ("kukganesh", "expense-tracker-api"),
]
SKIP_REPOS = {"kukganesh.github.io"}     # the site itself: its commits aren't practice
LATEST_COUNT = 5
DATASET_URL = "https://raw.githubusercontent.com/Zanger67/leetcode-question-data/main/data/leetcode.json"
LEETCODE_GRAPHQL = "https://leetcode.com/graphql"

IST = timezone(timedelta(hours=5, minutes=30))
DAY_ENDS_AT = 4                          # a "day" runs to 4 am IST, so late-night work counts to the day before
ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "data.json"
STATE_FILE = ROOT / "scripts" / "state.json"

warnings = []


def warn(msg):
    warnings.append(msg)
    # "::warning::" shows up as an annotation on the GitHub Actions run
    print(f"::warning::{msg}" if os.environ.get("GITHUB_ACTIONS") else f"warning: {msg}")


def work_day(moment):
    """The date a moment counts toward: before 4 am IST it still belongs to the previous day."""
    return (moment.astimezone(IST) - timedelta(hours=DAY_ENDS_AT)).date()


def plan_date(day_number):
    return PLAN_START + timedelta(days=day_number - 1)


def http_json(url, body=None, timeout=30):
    headers = {"User-Agent": "kukganesh-portfolio-updater", "Accept": "application/json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {token}"
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp)


def git(*args, cwd=None):
    out = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True)
    return out.stdout


# ---------------------------------------------------------------- repos
def find_repos():
    repos = set(KNOWN_REPOS)
    for user in ACCOUNTS:
        try:
            page = 1
            while True:
                batch = http_json(f"https://api.github.com/users/{user}/repos?per_page=100&page={page}")
                for r in batch:
                    if not r.get("fork") and r["name"] not in SKIP_REPOS:
                        repos.add((r["owner"]["login"], r["name"]))
                if len(batch) < 100:
                    break
                page += 1
        except Exception as e:  # noqa: BLE001
            warn(f"couldn't list {user}'s repos ({e}); using the known list")
    return sorted(repos)


def clone_all(repos, workdir):
    cloned = []
    for owner, name in repos:
        dest = Path(workdir) / f"{owner}__{name}"
        try:
            # full history (for commit counts) but file contents only for the latest version
            git("clone", "--quiet", "--filter=blob:none", f"https://github.com/{owner}/{name}.git", str(dest))
            cloned.append((owner, name, dest))
        except subprocess.CalledProcessError as e:
            warn(f"couldn't clone {owner}/{name}: {e.stderr.strip()}")
    return cloned


# ---------------------------------------------------------------- commits
def read_commits(cloned):
    per_day, everything = {}, []
    for owner, name, path in cloned:
        log = git("log", "--format=%H%x1f%aI%x1f%an%x1f%s", cwd=path)
        for line in log.splitlines():
            sha, when, author, subject = line.split("\x1f", 3)
            if author.endswith("[bot]"):
                continue
            moment = datetime.fromisoformat(when).astimezone(IST)
            if work_day(moment) < PLAN_START:
                continue
            key = work_day(moment).isoformat()
            per_day[key] = per_day.get(key, 0) + 1
            everything.append({"sha": sha[:7], "message": subject, "repo": name, "date": moment.isoformat()})
    everything.sort(key=lambda c: c["date"], reverse=True)
    return dict(sorted(per_day.items())), everything[:LATEST_COUNT]


# ---------------------------------------------------------------- problems
LIST_NAME = re.compile(r"problems?_?list\.md$", re.I)
DAY_DIR = re.compile(r"^day(\d+)$", re.I)
# "# 1. 1456 redo", "# 2 . 724 redo", "# 3. 20(redo)", "# 4. 567 | Fixed window | redo later"
EMPTY_ITEM = re.compile(r"^\s*#\s*\d+\s*\.\s*$")  # "# 6." with nothing after it; "# 56" (no dot) is reported, not skipped
LINE = re.compile(r"^\s*#\s*\d+\s*\.\s*(\d+)\s*(\(?\s*redo\s*\)?)?\s*(.*)$", re.I)


def read_problem_lists(cloned):
    entries = []  # (date, number, is_redo, pattern or None, redo_later)
    for owner, name, path in cloned:
        for day_dir in path.iterdir():
            m = DAY_DIR.match(day_dir.name)
            if not (m and day_dir.is_dir()):
                continue
            day = int(m.group(1))
            for f in day_dir.rglob("*.md"):
                if not LIST_NAME.search(f.name):
                    continue
                for raw in f.read_text(encoding="utf-8").splitlines():
                    if not raw.strip() or EMPTY_ITEM.match(raw):
                        continue  # blank line, or a numbered line left empty like "# 6. "
                    lm = LINE.match(raw)
                    if not lm:
                        warn(f"{name}/{f.relative_to(path)}: couldn't read the line {raw.strip()!r}")
                        continue
                    num, is_redo, rest = int(lm.group(1)), bool(lm.group(2)), lm.group(3)
                    parts = [p.strip() for p in rest.split("|") if p.strip()]
                    redo_later = any(p.lower() == "redo later" for p in parts)
                    pattern = next((p for p in parts if p.lower() != "redo later"), None)
                    entries.append((plan_date(day), num, is_redo, pattern, redo_later))
    return entries


# ---------------------------------------------------------------- titles and tags
def lookup_titles(numbers, state):
    titles = state.setdefault("titles", {})
    missing = [n for n in numbers if str(n) not in titles]
    if not missing:
        return
    found = {}
    try:  # 1) a public copy of LeetCode's full problem list, refreshed weekly on GitHub
        data = http_json(DATASET_URL, timeout=60)
        for q in data["data"]["problemsetQuestionList"]["questions"]:
            n = int(q["frontendQuestionId"])
            if n in missing:
                found[n] = {"title": q["title"], "slug": q["titleSlug"], "tags": [t["name"] for t in q.get("topicTags") or []]}
    except Exception as e:  # noqa: BLE001
        warn(f"problem dataset unavailable ({e})")
    for n in [n for n in missing if n not in found]:
        try:  # 2) LeetCode itself, searching by number
            q = {"query": "query($k:String){problemsetQuestionList:questionList(categorySlug:\"\",limit:5,skip:0,"
                          "filters:{searchKeywords:$k}){data{questionFrontendId title titleSlug topicTags{name}}}}",
                 "variables": {"k": str(n)}}
            for item in http_json(LEETCODE_GRAPHQL, q)["data"]["problemsetQuestionList"]["data"]:
                if int(item["questionFrontendId"]) == n:
                    found[n] = {"title": item["title"], "slug": item["titleSlug"], "tags": [t["name"] for t in item["topicTags"]]}
        except Exception as e:  # noqa: BLE001
            warn(f"LeetCode lookup for #{n} failed ({e})")
    for n, info in found.items():
        titles[str(n)] = info
    for n in missing:
        if n not in found:
            warn(f"no title found for #{n}; it shows by number only")


# LeetCode tag -> my pattern name, used until I write my own on the line
TAG_TO_PATTERN = [
    ("Sliding Window", "Sliding window"), ("Two Pointers", "Two pointers"), ("Prefix Sum", "Prefix sums"),
    ("Binary Search", "Binary search"), ("Stack", "Stack"), ("Monotonic Stack", "Stack"),
    ("Hash Table", "Hashmaps and sets"), ("Linked List", "Linked lists"), ("Tree", "Trees"),
    ("Graph", "Graphs"), ("Dynamic Programming", "Dynamic programming"), ("Greedy", "Greedy"),
    ("Heap (Priority Queue)", "Heaps"), ("Sorting", "Sorting"), ("String", "Strings and numbers"),
    ("Math", "Strings and numbers"),
]


def guess_pattern(tags):
    for tag, pattern in TAG_TO_PATTERN:
        if tag in tags:
            return pattern
    return tags[0] if tags else "Not sorted yet"


# ---------------------------------------------------------------- problems -> page rows
def build_problems(entries, state):
    patterns = state.setdefault("patterns", {})
    planned = state.setdefault("redoLater", {})   # number -> date the redo was planned
    first, redos = {}, {}
    for when, num, is_redo, pattern, redo_later in sorted(entries):
        if pattern:
            patterns[str(num)] = pattern           # my own name wins from now on
        if redo_later:
            planned[str(num)] = when.isoformat()
        if is_redo:
            redos.setdefault(num, []).append(when.isoformat())
        elif num in first:
            warn(f"#{num} is listed as new on {first[num]} and again on {when}; keeping the first")
        else:
            first[num] = when.isoformat()
    for num in redos:
        if num not in first:
            warn(f"#{num} has a redo but no first solve; using its earliest redo as the first date")
            first[num] = redos[num].pop(0)

    lookup_titles(sorted(first), state)
    rows = []
    for num, day in first.items():
        info = state["titles"].get(str(num), {})
        own = patterns.get(str(num))
        done = redos.get(num, [])
        last = max([day, *done])
        rows.append({
            "num": num,
            "title": info.get("title", ""),
            "slug": info.get("slug", ""),
            "pattern": own or guess_pattern(info.get("tags", [])),
            "patternGuessed": own is None,
            "first": day,
            "redos": done,
            "redoLater": planned.get(str(num), "") >= last,
        })
    rows.sort(key=lambda r: (r["first"], r["num"]))
    return rows


# ---------------------------------------------------------------- mistakes
NOTES_NAME = re.compile(r"^day(\d+)\D.*\.md$", re.I)


def split_row(line):
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    return cells


def read_mistakes(cloned):
    found = []
    for owner, name, path in cloned:
        notes_dir = path / "notes"
        if not notes_dir.is_dir():
            continue
        for f in sorted(notes_dir.glob("*.md")):
            m = NOTES_NAME.match(f.name)
            if not m:
                continue
            day = int(m.group(1))
            lines = f.read_text(encoding="utf-8").splitlines()
            in_section, header = False, None
            for line in lines:
                if line.startswith("#"):
                    in_section, header = ("mistake" in line.lower()), None
                    continue
                if not in_section or not line.strip().startswith("|"):
                    continue
                cells = split_row(line)
                if header is None:
                    header = [c.lower() for c in cells]
                    continue
                if set("".join(cells)) <= set("-: "):
                    continue  # the |---|---| line
                if "show" not in header:
                    continue  # older notes: nothing is marked to show
                row = dict(zip(header, cells))
                if row.get("show", "").lower() in ("yes", "y", "x", "true"):
                    found.append({"day": day, "mistake": row.get("mistake", ""), "fix": row.get("fix", ""), "show": True})
    found.sort(key=lambda r: r["day"], reverse=True)
    return found


# ---------------------------------------------------------------- main
def main():
    previous = json.loads(DATA_FILE.read_text()) if DATA_FILE.exists() else {}
    state = json.loads(STATE_FILE.read_text()) if STATE_FILE.exists() else {}
    now = datetime.now(IST)
    out = {
        "generated": now.isoformat(timespec="seconds"),
        "today": work_day(now).isoformat(),
        "plan": {"start": PLAN_START.isoformat(), "weeks": PLAN_WEEKS},
    }

    with tempfile.TemporaryDirectory() as work:
        cloned = clone_all(find_repos(), work)

        def section(key, build):
            try:
                value = build()
                out.update(value) if isinstance(value, dict) and key is None else out.__setitem__(key, value)
            except Exception as e:  # noqa: BLE001
                warn(f"{key or 'commits'} failed ({e}); keeping the previous data")
                if key is None:
                    out["commits"], out["latest"] = previous.get("commits", {}), previous.get("latest", [])
                else:
                    out[key] = previous.get(key, [])

        def commits():
            if not cloned:
                raise RuntimeError("no repos could be cloned")
            per_day, latest = read_commits(cloned)
            return {"commits": per_day, "latest": latest}

        def problems():
            if not cloned:
                raise RuntimeError("no repos could be cloned")
            return build_problems(read_problem_lists(cloned), state)

        section(None, commits)
        section("problems", problems)
        def mistakes():
            if not cloned:
                raise RuntimeError("no repos could be cloned")
            return read_mistakes(cloned)

        section("mistakes", mistakes)

    out["warnings"] = warnings
    # Only move the "generated" time when something real changed, so runs with nothing new make no commit.
    same = {k: v for k, v in out.items() if k != "generated"} == {k: v for k, v in previous.items() if k != "generated"}
    if same and "generated" in previous:
        out["generated"] = previous["generated"]
        print("nothing new since the last run")
    DATA_FILE.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    STATE_FILE.write_text(json.dumps(state, indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")

    problems = out.get("problems", [])
    print(f"{len(problems)} problems, {sum(len(p['redos']) for p in problems)} cold redos, "
          f"{sum(out.get('commits', {}).values())} commits since {PLAN_START}, "
          f"{len(out.get('mistakes', []))} mistakes to show, {len(warnings)} warnings")


if __name__ == "__main__":
    sys.exit(main())
