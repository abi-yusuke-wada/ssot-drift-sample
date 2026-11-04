# SSOTとdrift検知の検証記録

実行日: 2026-11-04。記事ファイル: Qiitaリポジトリの`public/20260810.md`。

## 検証した問い

1. 契約の追加漏れ・旧名残留・重複を検出できるか。
   一時ディレクトリと一時Gitリポジトリを使う検出器のテスト37件が成功。環境変数・エラーコード・ADR・テスト差分の不整合を意図的に作り、失敗として判定されることを確認した。
2. API型と依存ロックの再生成結果が保存済みのファイルと一致するか。
   OpenAPI生成型の比較とPython/npmのロック検査が成功。検査は生成型・npmロックの原本を上書きしない。
3. サンプル自体も実行・ビルドできるか。
   backendテスト18件（API5件・サービス13件）、画面のドメインテスト7件、TypeScript型検査、Viteビルド、OpenTofuの構文検証とplanテスト3件が成功。

## 実行環境

Linux x86_64のNix開発シェルを使用。nixpkgsは`flake.lock`のリビジョンに固定。

| ツール | 実測バージョン |
|---|---|
| Python | 3.13.14 |
| Node.js | 26.5.0 |
| npm | 11.17.0 |
| uv | 0.11.26 |
| OpenTofu | 1.12.3 |
| TypeScript | 5.9.3 |
| FastAPI | 0.162.0 |
| Pydantic | 2.14.2 |

## 実行コマンドと生ログ

プロジェクトルートで実行した。`tools/record.py`はコマンドの標準出力・標準エラー・終了コードを別ファイルに保存する。

```bash
python3 tools/record.py codegen nix develop --command make codegen-types
python3 tools/record.py ci nix develop --command make ci
```

- `results/codegen.command.txt`と`results/codegen.*.log`: 初回の型生成。終了コード0。
- `results/ci.command.txt`と`results/ci.*.log`: 統合検証。終了コード0。
- `results/mutation-web.stdout.log`と`results/mutation-web.stderr.log`: 最終配置で再実行したfrontendミューテーション検査。初回の記録は`results/mutation-web-initial.log`。
- `results/mutation-web.report.json`: 同じ実行のJSONレポート。`testFiles`には最終配置の`tests/domain/tasks.test.ts`が記録されている。テキストレポート上は`All tests/tasks.test.ts`と表示される。
- `results/backend-mutation.log`: `mutmut run --max-children 2`の実際の出力。

## 結果

| 項目 | 結果 |
|---|---|
| 環境変数 | 2キーが3ファイル間で一致 |
| エラーコード | 2コードが一致 |
| ADR | 1件の索引と文書が一致 |
| 検出器テスト | 37件成功 |
| backendテスト | 18件成功（API5件・サービス13件） |
| webテスト | 7件成功 |
| Python/npmロック | 比較成功 |
| OpenAPI生成型 | 再生成結果が一致 |
| Ruff/TypeScript/Vite | 検査・ビルド成功 |
| OpenTofu | fmt・init・validate成功、planテスト3件成功 |
| frontendミューテーション | 22 mutantsをすべて検出、score 100.00 |
| backendミューテーション | 29 mutantsをすべて検出、survived 0 |

contractsの実行出力を抜粋する。

```text
PASS environment keys: 2 keys agree across 3 files
PASS error codes: 2 codes agree
PASS ADR index: 1 decisions agree
```

## 検証範囲

APIはASGIとしてHTTPリクエストを実際に処理するテストで検証した。画面は純粋関数のテスト、型検査、productionビルドを検証した。ブラウザーでの見た目や操作は自動検証に含まない。

OpenTofuはproviderを使わない設定のplan検証。クラウドへのデプロイ・リソース作成は行っていない。

TDD随伴検査はテスト差分の存在を確認するもので、テストを先に書いた順序やテストの品質を証明しない。

初回のDocker内Python依存取得はネットワークのタイムアウトで中断し、固定Nix環境で依存解決・導入をやり直して検証した。型生成時に並行Nix評価のSQLite busy警告が1件記録されたが、生成コマンドと統合CIはいずれも終了コード0だった。
