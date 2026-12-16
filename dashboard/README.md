# MUSK ダッシュボード

ZIP の dashboard フォルダーを既存リポジトリのルートに追加します。前回の試作では、ルートの config.json が試験 Project #4 と故障 Project #5 を指定しています。組織 Project では同ファイルに "project_owner_type": "organization" を追加します。

## 起動

Python 3.11 以降を使い、リポジトリ直下で PowerShell を開きます。

    py -3 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r dashboard\requirements.txt
    .\.venv\Scripts\python.exe -m streamlit run dashboard\app.py --server.address 127.0.0.1

サンプルモードではトークンなしで画面を操作できます。試験の期待値は総件数4、実施済2、計画達成率は基準日が今日なら66.7%です。故障は総件数3、未解決2、重大未解決1、期限超過1です。

## GitHub への接続

閲覧権限のある classic PAT を使う場合、Projects の読み取りに read:project を設定します。非公開のリポジトリにある Issue を表示する場合は、そのリポジトリの閲覧権限も必要です。PowerShell 7 で以下を実行し、同じウィンドウから起動します。

    $env:MUSK_GITHUB_TOKEN = Read-Host 'GitHub 読み取り用トークン' -MaskInput

アプリの左側で GitHub Projects を選びます。トークンはローカルアプリ側の環境変数に保持します。GitHub Actions の PROJECT_TOKEN はローカルには引き継がれません。

## 集計の確認

- 試験は基準日以前の実施日があり、結果が OK／NG のものを実施済とします。計画達成率の分子は予定実施対象のうち実施済の件数です。保留・対象外も総件数に含めます。結果別件数は取得時点の入力値です。
- 故障の完了は Projects の Status で判定します。Issue Close との不一致は入力確認に表示します。試作の選択肢は metrics.py の DONE、ACTIVE、MAJOR で照合しています。
- 過去の基準日は現時点で取得したフィールド値に適用します。GitHub 側で架空の項目を更新し、該当画面の「最新情報に更新」で集計、一覧、取得日時が反映されることを確認できます。
