"""Build a local report using GitHub Project items and optional day-by-day targets."""
import argparse
import csv
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parent.parent
FIELDS = {
    "team": "Team", "phase": "Phase", "detectionPhase": "Detection Phase",
    "testId": "Test ID", "planned": "Planned Date", "actual": "Actual Date",
    "result": "Test Result", "severity": "Severity", "due": "Due Date",
}
JST = timezone(timedelta(hours=9), "JST")

FIELD_QUERY = " ".join(
    f"""{alias}: fieldValueByName(name: "{name}") {{
      ... on ProjectV2ItemFieldDateValue {{ date }}
      ... on ProjectV2ItemFieldTextValue {{ text }}
      ... on ProjectV2ItemFieldSingleSelectValue {{ name }}
    }}"""
    for alias, name in FIELDS.items()
)
QUERY = """
query($login: String!, $number: Int!, $endCursor: String) {
  OWNER(login: $login) {
    projectV2(number: $number) {
      title
      items(first: 50, after: $endCursor) {
        pageInfo { hasNextPage endCursor }
        nodes {
          FIELD_QUERY
          content {
            ... on Issue {
              id number title url createdAt closedAt
              labels(first: 100) { nodes { name } }
            }
          }
        }
      }
    }
  }
}
""".replace("FIELD_QUERY", FIELD_QUERY)


def read_project(owner, number, owner_type):
    result = subprocess.run(
        ["gh", "api", "graphql", "--paginate", "--slurp",
         "-f", "query=" + QUERY.replace("OWNER", owner_type),
         "-f", "login=" + owner, "-F", f"number={number}"],
        check=True, capture_output=True, encoding="utf-8",
    )
    records = []
    for page in json.loads(result.stdout):
        project = (page["data"].get(owner_type) or {}).get("projectV2")
        if not project:
            raise ValueError(f"Project {owner}/{number} を取得できません。")
        records.extend(project["items"]["nodes"])
    return records


def local_day(timestamp):
    return datetime.fromisoformat(timestamp.replace("Z", "+00:00")).astimezone(JST).date().isoformat() if timestamp else None


def normalize(test_items, defect_items, bug_label):
    tests, defects, warnings = [], [], []
    test_ids, defect_ids = set(), set()
    missing_plan = missing_actual = missing_fields = 0
    known_results = {"pass": "OK", "ok": "OK", "fail": "NG", "ng": "NG"}
    distinct_classification = defect_items is not test_items
    records = [(item, "test") for item in test_items]
    if distinct_classification:
        records.extend((item, "defect") for item in defect_items)

    for item, source in records:
        issue = item.get("content") or {}
        if not issue.get("id"):
            continue
        fields = {alias: next(iter(item.get(alias, {}).values()), None)
                  if item.get(alias) else None for alias in FIELDS}
        labels = {node["name"].casefold() for node in issue["labels"]["nodes"]}
        defect = source == "defect" or (not distinct_classification and bug_label.casefold() in labels)
        team = fields["team"] or "未設定"
        phase = (fields["detectionPhase"] if defect else None) or fields["phase"] or "未設定"
        if defect:
            if issue["id"] in defect_ids:
                continue
            defect_ids.add(issue["id"])
            if "未設定" in (team, phase) or not fields["severity"]:
                missing_fields += 1
            defects.append(dict(team=team, phase=phase, title=issue["title"], number=issue["number"],
                                url=issue["url"], opened=local_day(issue["createdAt"]),
                                closed=local_day(issue["closedAt"]), severity=fields["severity"] or "未設定",
                                due=fields["due"]))
            continue

        test_id = fields["testId"]
        if not test_id or (fields["result"] or "").strip() in {"外", "対象外"}:
            continue
        if test_id in test_ids:
            raise ValueError(f"重複する Test ID があります。{test_id}")
        test_ids.add(test_id)
        outcome = known_results.get((fields["result"] or "").strip().casefold())
        if not fields["planned"]:
            missing_plan += 1
        if outcome and not fields["actual"]:
            missing_actual += 1
        if "未設定" in (team, phase):
            missing_fields += 1
        tests.append(dict(team=team, phase=phase, planned=fields["planned"],
                          actual=fields["actual"] if outcome else None, result=outcome or fields["result"]))

    for count, label in [(missing_plan, "予定日なしの試験"), (missing_actual, "OK/NGで実施日なしの試験"),
                         (missing_fields, "チーム・工程・故障重大度の未設定")]:
        if count:
            warnings.append(f"{label} {count} 件")
    if not tests:
        warnings.append("Test ID のある試験が0件です。対象Projectとフィールド名を確認してください。")
    warnings.append("過去期間も現時点のフィールド値と最終クローズ日で再集計します。")
    return tests, defects, warnings


def read_plans(path):
    rows, seen = [], set()
    with path.open(encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            team, phase = row["team"].strip(), row["phase"].strip()
            day = date.fromisoformat(row["date"]).isoformat()
            baseline, current = int(row["baseline"]), int(row["current"])
            record = (team, phase, day)
            if not team or not phase or min(baseline, current) < 0 or record in seen:
                raise ValueError(f"日別目標が不正または重複しています。{record}")
            seen.add(record)
            rows.append(dict(team=team, phase=phase, date=day, baseline=baseline, current=current))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--owner", default="igarin617")
    parser.add_argument("--owner-type", choices=["user", "organization"], default="user")
    parser.add_argument("--project", type=int, default=4)
    parser.add_argument("--defect-project", type=int, default=5, help="Use the test project number for shared Projects.")
    parser.add_argument("--bug-label", default="bug")
    parser.add_argument("--plans", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    args = parser.parse_args()

    test_items = read_project(args.owner, args.project, args.owner_type)
    defect_items = test_items
    if args.defect_project and args.defect_project != args.project:
        defect_items = read_project(args.owner, args.defect_project, args.owner_type)
    tests, defects, warnings = normalize(test_items, defect_items, args.bug_label)
    plans = read_plans(args.plans) if args.plans else []
    data = dict(source=f"GitHub Projects · {args.owner} #{args.project}", asOf=datetime.now(JST).date().isoformat(),
                tests=tests, defects=defects, warnings=warnings, planMode=bool(plans), plans=plans)
    args.output.mkdir(parents=True, exist_ok=True)
    for name in ["index.html", "style.css", "dashboard.js"]:
        shutil.copyfile(ROOT / "site" / name, args.output / name)
    (args.output / "data.js").write_text(
        "window.DASHBOARD_DATA = " + json.dumps(data, ensure_ascii=True) + ";\n", encoding="utf-8",
    )
    print(f"Generated dashboard for {len(tests)} tests and {len(defects)} defects.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.stderr.strip() or "GitHub API の取得に失敗しました。")
    except (OSError, ValueError, KeyError) as error:
        raise SystemExit(str(error))