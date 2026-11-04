# SSOTとdrift検知の最小サンプル

FastAPIのタスク一覧APIとReactの画面を使って、契約の正本と派生ファイルの不整合を検出するサンプルです。環境変数名、エラーコード、ADR索引、生成型、依存ロックを検証します。

## 開発環境

NixのFlakesを有効にして、次のコマンドを実行します。

```bash
nix develop --command make help
nix develop --command make setup
nix develop --command make ci
```

`flake.lock`でツールの参照を固定します。アプリの依存は`backend/uv.lock`と`web/package-lock.json`を正本にします。`make setup`の後、npm側のロック検査はローカルキャッシュを使ってオフラインで実行できます。

## 起動

別々のターミナルで実行します。

```bash
nix develop --command make run-api
```

```bash
nix develop --command make run-web
```

ブラウザーで`http://127.0.0.1:5173`を開くとタスク一覧を表示します。Viteは`/api`をポート8000のFastAPIへ転送します。サンプルは読み取り専用で、タスクはメモリ上の固定データです。

`.env.example`は環境変数名の検証対象です。アプリはこのファイルを自動では読み込みません。設定を変える場合は`APP_VERSION`や`CORS_ORIGINS`をプロセスの環境変数として渡します。秘密情報は格納しないでください。

## 開発規律

| 対象 | 正本 | 検証先・コマンド |
|---|---|---|
| 環境変数名 | `backend/app/core/env_keys.py` | `.env.example`と`infra/env.auto.tfvars.json`のキー集合を`make check-contracts`で比較 |
| エラーコード | `backend/app/core/errors.py` | `web/src/api/errorCodes.ts`を`make check-contracts`で比較 |
| API型 | FastAPIのOpenAPIスキーマ | `make codegen-types`で生成し、`make codegen-check`で再生成結果を比較 |
| ADR | `docs/adr/`の文書と索引 | ID・タイトル・ステータス・リンクを`make check-contracts`で比較 |
| Python依存 | `backend/pyproject.toml`と`uv.lock` | `make lock-check`の`uv lock --check` |
| npm依存 | `web/package.json`と`package-lock.json` | 一時ディレクトリでロックを再生成して比較する`make lock-check` |
| テスト変更の対象範囲 | `[tool.mutmut].source_paths`とStrykerの`mutate` | `make check-tdd BASE=<git-ref>` |
| ツール | `flake.nix`と`flake.lock` | 同じNix環境でローカルとCIを実行 |
| 実行コマンド | `Makefile` | GitHub Actionsから同じターゲットを実行 |

環境変数名とエラーコードは集合を双方向に比較します。追加の追従忘れと削除・改名後の旧名残留を検出します。backend内の文字列リテラルによる環境変数参照はASTで検出します。

ADRの索引も手で更新する複製です。文書を追加・変更した場合は索引を更新し、チェックで整合性を確認します。

## API契約を変更する

`backend/app/schemas/`などを変更した後、次を実行し、生成型とテストを一緒に変更します。

```bash
nix develop --command make codegen-types
nix develop --command make ci
```

`codegen-check`は一時ディレクトリで生成してから比較するため、検査で生成型を書き換えません。npmロックの検査も一時ディレクトリで行います。

## テスト差分の検査

```bash
nix develop --command make check-tdd BASE=origin/main
```

対象範囲内の実装に差分がある場合、backendなら`backend/tests/test_*.py`、webなら`*.test.ts`などのテスト差分を要求します。基準コミットと現在の設定の和集合を使うため、同じ変更内で対象範囲を縮めても元の対象を検査します。削除や移動も対象です。

この検査が確認するのはテスト差分の存在です。テストを先に書いた順序やテストの品質は証明できません。

## インフラ設定

OpenTofuは外部providerを使用せず、環境変数の受け渡しをローカルで検証します。

```bash
nix develop --command make check-infra
nix develop --command tofu -chdir=infra plan -var-file=environments/dev.tfvars
```

`stg.tfvars`と`prod.tfvars`も同じモジュールを使います。クラウドアカウントやクラウド上のリソースは不要です。

## CI

`.github/workflows/ci.yml`は、契約の比較と検出器のテストを先に実行し、成功してからNix環境で`make setup`と`make ci`を実行します。PRではさらに基準ブランチに対するテスト差分を検査します。

`.github/workflows/mutation.yml`は手動実行です。ローカルでは次で同じミューテーション検査を実行できます。

```bash
nix develop --command make mutation-backend
nix develop --command make mutation-web
```

## 検証記録と記事

実行したコマンド・結果は[verification.md](verification.md)と`results/`に保存します。
Qiitaリポジトリの記事ファイルは`public/20260810.md`です。

Nix環境で`make ci`が成功しました。検出器37件、backend18件（API5件・サービス13件）、web7件、OpenTofuのplanテスト3件が通っています。ミューテーション検査ではbackendの29 mutantsとwebの22 mutantsをすべて検出しました。
