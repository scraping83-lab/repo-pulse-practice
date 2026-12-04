import json
import os
from datetime import datetime, timezone

import requests

TOKEN = os.environ["GH_TOKEN"]
OWNER, REPO = os.environ["GH_REPO"].split("/")
API = f"https://api.github.com/repos/{OWNER}/{REPO}"
HEADERS = {"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json"}
FMT = "%Y-%m-%dT%H:%M:%SZ"
os.makedirs("docs/data", exist_ok=True)


def get(path, **params):
    response = requests.get(API + path, headers=HEADERS, params=params)
    response.raise_for_status()
    return response.json()


def minutes_between(start, end):
    return (datetime.strptime(end, FMT) - datetime.strptime(start, FMT)).total_seconds() / 60


runs = get("/actions/runs", per_page=100)["workflow_runs"]
minutes = sum(
    max(1, minutes_between(r["run_started_at"], r["updated_at"]))
    for r in runs
    if r["status"] == "completed" and r.get("run_started_at")
)
report = {
    "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    "runs": len(runs),
    "minutes": round(minutes, 1),
}
# ---- EDIT 1: cost per workflow ----
RATE_PER_MINUTE = 0.008
per_workflow = {}
for run in runs:
    if run["status"] == "completed" and run.get("run_started_at"):
        entry = per_workflow.setdefault(run["name"], {"runs": 0, "minutes": 0.0})
        entry["runs"] += 1
        entry["minutes"] += max(1, minutes_between(run["run_started_at"], run["updated_at"]))
report["cost_usd"] = round(minutes * RATE_PER_MINUTE, 2)
report["workflows"] = [
    {"workflow": name, "runs": entry["runs"], "minutes": round(entry["minutes"], 1), "cost": round(entry["minutes"] * RATE_PER_MINUTE, 2)}
    for name, entry in sorted(per_workflow.items())
]
# ---- EDIT 2: issues and pull requests ----
now = datetime.now(timezone.utc).replace(tzinfo=None)
issues = [i for i in get("/issues", state="open", per_page=100) if "pull_request" not in i]
ages = [(now - datetime.strptime(i["created_at"], FMT)).days for i in issues]
merged = [p for p in get("/pulls", state="closed", per_page=100) if p.get("merged_at")]
merge_hours = [
    (datetime.strptime(p["merged_at"], FMT) - datetime.strptime(p["created_at"], FMT)).total_seconds() / 3600
    for p in merged
]
report["open_issues"] = len(issues)
report["median_issue_age_days"] = sorted(ages)[len(ages) // 2] if ages else 0
report["merged_prs"] = len(merged)
report["median_merge_hours"] = round(sorted(merge_hours)[len(merge_hours) // 2], 1) if merge_hours else 0
# ---- EDIT 3: history and chart ----
history_path = "docs/data/history.json"
history = json.load(open(history_path)) if os.path.exists(history_path) else []
history = history[-29:] + [{"at": report["generated_at"], "minutes": report["minutes"], "cost": report["cost_usd"]}]
json.dump(history, open(history_path, "w"), indent=2)

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(8, 3))
ax.plot([h["at"] for h in history], [h["minutes"] for h in history], marker="o")
ax.set_ylabel("minutes")
fig.autofmt_xdate()
fig.savefig("docs/chart.png", dpi=120)

with open("docs/data/report.json", "w") as handle:
    json.dump(report, handle, indent=2)
print(f"{report['runs']} runs, {report['minutes']} minutes, ${report['cost_usd']}")
