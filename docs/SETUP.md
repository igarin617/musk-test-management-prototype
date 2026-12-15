# MUSK 初回CSV登録と故障管理 組み込み手順

## 0. 現在の前提

| 対象 | 値 |
|---|---|
| GitHub | `igarin617/musk-test-management-prototype`（Public） |
| 試験進捗管理 | Project #4（Table・Board・26項目設定済みとの報告） |
| 故障管理 | Project #5（Table・Board・Auto-add設定済みとの報告） |
| 故障Issueフォーム | 登録・動作確認済みとの報告。既存ファイルは上書きしない |

このZIPは**GitHubへのアップロード前の資材一式**です。GitHubへの反映・実データ接続の検証は未実施です。旧Project #1/#3には触れません。

## 1. ZIP展開・プレビュー

1. ZIPをダウンロードし、`MUSK_full_build` フォルダーを展開する。
2. コマンドプロンプトを開き、展開したフォルダーへ移動する。
3. `gh auth status` で認証を確認する。
4. `python scripts\preflight.py` でリポジトリ・Project #4/#5のフィールドを確認する。
5. `python scripts\initial_import.py --csv test-data\test_cases_sample.csv` を実行し、2件のプレビューが表示されることを確認する。
6. `python -m unittest discover -s tests -v` でローカルテストを実行する。

## 2. GitHubへ資材をアップロード

リポジトリに既存の故障フォームなどがある場合、同名で内容が異なるファイルを**上書きしません**。

```cmd
python scripts\deploy.py
```

- `NEW`：追加予定
- `UNCHANGED`：既存と一致
- `CONFLICTS`：同名で異なる内容。**自動上書きせず停止**。既存の故障フォームを保持し、必要なら手動で比較する。

既存のREADMEや故障テンプレートなどの相違は上書きせずスキップします。初回登録に必須のファイルが競合する場合は停止します。確認後、次を実行してGitHubへコミット・プッシュします。

```cmd
python scripts\deploy.py --apply
```

**注意：** `deploy.py` は`README.md`や既存の`.gitignore`などが異なる場合も停止します。必要な新規ファイルだけを手動アップロードする場合は、`.github/workflows/initial-test-import.yml`、`scripts/initial_import.py`、`config.json`、`test-data/test_cases_sample.csv`、`test_fields.json`を対象としてください。

## 3. `test-case`ラベルを用意

```cmd
python scripts\setup_test_label.py
python scripts\setup_test_label.py --apply
```

1行目は確認のみ。2行目はラベルがなければ作成します。

## 4. GitHub Actions用トークンを設定

GitHubの個人設定 → Developer settings → Personal access tokens から、試作用トークンを作成します。**classic PAT** を使う場合は `repo` と `project` 権限が必要です。権限は必要最小限とし、期限を設定してください。

リポジトリ → **Settings → Secrets and variables → Actions → New repository secret**

- Name: `PROJECT_TOKEN`
- Secret: 上記トークンの値

**トークンはCSV・Python・READMEに書かないでください。** Publicリポジトリでは必ず架空データだけを使います。

## 5. GitHub Actionsでプレビュー

リポジトリの **Actions** → **Initial CSV to Test Project** → **Run workflow**

| 入力 | 最初の設定 |
|---|---|
| `csv_path` | `test-data/test_cases_sample.csv` |
| `apply` | **false** |
| `confirm_initial` | 空欄 |

Actionsのログで、CSVの2行が認識され、Project #4のフィールド名が取得できることを確認します。エラーがあれば**実登録には進まない**でください。

## 6. 初回のみIssueを作成

プレビューに問題がない場合のみ、同じ画面で以下に変更します。

| 入力 | 設定 |
|---|---|
| `csv_path` | `test-data/test_cases_sample.csv` |
| `apply` | **true** |
| `confirm_initial` | `INITIAL` |

作成されるのは架空の2件のテストIssueです。成功時は `COMPLETED` とIssue URLが表示され、Project #4のTableで各属性を確認できます。

**同じCSVを再実行しないでください。** 既存Test IDがあれば重複を検出して停止する設計ですが、重複判定に依存せず運用上も初回限定とします。

## 7. CSV列の対応

- 元Excelの「確認項目一覧」各列（確認項目No、テスト区分1～4、手順、観点、確認項目、期待値、備考、不要ケース、設計技法7項目）を同名Projectsフィールドへ設定
- `結果` は `Test Result` へ変換（`-／未／OK／NG／保／外`）
- `Planned Date` は予定日、`Actual Date` は実施日
- `Test ID` は業務キー。Titleは `[Test ID] 確認項目` 形式
- `Team` と `Phase` は選択肢の値と完全一致させる

ZIPのサンプルは26列で、空欄も含みます。実際のExcelをCSV化する際は、**列名を一致させてから**プレビューしてください。

## 8. 故障管理の運用検証

- 故障Issueをテンプレートで都度起票（件名・発生事象・再現手順を必須）
- `bug`ラベルでProject #5へ自動追加
- 故障朝会でAssignees、Due Date、Severity、Statusを更新
- Issue本文に最新方針、コメントに決定履歴
- 修正・再試験・確認後にIssueをClose。ProjectsのStatusとの整合を確認

## 9. 失敗・再実行の注意

- 部分失敗時は`initial_import_manifest.jsonl`にIssue URLと失敗状態が残ります。Actionsでは実行結果のArtifactsに保存されます。
- **同じCSVの再投入は禁止**。一部だけ失敗した場合は、IssueとProjectの状態を確認し、手動補正を優先してください。
- ローカル実行に限り、保存されたmanifestを指定して`--resume`で部分失敗を修復するコードがありますが、既存データを上書きし得るため、状態確認後にのみ使用してください。
- Projectsの長文フィールド制約、選択肢、API権限、GitHub CLIバージョン差は実環境で確認してください。

## 10. 完成判定

- 試験Issueが2件起票され、Project #4のTable・Boardに表示される
- CSVの全非空欄が該当フィールドに設定される
- Test Resultが未、予定日が反映され、実施日を後から手動更新できる
- 故障Issueは起票・自動追加・朝会更新ができる
- 既存Project #1/#3と、既存の故障Issueには影響がない

初回登録後のCSV再投入機能、ダッシュボード、過去断面保存は**対象外**です。
