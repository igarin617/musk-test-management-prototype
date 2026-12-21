# 結合テスト 品質ダッシュボード試作

[ブラウザでデモを開く](https://igarin617.github.io/musk-test-management-prototype/)

架空データで、試験の計画・実績、チーム・工程別の進捗、故障状況を確認できます。画面上部から期間・チーム・工程を変更できます。

画面とデータの編集は GitHub の `quality-dashboard/site/` で行います。変更用ブランチを作成し、`main` 宛ての Pull Request で変更を確認します。 `index.html` が画面、`dashboard.js` が集計と表示、`style.css` がスタイル、`data.js` が架空データです。

公開デモの配信元は `gh-pages` ブランチです。 `main` の変更をデモに反映するには、確認した `site/` のファイルを `gh-pages` のルートへ反映します。この公開リポジトリでは架空データを使用します。