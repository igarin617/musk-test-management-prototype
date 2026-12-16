"""MUSK Dashboard."""
import json
import os
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import streamlit as st

import metrics as m
from github_projects import GitHubProjects, ProjectError

JST = timezone(timedelta(hours=9), "JST")
CONFIG = Path(__file__).resolve().parents[1] / "config.json"


def demo(is_test, today):
    yesterday = (today - timedelta(days=1)).isoformat()
    if is_test:
        examples = [
            {"Planned Date": yesterday, "Actual Date": yesterday, "Test Result": "OK", "Status": "Done"},
            {"Planned Date": yesterday, "Actual Date": yesterday, "Test Result": "NG", "Status": "Done"},
            {"Planned Date": today.isoformat(), "Test Result": "保", "Status": "In Progress"},
            {"Test Result": "未", "Status": "Todo"},
        ]
        id_field, phase = "Test ID", "Phase"
    else:
        examples = [
            {"Due Date": yesterday, "Severity": "重大", "Status": "対応中"},
            {"Due Date": today.isoformat(), "Severity": "高", "Status": "新規"},
            {"Due Date": yesterday, "Severity": "中", "Status": "完了"},
        ]
        id_field, phase = "Bug ID", "Detection Phase"
    rows = []
    for index, fields in enumerate(examples, 1):
        rows.append({
            "url": None, "title": f"サンプル項目 {index}",
            "state": "CLOSED" if fields["Status"] == "完了" else "OPEN",
            "assignees": (("sample-a",) if index <= 2 else ("sample-b",)),
            "fields": {
                id_field: f"{'T' if is_test else 'B'}-{index:03}",
                "Team": "機能開発" if index <= 2 else "AI基盤",
                phase: "ST" if index % 2 else "ITB", **fields,
            },
        })
    return {"title": "サンプルデータ", "url": None}, rows


def load(is_test, sample, token):
    if sample:
        return demo(is_test, datetime.now(JST).date())
    if not token:
        raise ProjectError("環境変数 MUSK_GITHUB_TOKEN に読み取り用トークンを設定してください。")
    try:
        config = json.loads(CONFIG.read_text(encoding="utf-8-sig"))
        owner = config["owner"]
        number = config["test_project_number" if is_test else "defect_project_number"]
        owner_type = config.get("project_owner_type", "user")
        if owner_type not in {"user", "organization"}:
            raise ValueError("invalid owner type")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ProjectError("リポジトリ直下の config.json を確認してください。") from exc
    fields = m.TEST_FIELDS if is_test else m.DEFECT_FIELDS
    return GitHubProjects(token).project(owner, number, owner_type, fields)


def table(records):
    if not records:
        st.info("対象はありません。")
        return
    st.dataframe(
        pd.DataFrame(records), hide_index=True, width="stretch",
        column_config={"Issue URL": st.column_config.LinkColumn("Issue", display_text="GitHub で開く")},
    )


def details(row, id_field):
    return {
        id_field: m.category(row, id_field), "件名": row["title"],
        "担当": "、".join(row["assignees"]) or m.EMPTY, "Issue URL": row["url"],
    }


def cards(values):
    entries = list(values.items())
    for start in range(0, len(entries), 3):
        for column, (label, value) in zip(st.columns(3), entries[start:start + 3]):
            if label.endswith("率"):
                value = "対象なし" if value is None else f"{value:.1f}%"
            column.metric(label, value, border=True)


def chart(panel, title, values, color):
    with panel:
        st.subheader(title)
        if values:
            frame = pd.DataFrame({"区分": list(values), "値": list(values.values())})
            st.bar_chart(frame, x="区分", y="値", horizontal=True, color=color)
        else:
            st.info("対象はありません。")


def test_screen(rows, all_rows, cutoff):
    cards(m.test_summary(rows, cutoff))
    st.caption("予定・実施件数は集計基準日までを数えます。結果別件数は取得時点の入力値です。")
    left, right = st.columns(2)
    rates = {team: m.test_summary(items, cutoff)["全体実施率"] for (team,), items in m.group(rows, "Team")}
    outcomes = Counter(m.result(row) for row in rows)
    breakdown = {label: outcomes[label] for label in ("OK", "NG", "保留")}
    breakdown["その他"] = len(rows) - sum(breakdown.values())
    chart(left, "チーム別実施率（%）", rates, "#176D70")
    chart(right, "試験結果の内訳", breakdown if rows else {}, "#4466A0")
    st.subheader("チーム・工程別の試験進捗")
    table([
        {"Team": team, "Phase": phase, **m.test_summary(items, cutoff)}
        for (team, phase), items in m.group(rows, "Team", "Phase")
    ])
    st.subheader("入力確認")
    table([{**details(row, "Test ID"), "確認事項": warning} for row, warning in m.test_issues(rows, all_rows)])
    with st.expander("試験Issue一覧"):
        table([
            {**details(row, "Test ID"), "予定日": m.day(row, "Planned Date"),
             "実施日": m.day(row, "Actual Date"), "結果": m.result(row)}
            for row in rows
        ])


def defect_screen(rows, today):
    cards(m.defect_summary(rows, today))
    st.caption(f"期限超過は未解決かつ期限が取得日（{today:%Y/%m/%d}）より前の故障です。")
    left, right = st.columns(2)
    unresolved = {team: m.defect_summary(items, today)["未解決件数"] for (team,), items in m.group(rows, "Team")}
    chart(left, "チーム別未解決件数", unresolved, "#176D70")
    chart(right, "Status別件数", Counter(m.category(row, "Status") for row in rows), "#BF672E")
    st.subheader("要対応故障")
    priorities = [(row, m.defect_flags(row, today)) for row in rows]
    priorities = [(row, flags) for row, flags in priorities if flags["重大未解決件数"] or flags["期限超過件数"]]
    priorities.sort(key=lambda item: (
        not item[1]["重大未解決件数"], m.day(item[0], "Due Date") or datetime.max.date(),
    ))
    table([
        {**details(row, "Bug ID"), "期限": m.day(row, "Due Date"),
         "Severity": m.category(row, "Severity"), "Status": m.category(row, "Status"),
         "期限超過": flags["期限超過件数"]}
        for row, flags in priorities
    ])
    st.subheader("チーム・検出工程別の故障状況")
    table([
        {"Team": team, "Detection Phase": phase, **m.defect_summary(items, today)}
        for (team, phase), items in m.group(rows, "Team", "Detection Phase")
    ])
    st.subheader("入力確認")
    table([{**details(row, "Bug ID"), "確認事項": warning} for row, warning in m.defect_issues(rows)])
    with st.expander("故障Issue一覧"):
        table([
            {**details(row, "Bug ID"), "期限": m.day(row, "Due Date"),
             "Severity": m.category(row, "Severity"), "Status": m.category(row, "Status")}
            for row in rows
        ])


def main():
    st.set_page_config(page_title="MUSK ダッシュボード", layout="wide")
    token = (os.getenv("MUSK_GITHUB_TOKEN") or os.getenv("GH_TOKEN") or "").strip()
    mode = st.sidebar.radio("データの取得元", ("サンプル", "GitHub Projects"), index=int(bool(token)))
    screen = st.sidebar.radio("ダッシュボード", ("試験進捗", "故障管理"))
    is_test = screen == "試験進捗"
    key = f"snapshot:{mode}:{screen}"
    st.title(screen)
    updated = st.button("最新情報に更新", type="primary")
    if updated or key not in st.session_state:
        previous = st.session_state.get(key, {})
        try:
            with st.spinner("データを取得中"):
                project, rows = load(is_test, mode == "サンプル", token)
            st.session_state[key] = {"project": project, "rows": rows, "at": datetime.now(JST)}
        except ProjectError as exc:
            st.session_state[key] = {**previous, "error": str(exc)}
    snapshot = st.session_state[key]
    if "error" in snapshot:
        st.error(snapshot["error"])
    if "at" not in snapshot:
        st.caption("最終成功取得日時　取得実績なし")
        return
    project, rows, at = snapshot["project"], snapshot["rows"], snapshot["at"]
    status = "前回成功時のデータ" if "error" in snapshot else "最終成功取得日時"
    st.caption(f"{status}　{at:%Y/%m/%d %H:%M:%S} JST　｜　{project['title']}")
    if project["url"]:
        st.link_button("元の Project を開く", project["url"])
    names = ("Team", "Phase") if is_test else ("Team", "Detection Phase", "Severity", "Status")
    selected = {}
    with st.sidebar:
        st.subheader("絞り込み")
        for name in names:
            options = sorted({m.category(row, name) for row in rows})
            selected[name] = st.multiselect(name, options, key=f"{key}:{name}")
        if is_test:
            people = sorted({person for row in rows for person in row["assignees"] or (m.EMPTY,)})
            assignees = st.multiselect("Assignees", people, key=f"{key}:assignees")
            cutoff = st.date_input("集計基準日", value=at.date(), key=f"{key}:cutoff")
        else:
            assignees = ()
    visible = m.filters(rows, selected, assignees)
    if not visible:
        st.info("現在の条件に該当する Issue は 0 件です。")
    if is_test:
        test_screen(visible, rows, cutoff)
    else:
        defect_screen(visible, at.date())


if __name__ == "__main__":
    main()
