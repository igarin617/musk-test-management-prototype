"""Independent aggregation rules for test progress and defects."""
from collections import Counter, defaultdict
from datetime import date

EMPTY = "未設定"
TEST_FIELDS = ("Test ID", "Team", "Phase", "Planned Date", "Actual Date", "Test Result", "Status")
DEFECT_FIELDS = ("Bug ID", "Team", "Detection Phase", "Severity", "Status", "Due Date")
RESULTS = {
    "ok": "OK", "pass": "OK", "ng": "NG", "fail": "NG",
    "保": "保留", "保留": "保留", "hold": "保留", "on hold": "保留",
    "-": "-", "未": "未", "外": "外",
}
DONE = {"done", "完了", "解決済", "解決済み", "closed", "resolved"}
ACTIVE = {"in progress", "対応中"}
MAJOR = {"重大", "critical"}


def field(row, name):
    return (row["fields"].get(name) or "").strip()


def category(row, name):
    return field(row, name) or EMPTY


def day(row, name):
    value = field(row, name)
    return date.fromisoformat(value) if value else None


def result(row):
    value = field(row, "Test Result")
    return RESULTS.get(value.casefold(), "その他" if value else EMPTY)


def filters(rows, selected, assignees=()):
    return [
        row for row in rows
        if all(not choices or category(row, name) in choices for name, choices in selected.items())
        and (not assignees or set(assignees).intersection(row["assignees"] or (EMPTY,)))
    ]


def group(rows, *names):
    grouped = defaultdict(list)
    for row in rows:
        grouped[tuple(category(row, name) for name in names)].append(row)
    return sorted(grouped.items())


def ratio(numerator, denominator):
    return round(numerator * 100 / denominator, 1) if denominator else None


def test_summary(rows, cutoff):
    planned = executed = planned_executed = 0
    results = Counter()
    for row in rows:
        plan, actual, outcome = day(row, "Planned Date"), day(row, "Actual Date"), result(row)
        is_planned = plan is not None and plan <= cutoff
        is_executed = actual is not None and actual <= cutoff and outcome in {"OK", "NG"}
        planned += is_planned
        executed += is_executed
        planned_executed += is_planned and is_executed
        results[outcome] += 1
    return {
        "総テスト件数": len(rows), "予定実施件数": planned, "実施済件数": executed,
        "未実施件数": len(rows) - executed, "全体実施率": ratio(executed, len(rows)),
        "計画達成率": ratio(planned_executed, planned), "OK": results["OK"],
        "NG": results["NG"], "保留": results["保留"],
    }


def test_issues(rows, project_rows):
    ids = Counter(field(row, "Test ID") for row in project_rows)
    warnings = []
    for row in rows:
        test_id, actual, outcome = field(row, "Test ID"), day(row, "Actual Date"), result(row)
        flags = []
        if not test_id:
            flags.append("Test ID 未設定")
        elif ids[test_id] > 1:
            flags.append("Test ID 重複")
        if not field(row, "Planned Date"):
            flags.append("予定日未設定")
        if (actual is None and outcome in {"OK", "NG"}) or (actual and outcome in {EMPTY, "未", "-"}):
            flags.append("実施日と結果の不整合")
        if field(row, "Status").casefold() in DONE and not (actual and outcome in {"OK", "NG"}):
            flags.append("Done だが実施済条件を満たさない")
        if outcome == "その他":
            flags.append("集計マッピングにない試験結果")
        if not field(row, "Team") or not field(row, "Phase"):
            flags.append("チームまたは工程が未設定")
        if flags:
            warnings.append((row, "、".join(flags)))
    return warnings


def defect_flags(row, today):
    status = field(row, "Status").casefold()
    due = day(row, "Due Date")
    closed = status in DONE
    return {
        "未解決件数": not closed,
        "対応中件数": status in ACTIVE,
        "重大未解決件数": not closed and field(row, "Severity").casefold() in MAJOR,
        "期限超過件数": not closed and due is not None and due < today,
        "解決済件数": closed,
    }


def defect_summary(rows, today):
    summary = dict.fromkeys(("総故障件数", "未解決件数", "対応中件数", "重大未解決件数", "期限超過件数", "解決済件数"), 0)
    summary["総故障件数"] = len(rows)
    for row in rows:
        for metric, flag in defect_flags(row, today).items():
            summary[metric] += flag
    return summary


def defect_issues(rows):
    warnings = []
    for row in rows:
        flags = []
        status = field(row, "Status").casefold()
        if (status in DONE) != (row["state"] == "CLOSED"):
            flags.append("Projects の完了状態と Issue の状態が不一致")
        if not status:
            flags.append("Status 未設定")
        if not field(row, "Team") or not field(row, "Detection Phase"):
            flags.append("チームまたは検出工程が未設定")
        if not field(row, "Severity"):
            flags.append("Severity 未設定")
        if flags:
            warnings.append((row, "、".join(flags)))
    return warnings
