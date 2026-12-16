"""Read-only GraphQL client for GitHub Projects V2."""
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class ProjectError(RuntimeError):
    pass


PAGE = "pageInfo { hasNextPage endCursor }"
FIELD_VALUES = """
    ... on ProjectV2ItemFieldTextValue {
        text field { ... on ProjectV2FieldCommon { name } }
    }
    ... on ProjectV2ItemFieldDateValue {
        date field { ... on ProjectV2FieldCommon { name } }
    }
    ... on ProjectV2ItemFieldSingleSelectValue {
        choice: name field { ... on ProjectV2FieldCommon { name } }
    }
"""


class GitHubProjects:
    def __init__(self, token):
        self.token = token

    def query(self, query, **variables):
        request = Request(
            "https://api.github.com/graphql",
            data=json.dumps({"query": query, "variables": variables}).encode(),
            headers={
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
                "User-Agent": "musk-dashboard",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=25) as response:
                payload = json.load(response)
        except HTTPError as exc:
            hint = {
                401: "トークンの有効期限を確認してください。",
                403: "Projects の読み取り権限と API 制限を確認してください。",
                429: "時間をおいて更新してください。",
            }.get(exc.code, "時間をおいて更新してください。")
            raise ProjectError(f"GitHub API HTTP {exc.code}。{hint}") from exc
        except (URLError, TimeoutError, ValueError) as exc:
            raise ProjectError("GitHub API との通信または応答の読み取りに失敗しました。") from exc
        if payload.get("errors") or not payload.get("data"):
            # Keep access tokens and request details out of the displayed error.
            messages = " / ".join(error["message"] for error in payload.get("errors", []))
            messages = messages.replace(self.token, "***")
            raise ProjectError(f"GitHub GraphQL の取得に失敗しました。{messages[:500]}")
        return payload["data"]

    def project(self, owner, number, owner_type, required_fields):
        if owner == "@me":
            locator, definitions, variables = "viewer", "$number: Int!", {"number": number}
        else:
            locator = "organization(login: $owner)" if owner_type == "organization" else "user(login: $owner)"
            definitions = "$owner: String!, $number: Int!"
            variables = {"owner": owner, "number": number}
        data = self.query(
            f"query({definitions}) {{ owner: {locator} {{ projectV2(number: $number) {{ id title url }} }} }}",
            **variables,
        )
        project = (data.get("owner") or {}).get("projectV2")
        if not project:
            raise ProjectError(f"Project #{number} を取得できません。所有者・番号・閲覧権限を確認してください。")

        fields = self.pages(
            lambda cursor: self.node_connection(
                project["id"], "ProjectV2", "fields", "... on ProjectV2FieldCommon { name }", cursor,
            )
        )
        missing = set(required_fields) - {field["name"] for field in fields if "name" in field}
        if missing:
            raise ProjectError("Project に必要なフィールドがありません。 " + "、".join(sorted(missing)))

        items = self.pages(lambda cursor: self.item_page(project["id"], cursor))
        issues = {}
        for item in items:
            content = item.get("content") or {}
            if content.get("__typename") != "Issue" or content["id"] in issues:
                continue
            values = self.pages(
                lambda cursor: self.node_connection(
                    item["id"], "ProjectV2Item", "fieldValues", FIELD_VALUES, cursor,
                ),
                item["fieldValues"],
            )
            assignees = self.pages(
                lambda cursor: self.node_connection(content["id"], "Issue", "assignees", "login", cursor),
                content["assignees"],
            )
            issues[content["id"]] = {
                "url": content["url"], "title": content["title"], "state": content["state"],
                "assignees": tuple(person["login"] for person in assignees),
                "fields": {
                    value["field"]["name"]: value.get("text", value.get("date", value.get("choice")))
                    for value in values if value.get("field")
                },
            }
        return project, list(issues.values())

    def item_page(self, project_id, cursor):
        data = self.query(
            f"""
            query($id: ID!, $cursor: String) {{
                node(id: $id) {{ ... on ProjectV2 {{
                    items(first: 50, after: $cursor) {{
                        {PAGE}
                        nodes {{
                            id
                            fieldValues(first: 35) {{ {PAGE} nodes {{ {FIELD_VALUES} }} }}
                            content {{ __typename ... on Issue {{
                                id title url state
                                assignees(first: 10) {{ {PAGE} nodes {{ login }} }}
                            }} }}
                        }}
                    }}
                }} }}
            }}
            """, id=project_id, cursor=cursor,
        )
        return (data.get("node") or {}).get("items")

    def node_connection(self, node_id, node_type, connection, selection, cursor):
        data = self.query(
            f"""
            query($id: ID!, $cursor: String) {{
                node(id: $id) {{ ... on {node_type} {{
                    {connection}(first: 50, after: $cursor) {{ {PAGE} nodes {{ {selection} }} }}
                }} }}
            }}
            """, id=node_id, cursor=cursor,
        )
        return (data.get("node") or {}).get(connection)

    @staticmethod
    def pages(fetch_page, first=None):
        page = fetch_page(None) if first is None else first
        records, cursors = [], set()
        while page is not None:
            records.extend(node for node in page["nodes"] if node is not None)
            info = page["pageInfo"]
            if not info["hasNextPage"]:
                return records
            cursor = info["endCursor"]
            if not cursor or cursor in cursors:
                break
            cursors.add(cursor)
            page = fetch_page(cursor)
        raise ProjectError("GitHub のページ取得が途中で終了したため、集計を中止しました。")
