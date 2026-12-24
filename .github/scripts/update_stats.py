"""Refresh the graphs under the header from the GitHub API.

Run every day by .github/workflows/update-stats.yml. Saves the history to art/source/stats.json and redraws
only the stats pictures; the animated header is left alone.
"""
import datetime
import json
import os
import pathlib
import sys
import time
import urllib.request

USER = "rev4n7"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "art" / "source"))
sys.dont_write_bytecode = True
import draw  # noqa: E402


def api(path):
    request = urllib.request.Request(f"https://api.github.com/{path}",
                                     headers={"Accept": "application/vnd.github+json"})
    if os.environ.get("GH_TOKEN"):
        request.add_header("Authorization", f"Bearer {os.environ['GH_TOKEN']}")
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def owned_repos():
    repos, page = [], 1
    while True:
        batch = api(f"users/{USER}/repos?type=owner&per_page=100&page={page}")
        repos += batch
        if len(batch) < 100:
            return repos
        page += 1


def commit_dates(span=None):
    """The day of every public commit GitHub credits to USER."""
    dates = f"+author-date:{span[0]}..{span[1]}" if span else ""
    search = f"search/commits?q=author:{USER}{dates}&sort=author-date&order=asc&per_page=100&page="
    if span:
        time.sleep(2)                          # GitHub allows 30 searches a minute
    found = api(search + "1")
    if found["total_count"] > 1000:            # a search returns 1,000 results at most, so halve the span
        start, end = span or (datetime.date(2008, 1, 1), datetime.date.today() + datetime.timedelta(days=1))
        if start < end:
            middle = start + (end - start) // 2
            return commit_dates((start, middle)) + commit_dates((middle + datetime.timedelta(days=1), end))
    items = found["items"]
    for page in range(2, (min(found["total_count"], 1000) + 99) // 100 + 1):
        items += api(search + str(page))["items"]
    return [item["commit"]["author"]["date"][:10] for item in items]


def tally(names):
    return {name: names.count(name) for name in sorted(set(names))}


def main():
    repos, commits = owned_repos(), commit_dates()
    today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    history = dict(
        created=api(f"users/{USER}")["created_at"][:10],
        today=max([today] + commits),          # commits made after midnight in India are a day ahead of UTC
        repos=sorted(repo["created_at"][:10] for repo in repos),
        commits=tally(commits),
        languages=tally([repo["language"] for repo in repos if repo["language"] and not repo["fork"]]),
    )
    print(len(repos), "repos,", len(commits), "commits,", history["languages"])
    draw.STATS.write_text(json.dumps(history, indent=1) + "\n", encoding="utf-8", newline="\n")
    draw.save(draw.stats, draw.stats_phone)


if __name__ == "__main__":
    main()
