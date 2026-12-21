# 結合テスト 品質ダッシュボード試作

[ブラウザでデモを開く](https://igarin617.github.io/musk-test-management-prototype/)

## GitHub上でデモを更新する

1. [試験 Project #4](https://github.com/users/igarin617/projects/4) で予定日、実施日、結果を更新します。故障は [Project #5](https://github.com/users/igarin617/projects/5) で更新します。
2. [Actions](https://github.com/igarin617/musk-test-management-prototype/actions) → **公開デモを更新** → **Run workflow** を選び、`main` で実行します。
3. 成功後、デモを再読み込みします。画面は選択期間内の試験・故障を集計します。

対象は両方の公開Projectにある、この公開リポジトリのIssueです。公開する項目には架空データを使用してください。

## 初回設定

リポジトリの **Settings → Secrets and variables → Actions** に `PUBLIC_DEMO_PROJECT_READ_TOKEN` として `read:project` スコープの classic PAT を登録します。**Settings → Pages → Build and deployment** の **Source** は **GitHub Actions** です。

画面と表示ロジックは `quality-dashboard/site/` で共同編集できます。変更は作業ブランチとPull Requestで確認します。