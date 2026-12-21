# 結合テスト 品質ダッシュボード

GitHub Projectsにある試験と故障を集計する読み取り専用の試作です。まず site/index.html をブラウザで開くと、架空データで期間、チーム、工程の絞り込みができます。初期期間は2026年12月12日から18日です。

- 期間内の予定、実施、計画達成率、新規故障、期間終了時点の未解決・重大未解決を表示します。
- 累計グラフに、デモの日別当初目標・最新目標と実施件数を表示します。チーム・工程別一覧の予定件数と計画達成率は、試験項目の予定日を使います。
- デモの品質判定は終了日が12月18日のときに表示します。集計式から自動判定する運用はこの試作では採用していません。
- 「集計結果を保存」で表示条件と集計値をJSONとして保存できます。

## GitHub Pagesでデモを見る

このブランチを既定ブランチに取り込んだあと、Settings → Pages → Source で GitHub Actions を選びます。既定ブランチから Actions → 品質ダッシュボードのデモ公開 → Run workflow を実行します。このワークフローは site 配下の架空データを公開します。実データの出力先は dist です。

## 実際のProjectを読み込む

Python 3.11以降と GitHub CLI が必要です。Projectと対象Issueの閲覧権限があるアカウントで gh auth login を行い、必要に応じて gh auth refresh -s read:project で読み取り権限を追加します。

    python scripts/build.py --owner igarin617 --project 4

dist/index.html をブラウザで開きます。既定では個人所有の試験Project #4と故障Project #5を取得します。組織所有の場合は --owner-type organization を指定します。故障が別のProjectにある場合は --defect-project に番号を指定します。同じProjectなら --defect-project に試験Projectと同じ番号を指定し、bug ラベルで故障を識別します。必要なら --bug-label で変更します。試験は Test ID を持つIssueを数えます。Projectの画面やIssueへの書き戻しは発生しません。

取得列は Team、Phase、Detection Phase、Test ID、Planned Date、Actual Date、Test Result、Severity、Due Date です。CSVからインポートした際のフィールド名が異なる場合は scripts/build.py 冒頭の FIELDS を合わせます。実施は Actual Date があり Test Result が OK、NG、Pass、Fail の試験です。故障の起票とクローズ日付は日本時間に揃えます。

任意の日別目標CSVを --plans PATH で指定できます。列は team,phase,date,baseline,current で、1行はチーム・工程・日付ごとの目標集計です。個別試験グループの計画は同じチーム・工程・日に合算して渡します。目標をずらすときは移動元・移動先の日別配分をCSVに反映してから再生成してください。

過去期間の再集計には、取得時点で参照できた予定日・実施日・結果・最終クローズ日を使います。再オープンをまたぐ時点の状態や当時の計画は週次報告の保存データが必要です。品質密度、承認フロー、予定の一括移動UIは別途設計します。実データのHTMLとデータファイルは閲覧権限のある場所で扱います。