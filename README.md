# MUSK GitHub試験・故障管理 初回構築パッケージ

**対象:** `igarin617/musk-test-management-prototype`、試験管理Project **#4**、故障管理Project **#5**。

- 試験：Excel確認項目一覧→CSV→Issue（1行1件）→Projects #4へ全対応フィールドを初回同期
- 故障：Issueフォームから都度起票→既存Auto-addでProjects #5へ登録。朝会ではTable/Board・コメントを更新
- **CSV再投入・既存Issueの一括更新は実装しない**
- Public試作のため**架空データ専用**。会社の実情報、個人情報、トークンを登録しない
- 既存Project #1/#3には触れない。Project #4/#5も作り直さない

## ファイル

- `scripts/deploy.py`：GitHubリポジトリへ新規ファイルを安全にアップロード（初期状態はドライラン）
- `scripts/preflight.py`：リポジトリ・Projectsの現状を読み取り確認
- `scripts/setup_test_label.py`：テスト用ラベルの確認・作成
- `scripts/initial_import.py`：CSV検証、初回Issue作成、Projectフィールド同期
- `.github/workflows/initial-test-import.yml`：GitHub Actionsの手動実行（既定はプレビュー）
- `.github/ISSUE_TEMPLATE/defect.yml`：故障Issueフォーム
- `test-data/test_cases_sample.csv`：架空の2件・26列CSV
- `test_fields.json`、`defect_fields.json`：フィールド設定参照
- `tests/`：ローカル単体テスト
- `docs/SETUP.md`：手順と制約

**最初に `docs/SETUP.md` を読んでください。**
