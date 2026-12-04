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
RATE_PER_MINUTE = 0.008
per_workflow ={}
for run in runs:
    if run["status"] == "completed" and run.get("run_started_at"):
        entry = per_workflow.setdefault(run["name"], {"runs":0, "minutes": 0.0 })
        entry["runs"] +=1
        entry["minutes"] += max(1, minutes_between(run["run_started_at"], run["updated_at"]))
report["cost_usd"] = round(minutes * RATE_PER_MINUTE,2)
report["workflows"] = [
    {"workflow": name, "runs": entry["runs"], "minutes": round(entry["minutes"], 1), "cost": round(entry["minutes"] * RATE_PER_MINUTE, 2)}
    for name, entry in sorted(per_workflow.items())
]
with open("docs/data/report.json", "w") as handle:
    json.dump(report, handle, indent=2)
print(f"{report['runs']} runs, {report['minutes']} minutes, ${report['cost_usd']}")
