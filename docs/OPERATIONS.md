# OPERATIONS — 手順書

「〇〇したいとき、〇〇する」の操作手順のみを書く。設計の解説は
`ARCHITECTURE.md`、過去の経緯は `CHANGELOG.md` を参照。

## ローカル開発を始めたいとき

```bash
uv sync                          # 依存関係をインストール
uv run python main.py            # 開発サーバー起動（SQLite: app.db）
```

- API: http://127.0.0.1:8000 / Swagger UI: http://127.0.0.1:8000/docs
- 初回はマイグレーションとマスタデータ投入を行う:

```bash
uv run alembic upgrade head
uv run python scripts/seed_master_data.py
```

- 初期管理者: `admin@example.com` / `admin@example.com`
  （`ADMIN_INITIAL_PASSWORD` 環境変数で上書き可。本番では必ず変更する）

## フロントエンドを開発したいとき

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173（/api は 8000 へプロキシ）
```

ビルドして FastAPI から配信させたいとき:

```bash
cd frontend && npm run build     # frontend/dist に出力 → / で配信される
```

## アプリのアイコン（PWA・favicon）を変えたいとき

配色（`GRADIENT_START` / `GRADIENT_END`）と図形（`MARK_POINTS`）を
`scripts/generate_pwa_icons.py` で編集してから生成し直す。出力物もコミットする。

```bash
uv run python scripts/generate_pwa_icons.py   # frontend/public/ の 5 ファイルを再生成
```

図形を変えたときは `frontend/index.html` の `theme-color` と
`frontend/vite.config.ts` の `theme_color`（どちらも `#4f46e5`）も配色に合わせる。

## テストを実行したいとき

```bash
uv run pytest                    # smtp マーカーは既定で除外
cd frontend && npm run test      # Vitest
```

## 実ブラウザの E2E を流したいとき（ADR-0072 §6）

画面のビルドとサーバーの起動（使い捨ての SQLite）は試験が自分で行う。`make check` には入っていない。

```bash
make test-e2e                    # = cd frontend && npm run test:e2e
```

- 初めてのときはブラウザを入れる: `cd frontend && npx playwright install chromium`。
  入れずに手元の Chrome を使うなら `PLAYWRIGHT_CHROMIUM_EXECUTABLE=<chrome の実行ファイル>` を付ける。
- 8100 番が塞がっているときは `E2E_PORT=<番号>` を付ける。
- 試験は `frontend/e2e/*.spec.ts` に置く。CI で落ちたときのレポートは、その実行の成果物
  `playwright-report` にある。

## 品質ゲートを手元で確認したいとき

CI と同じ順序・同じコマンドを流す。落ちたらマージできない（ADR-0072 §1）。

**CI が走るのは PR に対してと `main` への push だけ**（ADR-0072 §3）。PR を作る前の
ブランチ push では走らないので、手元で `make check` を流して確認する。

```bash
make check                       # Backend + Frontend を全部
make check-backend               # Backend だけ
make check-frontend              # Frontend だけ
```

`make check` の中身:

```bash
# Backend
uv run ruff format --check .     # 整形
uv run ruff check .              # 静的解析
uv run mypy                      # 型チェック（対象は pyproject.toml の files）
uv run pytest                    # テスト

# Frontend（cd frontend）
npm run format:check             # 整形（Prettier）
npm run lint                     # 静的解析（ESLint）
npm run type-check               # 型チェック（tsc --noEmit）
npm run test                     # テスト（Vitest）
```

個別に回したいときは `make lint` / `make typecheck` / `make test`、
Frontend は `make lint-frontend` / `make typecheck-frontend` / `make test-frontend`。

## 整形の指摘を自動で直したいとき

```bash
make format                      # Backend + Frontend を自動整形
make format-backend              # ruff format . && ruff check . --fix
make format-frontend             # prettier --write .
```

`ruff check --fix` と `eslint --fix` で直らない指摘は手で直す。

## フロントエンドのテストを書きたいとき

`frontend/src/**/*.test.ts` / `*.test.tsx` に置く（`vite.config.ts` の
`test.include`）。jsdom + Testing Library が使える。

```bash
cd frontend
npm run test:watch               # 変更を監視して再実行
npm run test:coverage            # カバレッジ（coverage/ に出力）
```

## マイグレーションを追加したいとき

1. `shared/infrastructure/models/` のモデルを変更する。
2. マイグレーションを生成・編集する:

```bash
uv run alembic revision --autogenerate -m "<description>"
```

3. 生成ファイル先頭に `from __future__ import annotations` を入れ、
   `upgrade()` / `downgrade()` 双方を確認する。
4. `uv run alembic upgrade head` で適用し、テストで整合性を確認する。

## 設定キーを追加したいとき

以下の3ファイルすべてを更新する（CLAUDE.md「設定管理」参照）:

1. `shared/kernel/settings/system_settings_defaults.py`
2. `shared/kernel/settings/settings.py`
3. `presentation/fastapi/admin/system_settings_definitions.py`

## Docker イメージを手元でビルドしたいとき

```bash
make image           # scripts/generate_version.sh → docker build -t fastapitemplate:dev .
```

**手元での確認用**（Dockerfile が壊れていないか）。デプロイに使う成果物は
LAN の中の build が焼いてレジストリへ push する（ADR-0073 §1）。

## docker compose でローカル起動したいとき

```bash
make image                       # 先にイメージを作る（fastapitemplate:dev）
cp .env.example .env             # 必要に応じて編集
docker compose up -d             # db / app / front が起動
```

- アプリ: http://127.0.0.1:8080 （front＝nginx 経由）

ホストへ公開されるのは `front` だけ。`app` と `db` は Docker ネットワーク内部からのみ
到達できる（ADR-0071 §2）。

**この compose はローカル開発専用。** デプロイ先に compose は無い（k3s の宣言。
ADR-0073 §1）。⚠ **nginx の設定は共有ではない** ——デプロイ先のものは deploy-repo の
`k8s/<app>-<env>/20-config.yaml`（ConfigMap）にあり、**resolver が違う**
（docker の `127.0.0.11` ではなく CoreDNS の `10.43.0.10`）。片方を直したら
もう片方も直す。

## DB を操作したいとき（SQL を流す・ダンプを取る）

`db` はホストにポートを持たないため、`docker compose exec` でコンテナ内から実行する。

**資格情報は必ず `sh -c '…'`（シングルクォート）でコンテナ内に展開させる。**
`.env` は既定では資格情報の行がコメントアウトされていて（値は compose の
`${VAR:-default}` が供給する）、ホスト側のシェルには変数が無い。ダブルクォートで
書くとホストで空文字に展開され、パスワードなしで接続を試みて失敗する。

```bash
# 対話シェル
docker compose exec db sh -c 'exec mariadb -u root -p"$MARIADB_ROOT_PASSWORD" "$MARIADB_DATABASE"'

# SQL ファイルを流す（-T でホストの標準入力を渡す。リダイレクトはホスト側で解決される）
docker compose exec -T db \
  sh -c 'exec mariadb -u root -p"$MARIADB_ROOT_PASSWORD" "$MARIADB_DATABASE"' < some.sql

# ダンプを取る（出力はホスト側のファイルへ）
docker compose exec -T db \
  sh -c 'exec mariadb-dump -u root -p"$MARIADB_ROOT_PASSWORD" "$MARIADB_DATABASE"' > dump.sql
```

デプロイ先（k3s）では namespace で分かれている。**引用を重ねると必ず壊れる**ので、
**先に Pod の中へ入ってから**叩く（資格情報はコンテナの中で展開させる）。

```bash
ssh -t nolumialab 'sudo k3s kubectl -n <app>-<env> exec -it deploy/db -- bash'
# ↓ ここからは Pod の中
exec mariadb -u root -p"$MARIADB_ROOT_PASSWORD" "$MARIADB_DATABASE"
```

ダンプを手元へ取るときは、`-i`（標準入出力だけ）を使う。

```bash
ssh nolumialab 'sudo k3s kubectl -n <app>-<env> exec -i deploy/db -- \
  sh -c "exec mariadb-dump -u root -p\"\$MARIADB_ROOT_PASSWORD\" \"\$MARIADB_DATABASE\""' > dump.sql
```

## DB へホストのツールから一時的につなぎたいとき

GUI クライアントを使いたい場合だけ、その場限りのポートフォワード用コンテナを立てる。
`docker-compose.yml` は変更しない（恒久的に開けないため。ADR-0071 §2）。

```bash
# ネットワーク名は .env の DOCKER_NETWORK_NAME（未設定ならリポジトリ名）
docker run --rm -it --network "$(grep -E '^DOCKER_NETWORK_NAME=' .env | tail -n1 | cut -d= -f2-)" \
  -p 127.0.0.1:3307:3306 alpine/socat \
  tcp-listen:3306,fork,reuseaddr tcp-connect:db:3306
```

`127.0.0.1:3307` へつなげば DB に到達する。**作業が終わったら Ctrl-C で止める**
（コンテナを消すと公開ポートも消える）。

## デプロイしたいとき

**deck（https://deck.nolumia.com）の画面から行う。** 環境（`<app>/<env>`）を選んで
版を上げると、**build → pin → deploy** の 3 段が LAN の中で走る（ADR-0073 §1）。

```
1. 変更を main へマージする（forge: git.nolumia.com/kyon/<app>）
2. deck で環境を選び、版を上げる
     build   イメージを焼いて hub.nolumia.com:5000/app/<image>:sha-<コミット> へ push
     pin     その digest を deploy-repo の k8s/<app>-<env>/40-app.yaml へ書き戻す
     deploy  k8s/<app>-<env>/ をクラスタへ apply する
3. 疎通確認  curl -s -o /dev/null -w '%{http_code}\n' http://10.10.2.11:<NodePort>/healthz
```

**マージしただけでは配られない。** 押すのは人（ADR-0080 §7）。

マイグレーションは `app` の entrypoint が起動時に流す（`alembic upgrade head`）。
デプロイの手順としては分かれていない。

⚠ **deck が落ちているときの退避経路**は deploy-repo の workflow 2 つ
（`build-image.yml` → `apply-manifests.yml`。どちらも手押し）。⚠ **どちらも既定が
安全側**（apply は `mode=plan`、build の pin は `*-stg`）なので、**prod へ入れるには
2 つとも明示が要る** ——明示しないと**何も入らないまま success が返る**。

## デプロイした版を確認したいとき

```bash
curl -s http://10.10.2.11:<NodePort>/info    # version / git_sha（枝・ビルド時刻・環境名は画面のシステムステータス）
```

⚠ **成功表示を証拠にしない。** 押した digest と、実際に動いている Pod を突き合わせる。

```bash
ssh nolumialab "sudo k3s kubectl -n <app>-<env> get po \
  -o jsonpath='{.items[*].status.containerStatuses[*].imageID}'"
```

`version` が `dev` になっている場合、build の表（deploy-repo の
`resources/build-matrix.json`）でこのアプリの `pre_build` が `true` になっていない
（`deploy/k8s/README.md`「3. build の表」）。ビルドは成功するのに版だけが
分からない状態なので、気付いたら表を直して焼き直す。

## 前の版へ戻したいとき

**宣言の `image:` を前の digest に戻して apply する。** 履歴は deploy-repo の
git に残っているので、`k8s/<app>-<env>/40-app.yaml` の 1 行を戻すだけでよい。

```bash
git -C deploy-repo log -p --follow -- k8s/<app>-<env>/40-app.yaml | grep -n 'image:'
```

⚠ **タグ（`sha-…`）ではなく digest が効く。** タグは週次の registry-prune で
10 世代でローテされるが、**digest 参照は生き残る**。

**DB のスキーマは戻らない。** マイグレーションを含む版から戻すときは、
その `downgrade()` を先に当てる必要がある。

## 新しいアプリを k3s に載せたいとき

`deploy/k8s/` の雛形を deploy-repo の `k8s/<app>-<env>/` へ複製する。手順は
[deploy/k8s/README.md](../deploy/k8s/README.md)。要点だけ:

- 番号は採番表から**計算**する（NodePort = `30000 +（採番の番号 - 10000）`）
- build の表（`resources/build-matrix.json`）の `pre_build` を**必ず** `true` に（版の刻印）
- `image:` は **digest で固定**する（`:latest` だと apply しても版が上がらない）
- `replicas` を**書かない**（台数の正本は deck の scale だけ）
- 秘密は**封印して** `25-secrets.yaml` に。`JWT_SECRET_KEY` は必ず生成した値を入れる
- 公開するときは **Access を作ってから ingress**（逆順は無認証で公開される）

## システム管理者を作りたいとき（ADR-0079 §1）

全体の設定・再起動・アプリログ・テナントの管理は、テナントに属さないシステム管理者だけが使える
（テナント管理者 `owner` には出ない）。最初の 1 人はコンテナの中で作る。

```bash
ssh -t nolumialab "sudo k3s kubectl -n <app>-<env> exec -it deploy/app -- \
  env SYSTEM_ADMIN_PASSWORD='<12 文字以上>' python scripts/create_system_admin.py <メールアドレス> [<表示名>]"
```

- テナントの利用者とは別のメールアドレスにする（同じメールアドレスの人が居れば何もしない）。
- 作ったら、そのメールアドレスとパスワードでサインインして、サイドバーに「システム設定」が出ることを見る。

### 雛形を取り込んだ派生アプリで

取り込んだ時点で、全員が「既定のテナント」に入り、`owner` はテナント管理者になる。
`owner` は設定・再起動・アプリログの画面に入れなくなるので、上の手順でシステム管理者を作る。

## テナントを足したいとき（ADR-0079 §1・§5）

1. SSO を使うなら、assay のそのテナントにこのアプリのクライアントを登録する（折り返し先と公開鍵は
   既定のテナントと同じ。「SSO（外部 IdP との連携）を有効にしたいとき」の 1）。
2. システム管理者でサインインし、サイドバーの「テナント」→「テナントを登録」。短い名前・表示名・
   発行者・クライアント ID・最初のテナント管理者のメールアドレスを入れる。
3. 指名した人に、入口の URL `/t/<短い名前>/login` を知らせる。招待のメールが届かない環境
   （メールの送信を止めてある）では、SSO のテナントならその IdP で入ってもらう。

テナントを消したいときは、先に「停止」してから「削除」する（人と中身ごと消え、監査ログは残る）。

## システム設定を変更したいとき

管理画面（`/admin/config`。要 `system-settings:write` 権限）から編集する。
保存すると即時反映される。⚠ **保存した値は環境変数より強い**（ADR-0074 §1）——
環境変数にも値がある鍵には「環境変数にも値があります（消すとそちらへ戻ります）」
と出る。**消す**（空にして保存）と環境変数へ、環境変数も無ければ既定値へ戻る。

「再起動後に反映」と表示される項目（ログ設定・CORS）は保存だけでは効かない。
保存後に出る「今すぐ再起動」を押す（要 `system:manage` 権限）。要求は DB に置かれ、
最大 10 秒でアプリが自分を終了し、コンテナの restart policy で復帰する。

## アプリを再起動したいとき

- 画面: `/admin/config` の再起動ボタン、または `POST /api/admin/system/restart`
- ホスト: `docker compose restart app`（デプロイ先は deck の画面から止めて起こす）

## Android アプリからの呼び出しを受けたいとき

ADR-0081 §1。アプリは assay に直接ログインし、`AppOrWebPrincipalDep` を付けた口だけを assay の
アクセストークンで叩く。⚠ **3 つの設定がどれも空なら何もしない**（既定）。
deck の画面から「SSO を使う Android アプリ」を作ると、1〜2 は deck が済ませる。

1. assay にアプリ用の **public client** を登録する（PKCE、scope は `openid profile email offline_access`、
   redirect URI は `https://<ホスト>/app/oauth2redirect`）。Web と同じ assay のアプリに結び付けて名簿を 1 つにする。
2. 環境変数を入れて再起動する（⚠ 管理画面からは入れられない）:
   - `APP_CLIENT_IDS` —— 1 で出た `client_id`（JSON の配列）
   - `ANDROID_APP_PACKAGE` / `ANDROID_APP_CERT_FINGERPRINTS` —— App Links の検証ファイルの中身
     （パッケージ名と、署名証明書の SHA-256 指紋の配列）
3. アプリから叩かせたい口に `AppOrWebPrincipalDep` を付ける（例は `presentation/fastapi/routers/app_session.py`
   の `GET /api/app/me`）。付けない口は、これまでどおりこのアプリのトークンだけを受ける。
4. 確かめる:
   ```bash
   curl -s https://<ホスト>/.well-known/assetlinks.json                                          # 200 と JSON
   curl -s -o /dev/null -w '%{http_code}\n' -H 'Authorization: Bearer x' https://<ホスト>/api/app/me   # 401
   ```

## 機械に API を叩かせたいとき（ADR-0087）

assay の `client_credentials` で名乗る機械（AI のエージェント・別のアプリ）を、許可簿に書いた操作だけで通す。
⚠ **`MACHINE_AUDIENCE` か `MACHINE_CLIENTS` が空なら口は閉じている**（既定）。どちらも環境変数だけで、
管理画面からは変えられない。

1. assay で、このアプリの宛名（例 `api://<アプリ名>`）を「宛先」に登録し、機械のクライアントに貸す。
2. 振る舞わせる利用者を、トークンの発行者のテナントに用意する（機械はこの利用者として記録に残る）。
3. 環境変数を入れて再起動する（deploy-repo の宣言に書く）:
   - `MACHINE_AUDIENCE` —— 1 の宛名
   - `MACHINE_CLIENTS` —— 許可簿（JSON の配列）。`operations` には**使ってよい権限コード**を並べる。
     書いていない操作は通らない。利用者の権限に無いものを書いても通らない。
     ```json
     [{"client_id": "<assay の client_id>", "name": "Claude", "acts_as": "claude@example.com",
       "operations": ["item:view", "note:view", "note:write"]}]
     ```
4. 機械に叩かせたい口は `require_permission(...)` で守る。scope で守っていない口（本人の情報・ロールの
   切り替えなど）は、機械には `403 machine_not_allowed` を返す。
5. 確かめる:
   ```bash
   # assay で resource=<宛名> を付けて取ったトークンを換える。scopes に許可簿の操作が並ぶ
   curl -s -X POST -H "Authorization: Bearer $MACHINE_TOKEN" https://<ホスト>/api/machine/token
   # 換えたトークンで叩く。許可簿に無い操作は 403
   curl -s -o /dev/null -w '%{http_code}\n' -H "Authorization: Bearer $APP_TOKEN" https://<ホスト>/api/items
   ```
   起動のログに `machine_entrance_closed_audience_missing` が出ていたら、宛名が入っていない。
   断った記録は監査ログの `machine_token.refused` / `machine_operation.refused`（対象は `machine_client`）で見る。

## アプリの診断を機械で読み出したいとき（ADR-0109）

品質改善モードのアプリから届いた診断（`diagnostic_reports`）を、Claude などの機械に読ませる。前提は上の
「機械に API を叩かせたいとき」の 1〜3 が済んでいること。

1. 許可簿 `MACHINE_CLIENTS` のその機械の行の `operations` に `diagnostics:view` を足して再起動する。
2. 振る舞う利用者（`acts_as`）に `diagnostics:view` を持つロールを付ける。雛形のロールで持つのはテナント管理者（`owner`）
   だけなので、テナント管理者がロール管理（`/admin/roles`）で `diagnostics:view` だけのロールを作って付けるのがよい。
3. 換えたトークンで読む。一覧は**古い順**（受け取った時刻の順）で、ログの行は入らない。1 件のログは詳細で読む:
   ```bash
   # 届いた順に 100 件まで。total が entries の数より多ければ offset を足して続きを読む
   curl -s -H "Authorization: Bearer $APP_TOKEN" "https://<ホスト>/api/machine/diagnostics?limit=100"
   # 前回読んだ最後の received_at から先だけ（その時刻ちょうどの 1 件はもう一度返るので id で飛ばす）
   curl -s -H "Authorization: Bearer $APP_TOKEN" \
     "https://<ホスト>/api/machine/diagnostics?since=2026-11-29T01:24:00.123456Z&limit=100"
   # 1 件まるごと（アプリの版・端末・ログの全行）
   curl -s -H "Authorization: Bearer $APP_TOKEN" "https://<ホスト>/api/machine/diagnostics/<id>"
   ```
   `403` なら 1 か 2 が足りない（監査ログの `machine_operation.refused` の理由が `not_in_allowlist` なら 1、
   `role_lacks_permission` なら 2）。機械は読むだけで、消すことはできない（消すのは画面の S25）。

## アプリに最新版を知らせたいとき（ADR-0081 §4）

スマホアプリは開いたとき・前面に戻ったときに `GET /api/app-release/latest` を叩き、自分の
ビルド番号より新しければ画面の上に知らせを出す。サーバーは配布面（Garage の `artifacts`）の
`latest.json` を読む。⚠ **読む先が 1 つでも空なら何もしない**（既定）。

1. Garage に **`artifacts` の読み取りだけ**を持つ鍵を作る（⚠ 書ける鍵を渡さない。配っている APK を
   すり替えられる）。秘密はファイルにして read-only で渡す（値を画面にも設定にも置かない）。
2. 通信先と鍵の場所は環境変数で渡し（ADR-0090。画面では変えられない）、残りはシステム設定（スマホアプリの配布）に入れる:
   - `APP_RELEASE_S3_ENDPOINT_URL`（環境変数）—— 例 `http://garage.blob-prod.svc.cluster.local:3900`
   - `APP_RELEASE_S3_OBJECT_KEY` —— `<アプリ名>/latest.json`
   - `APP_RELEASE_S3_ACCESS_KEY_ID` —— 1 の鍵 ID
   - `APP_RELEASE_S3_SECRET_ACCESS_KEY_FILE`（環境変数）—— 1 の秘密のファイルの場所
   - `APP_RELEASE_DOWNLOAD_URL` —— 知らせを押したときに開く画面（例 share.nolumia.com のアプリのフォルダ）
3. ⚠ 配布面が k3s の別の namespace にあるなら、そちらの NetworkPolicy にこのアプリからの穴が要る
   （無いと黙って `latest: null` になる）。
4. 確かめる（答えは 5 分覚えるので、設定直後は最大 5 分待つ）: ログインした状態で
   `GET /api/app-release/latest` が `{"latest": {"version": …, "build": …}}` を返す。

## 端末への通知（Web Push）を使いたいとき（ADR-0081 §3）

お知らせの「端末への通知」を選べるようにする。⚠ **鍵か連絡先が空なら選べない**（既定。ベルと
画面上部の知らせは設定なしで動く）。

1. VAPID の鍵（P-256 の秘密鍵）を作る。⚠ **値を画面に出さない**。ホストの上で作り、ファイルのまま渡す:
   ```bash
   openssl ecparam -name prime256v1 -genkey -noout -out vapid.pem
   chmod 600 vapid.pem
   ```
   k3s なら Secret（SealedSecret）にしてファイルとしてマウントする。
2. システム設定（通知）に入れる:
   - `WEB_PUSH_VAPID_PRIVATE_KEY_FILE` —— 1 のファイルの場所（コンテナの中のパス）
   - `WEB_PUSH_SUBJECT` —— 通知サービスへ名乗る連絡先（`mailto:ops@example.com`）
3. 確かめる: プロフィールの「この端末への通知」に「受け取る」が出る。押して許可し、
   「お知らせの配信」で自分宛てに「端末への通知」を送る。
- ⚠ **鍵を替えると、いまある購読はすべて届かなくなる**（購読は公開鍵に結び付いている）。
  利用者がプロフィールで「受け取る」を押し直すまで端末への通知は出ない。
- ⚠ ファイルが読めないと、送るたびに `web_push_key_unreadable` が記録に出る（鍵を作り直したりはしない）。
- 送るのは応答を返した後。何台に届いたかは `notification_push_delivered`（`delivered` / `gone` /
  `failed`）の記録で見る。`gone` の購読（端末でデータを消した・通知を切った）は自動で外れる。

## スマホアプリへ通知（FCM）を送りたいとき（ADR-0081 §5）

お知らせの「端末への通知」を、flutterbase から作った Android アプリにも届ける。
⚠ **鍵のファイルが空なら FCM へは送らない**（既定）。Firebase のプロジェクトは人が作る。

1. [Firebase コンソール](https://console.firebase.google.com/) でプロジェクトを作り（アナリティクスは不要）、
   **Android アプリを追加**する。パッケージ名はアプリの `applicationId`（`ANDROID_APP_PACKAGE` と同じ）。
   `google-services.json` は**リポジトリに置かない**。中の値をアプリの `--dart-define` に渡す
   （`FIREBASE_API_KEY` / `FIREBASE_APP_ID` / `FIREBASE_MESSAGING_SENDER_ID` / `FIREBASE_PROJECT_ID`。
   flutterbase の `docs/CUSTOMISATION.md`）。
2. 「プロジェクトの設定」→「サービス アカウント」→「新しい秘密鍵を生成」で JSON を落とす。
   ⚠ **値を画面・チャット・git に出さない。** ホストへ置き（`chmod 600`）、k3s なら SealedSecret にして
   ファイルとしてマウントする。
3. システム設定（通知）の `FCM_SERVICE_ACCOUNT_FILE` に、2 のファイルの場所（コンテナの中のパス）を入れる。
4. 確かめる: アプリでサインインし直す（トークンが登録される）→「お知らせの配信」で自分宛てに
   「端末への通知」を送る → 端末に通知が出る。何台に届いたかは `notification_push_delivered` の記録。
- 送れないときは `fcm_unavailable`（鍵が読めない・Google の OAuth に断られた）か `fcm_failed`
  （FCM の答え。`status` と `error_code`）が記録に出る。
- ⚠ FCM の通知の中身は Google から読める。お知らせに秘密を書かない。

## API を curl や CI から叩きたいとき

トークンは応答本文に載らず **Cookie で運ばれる**（ADR-0076 §4）。Cookie を保持して叩く。

```bash
# ログイン（Cookie をファイルへ保存する）
curl -c cookies.txt -X POST http://127.0.0.1:8000/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"admin@example.com","password":"admin@example.com"}'

# 読み取りは Cookie だけでよい
curl -b cookies.txt http://127.0.0.1:8000/api/auth/me

# 更新系は CSRF の二重送信トークンが要る（cookies.txt から読む）
CSRF=$(awk '$6=="csrf_token" {print $7}' cookies.txt)
curl -b cookies.txt -X PUT http://127.0.0.1:8000/api/auth/me \
  -H "X-CSRF-Token: $CSRF" -H 'Content-Type: application/json' \
  -d '{"email":"admin@example.com","username":"admin"}'
```

既にトークンを持っている呼び出し元は `Authorization: Bearer <token>` でも叩ける。
**その場合 CSRF トークンは要らない**（ヘッダーは自動では送られないため）。

Swagger UI（`/docs`）は同一オリジンなので、**ブラウザでログインしていればそのまま
叩ける**（Authorize ボタンは使わない）。

## SSO（外部 IdP との連携）を有効にしたいとき

1. IdP にクライアントを登録する。折り返し先は `<APP_BASE_URL>/api/auth/sso/callback`。
   自前 idp（assay）なら管理 API で登録できる。

   ```bash
   curl -X POST "$ISSUER/admin/clients" -H "Authorization: Bearer $ADMIN_TOKEN" \
     -H 'Content-Type: application/json' \
     -d '{"app_name":"<アプリ名>","client_type":"confidential",
          "redirect_uris":["https://<ホスト>/api/auth/sso/callback"],
          "scopes":["openid","profile","email"],
          "token_endpoint_auth_method":"private_key_jwt","jwks":"<公開鍵の JWKS>"}'
   ```

2. 設定を入れる（環境変数か管理画面 > システム設定 > SSO。⚠ `OIDC_ISSUER` と鍵のファイルの場所は環境変数だけ。ADR-0090）。

   ```
   OIDC_ENABLED=true
   OIDC_ISSUER=<発行者 URL>
   OIDC_CLIENT_ID=<登録で得た client_id>
   OIDC_CLIENT_AUTH_METHOD=client_secret_basic   # または private_key_jwt
   OIDC_CLIENT_SECRET=<client_secret_basic のとき>
   OIDC_REDIRECT_URI=https://<ホスト>/api/auth/sso/callback
   ```

3. 起動時のログで `sso_ready` を確かめる。`sso_disabled_by_configuration` なら
   設定が欠けている。`sso_private_key_unreadable` なら鍵が読めていない。

> **発行者とクライアント ID はテナントごと**（ADR-0079 §4）。`OIDC_ISSUER` / `OIDC_CLIENT_ID` は
> 既定のテナントを作るときの初期値で、移行（0015）がテナントの行へ写す。そのあとで変えるとき・
> テナントを足すときは、テナントの行（`tenants.issuer` / `client_id`）を変える。鍵（`private_key_jwt`）は
> アプリで 1 つなので、同じ公開鍵を各テナントのクライアントに登録する。
> テナントが 2 つ以上あるときは、利用者に自分のテナントの入口 `/t/<短い名前>/login` を知らせる。

⚠ **初めて SSO で入る人は、同じメールアドレスのローカル口座があっても結び付かない**
（`sso_error=sso_account_not_linked`。ADR-0077 §4）。寄せてよいと判断したときだけ開ける。

```
OIDC_LINK_BY_EMAIL=true
```

⚠ **開ける前に、つないだ IdP で `email_verified` がどう立つのかを確かめること。**
自前 idp (assay) のこの値は「テナント管理者がそう主張している」であって、本人が
所有を証明したという意味ではない（**管理者がメールを変更してもこの値は維持される**）。

## SSO で `private_key_jwt` を使いたいとき

1. 秘密鍵（PEM）をホストへ置き、コンテナへ **read-only** で渡す。
2. 設定に**在り処**だけを入れる（鍵そのものは設定にも DB にも入れない）。

   ```
   OIDC_CLIENT_AUTH_METHOD=private_key_jwt
   OIDC_PRIVATE_KEY_FILE=/run/oidc/client.key
   OIDC_PRIVATE_KEY_KID=<IdP に複数鍵があるときだけ>
   ```

⚠ **ファイルとディレクトリの両方**でコンテナの実行 gid が通ること。ディレクトリに
実行ビットが無いと、起動も設定画面も通るのに**利用者が IdP から戻ってきた瞬間だけ**
落ちる。起動時のログ（`sso_ready` / `sso_private_key_unreadable`）で確かめる。

## 強い認証を IdP に要求したいとき

`OIDC_ACR_VALUES` に IdP の予約語を入れる（自前 idp なら `urn:assay:ac:mfa`）。

```
OIDC_ACR_VALUES=["urn:assay:ac:mfa"]
```

⚠ **入れたら fail closed になる。** 返ってきた `acr` が要求と一致しなければ、
また `acr` が返ってこなければ、ログインを断る（`sso_acr_not_satisfied`）。
予約語を持たない IdP へつないでいるときは**空のままにする**。

## サインアウトを IdP まで通したいとき（ADR-0077 §2）

**既定では通していない。** `POST /api/auth/logout` はこのアプリのセッションを
終わらせるだけで、IdP の SSO セッションは生きている。そのためサインアウトのあと
「SSO で入る」を押すと**名乗り直さずに入れる**。

```
OIDC_RP_LOGOUT_ENABLED=true
OIDC_POST_LOGOUT_REDIRECT_URI=https://<ホスト>/api/auth/sso/signed-out   # 空なら APP_BASE_URL から組み立てる
```

⚠ **有効にすると他のアプリに影響する。** 消えるのは IdP の SSO セッションで、これは
その IdP を使う**全アプリで共有**されている。片方のサインアウトが、もう片方の
**次回 SSO ログイン**で名乗り直しを要求する形になる（他アプリの既存セッションは
切れない）。**ローカル口座を持つアプリは既定のまま無効でよい**——`/logout` が既に
自分のセッションを終わらせている。

有効にする価値があるのは **SSO でしか入れないアプリ**（`LOCAL_LOGIN_ENABLED=false`）と、
**共有の端末で開くもの**の 2 つ。

⚠ **戻り先を IdP のクライアントへ登録すること。**

```bash
curl -X PATCH "<発行者 URL>/admin/clients/<client_id>" \
     -H "Authorization: Bearer <管理トークン>" \
     -H 'Content-Type: application/json' \
     -d '{"post_logout_redirect_uris":["https://<ホスト>/api/auth/sso/signed-out"]}'
```

未登録でも壊れはせず、**IdP 自身の完了ページで止まる**（エラーにならないので、
登録漏れは「戻ってこない」という形でしか出ない）。IdP が `end_session_endpoint` を
出していない場合も、ログイン画面へ返すだけで失敗にはしない。

**「このアプリだけ毎回名乗り直させたい」だけなら、こちらではない。** 認可要求の
`prompt=login` のほうが、共有の SSO セッションを壊さずに済む。

## SSO でしか入れない利用者にしたいとき（ADR-0076 §6）

`users.password_hash` を NULL にする。NULL の利用者は**パスワードで入れない・変更
できない・リセットでも生やせない**。

```sql
UPDATE users SET password_hash = NULL WHERE email = '<メールアドレス>';
```

逆に**ローカル口座を持たせたい**なら、管理画面（またはユーザー API）でパスワードを
設定する。これは監査に残る明示的な操作である。

⚠ **移行（`0008_password_is_optional`）が触るのは、利用者の行と IdP との結び付きが
60 秒以内に作られた利用者だけ**である。⚠ **知らない方言の DB では移行が
何もしない**ので、上の SQL を手で流す。対象は「SSO で作られた利用者」で、次で拾える。

```sql
SELECT u.id, u.email FROM users u JOIN federated_identities f ON f.user_id = u.id;
```

## IdP で止めた利用者を、このアプリでも止めたいとき（ADR-0077 §3）

受け口は `POST <APP_BASE_URL>/api/auth/sso/backchannel-logout` で、**設定は要らない**
（常に受ける）。**IdP 側の登録だけが栓**になる。

```bash
curl -X PATCH "<発行者 URL>/admin/clients/<client_id>" \
     -H "Authorization: Bearer <管理トークン>" \
     -H 'Content-Type: application/json' \
     -d '{"backchannel_logout_uri":"https://<ホスト>/api/auth/sso/backchannel-logout"}'
```

⚠ **登録するのは `OIDC_CLIENT_ID` のクライアントだけ。携帯アプリのクライアント
（`APP_CLIENT_IDS`）には登録しない。** この受け口は `OIDC_CLIENT_ID` 宛ての知らせしか
受けず、ほかは 400（`sso_logout_token_rejected`）で断るので、IdP が諦めるまで送り直し続ける
（task #1367）。携帯アプリのセッションはこのアプリが持っていない（毎回アクセストークンを
確かめるだけ）ので、受けてもすることが無い。IdP はサインアウトのときに携帯アプリの
リフレッシュトークンを自分で無効にし、利用者を止めたときの知らせは `OIDC_CLIENT_ID` 宛ての
1 通で携帯アプリのトークンにも効く（止めた記録は利用者単位）。

⚠ **IdP からこのアプリへ届く経路が要る**（利用者のブラウザは通らない）。IdP が
外へ出られない構成なら、内部の名前で登録する。

確かめ方は、IdP で対象の利用者をサインアウトさせてから、そのセッションで
`GET /api/auth/me` を叩く（401 になれば届いている）。受けた側のログは
`sso_backchannel_logout_received`、検証に落ちたものは `sso_logout_token_rejected`。

通知が届かなかったぶんは、次の「定期的に拾い直したいとき」で拾う。

## IdP で止めた利用者を、定期的に拾い直したいとき（ADR-0077 §7）

照合は **SSO が使えて `MACHINE_CLIENT_ID` が入っていれば毎時**聞きに行く。止めるのは
**SSO で始まったセッションだけ**で、ローカルのパスワード・パスキーでは今までどおり入れる。

1. assay でこのアプリの**サービスアカウント**を登録する（`client_credentials` を許し、
   `OIDC_PRIVATE_KEY_FILE` と対になる公開鍵を載せる）。ログイン用の登録とは別にする
2. ⚠ **assay の管理コンソールで、アプリの詳細画面「このアプリの名乗り」区画に、そのサービスアカウントを結び付ける。**
   結び付けるまでは 403 が返り、照合は `sso_reconciliation_not_bound`（info）を残して何も変えずに終わる
3. 設定を入れる

   ```
   MACHINE_CLIENT_ID=<サービスアカウントの client_id>
   ```

   鍵は `OIDC_PRIVATE_KEY_FILE` / `OIDC_PRIVATE_KEY_KID` を使う（ログインの方式が
   `client_secret_basic` でも、鍵のファイルは要る）
4. 次の周回（1 時間ごと。すぐ見たいなら再起動）でログを確かめる

| ログ | 意味 |
|---|---|
| `sso_reconciliation_finished` | 照合した（`checked` / `revoked` / `unlinked` / `held_back` の件数つき） |
| `sso_reconciliation_not_bound` | assay でサービスアカウントがまだアプリに結び付いていない（手順 2） |
| `sso_reconciliation_skipped` | assay に聞けなかった。**何も変えていない**（`assay_admin_token_failed` / `sso_roster_request_failed` が前に出る） |
| `sso_reconciliation_everyone_unknown` | ⚠ 全員が「居ない」と返った。**何も変えていない**。`OIDC_ISSUER` のテナントと、結び付けたアプリを確かめる |

止まった人を戻すのは assay 側だけでよい（こちらの操作は要らない）。消えた人（`unknown`）は結び付きが
外れるので、同じ人が IdP で作り直されたら、本人がログインしたうえで結び付け直す。

## パスワードでのログインを止めたいとき（SSO 専用にする）

```
LOCAL_LOGIN_ENABLED=false
```

パスワード・パスキーでのログインと、ローカル資格情報の登録（パスキー・TOTP・
パスワード変更）が 403 `local_login_disabled` になる。ログイン画面はパスワード欄と
パスキーのボタンを出さなくなる。

⚠ **締め出しの経路がある。** この状態で IdP が落ちる、あるいは最後の管理者が IdP 側で
止まると誰も入れなくなる。⚠ **環境変数では戻せない**（ADR-0074 §1 以降、DB のほうが強い）。
**復旧は保存を消す**——画面に入れないので、コンテナの中から鍵 1 つを消す:

```bash
docker compose exec app python scripts/unset_setting.py --list
docker compose exec app python scripts/unset_setting.py LOCAL_LOGIN_ENABLED
docker compose restart app
```

⚠ **行ごと消さない**（`system_settings` の 1 行に全部の鍵が入っているので、
他の設定まで既定へ戻る）。上のスクリプトは 1 鍵だけ消す。

## パスワードで入る人に二要素認証を必須にしたいとき

システム設定の「パスワードでのサインインに二要素認証を必須にする」（`LOCAL_TWO_FACTOR_REQUIRED`）を有効にする。

- 未登録の人は、次にトークンが更新されたとき（5 分以内）か次のログインから、二要素認証の登録の画面しか使えなくなる。
- SSO とパスキーで入る人には求めない。
- 有効の間は本人が二要素認証を外せない。

**端末を失くした人を戻すとき**は、その人の登録を DB から消す（画面の口は無い）。次のログインで登録し直せる。

```bash
sudo k3s kubectl -n <app>-<env> exec deploy/db -- sh -c 'mariadb -u"$MARIADB_USER" -p"$MARIADB_PASSWORD" "$MARIADB_DATABASE" -e "DELETE FROM totp_secrets WHERE user_id = <user_id>"'
```

**必須をやめるとき**は画面で無効にする。画面に入れないときは保存を消す:

```bash
sudo k3s kubectl -n <app>-<env> exec deploy/app -- python scripts/unset_setting.py LOCAL_TWO_FACTOR_REQUIRED
sudo k3s kubectl -n <app>-<env> rollout restart deploy/app
```

⚠ `LOCAL_TWO_FACTOR_REQUIRED=true` を環境変数に書いていると、保存を消しても有効のまま。そのときは宣言からも外す。

## 管理者がパスワードを忘れてサインインできないとき

メール送信が有効なら `/forgot-password` から再設定する。無効なとき
（`MAIL_ENABLED` が off）は以下のいずれかで復旧する。

⚠ **本番（`APP_ENV=production`）では、既定のパスワード（`admin@example.com`）では入れない**
（ADR-0073 §4）。`ADMIN_INITIAL_PASSWORD` を渡し忘れて据えた管理者も、この手順で付け直す。

> **`scripts/seed_master_data.py` の再実行では復旧しない。** 投入は冪等で既存ユーザーを
> 変更しないため、`ADMIN_INITIAL_PASSWORD` は**ユーザーが存在しないときだけ**使われる。
> 実行は成功するが、パスワードは元のまま。
>
> ⚠ **マイグレーションは初期管理者を作らない**（ADR-0078 §3。据え付けの `0002` だけが
> 作る）。消した `admin@example.com` は消えたままになる。据え直したいときは、
> このスクリプトを手で流す。

### 他に `user:manage` を持つユーザーがいるとき

そのユーザーでサインインし、対象ユーザーのパスワードを上書きする。管理画面には
パスワードの項目が無いため、API を直接呼ぶ（Swagger UI `/docs` からも実行できる）。

```bash
curl -X PUT http://127.0.0.1:8000/api/admin/users/<user_id> \
  -H "Authorization: Bearer <access_token>" \
  -H 'Content-Type: application/json' \
  -d '{"password": "<new-password>"}'
```

パスワードは 8 文字以上。対象ユーザーの `<user_id>` は `GET /api/admin/users` または
`/admin/users` の一覧で確認する。

### 管理者が 1 人しかいないとき

対象ユーザーの行を消してから投入スクリプトを流す（消さないと再投入されない）。
`user_roles` と `password_reset_tokens` は `ON DELETE CASCADE` ではないので先に消す
（テーブルの関係は `docs/ER.md`）。

```sql
DELETE FROM user_roles            WHERE user_id IN (SELECT id FROM users WHERE email = 'admin@example.com');
DELETE FROM password_reset_tokens WHERE user_id IN (SELECT id FROM users WHERE email = 'admin@example.com');
DELETE FROM totp_secrets          WHERE user_id IN (SELECT id FROM users WHERE email = 'admin@example.com');
DELETE FROM passkey_credentials   WHERE user_id IN (SELECT id FROM users WHERE email = 'admin@example.com');
DELETE FROM webauthn_challenges   WHERE user_id IN (SELECT id FROM users WHERE email = 'admin@example.com');
DELETE FROM users                 WHERE email = 'admin@example.com';
```

上の SQL を `recover-admin.sql` に保存して流し、続けて初期管理者を作り直す。

```bash
# 開発（SQLite）。sqlite3 コマンドが無ければ
#   python -c "import sqlite3;sqlite3.connect('app.db').executescript(open('recover-admin.sql').read())"
sqlite3 app.db < recover-admin.sql
ADMIN_INITIAL_PASSWORD='<new-password>' uv run python scripts/seed_master_data.py

# docker compose（MariaDB）。資格情報はコンテナ内で展開させる（上記「DB を操作したいとき」参照）
docker compose exec -T db \
  sh -c 'exec mariadb -u root -p"$MARIADB_ROOT_PASSWORD" "$MARIADB_DATABASE"' < recover-admin.sql
docker compose exec -e ADMIN_INITIAL_PASSWORD='<new-password>' app \
  python scripts/seed_master_data.py
```

作り直したユーザーの ID は `master_data.DEFAULT_ADMIN_ID`（= 1）で固定されるため、
`owner` ロールの付与も含めて元の状態に戻る。二要素認証・パスキーの登録は消える。

## ログインが「失敗が続いたため受け付けていません」で断られるとき（ADR-0076 §9）

宛名ごとの失敗が上限に達している。`LOGIN_LOCK_SECONDS`（既定 900 秒）待てば解ける。
すぐ解きたいときは、その宛名の控えを消す（`<email>` は送ったとおりの小文字のメールアドレス）。

```sql
DELETE FROM login_attempts WHERE purpose = 'login' AND identifier = '<email>';
```

上限・窓・断る長さは管理画面の設定（`LOGIN_MAX_FAILURES` / `LOGIN_FAILURE_WINDOW_SECONDS` /
`LOGIN_LOCK_SECONDS`）で変える。⚠ `LOGIN_MAX_FAILURES` を 0 にすると数えない（本番で 0 にしない）。

## 二要素認証・パスキーを設定したいとき

利用者自身が `/security`（プロフィール → セキュリティ）から操作する。

- 二要素認証: 「設定する」→ 認証アプリで QR を読む → 表示されたコードを入力して確定。
  確定するまで有効にならないため、途中でやめてもログインできなくなることはない。
- パスキー: 「パスキーを追加」→ 端末の画面ロック／セキュリティキーで承認。

パスキーを使う前に `WEBAUTHN_RP_ID` / `WEBAUTHN_ORIGIN` を実際に開く URL へ合わせる
（`.env.example` 参照）。RP ID を後から変えると登録済みのパスキーは使えなくなる。

| 開き方 | `WEBAUTHN_RP_ID` | `WEBAUTHN_ORIGIN` |
|---|---|---|
| `npm run dev`（既定） | `localhost` | `http://localhost:5173` |
| ビルド済み SPA を FastAPI から | `localhost` | `http://localhost:8000` |
| docker compose（front＝nginx 経由） | `localhost` | `http://localhost:8080` |
| 本番 | 公開ドメイン | `https://<公開ドメイン>` |

RP ID にはドメイン名しか指定できない（IP アドレス不可）。開発時は
`127.0.0.1` ではなく `localhost` で開くこと。

## ログを確認したいとき

| 見たいもの | 画面（必要 scope） | DB | コンテナ |
|---|---|---|---|
| システムが何をしたか（リクエスト・警告・例外） | `/admin/logs`（`log:view`） | `log` | `docker compose logs app` |
| 誰が何をしたか（ログイン・管理操作・設定変更） | `/admin/audit-logs`（`audit:view`） | `audit_log` | — |

どちらの記録にも同じ `requestId` が入る。片方で見つけた ID をもう一方の絞り込みに
入れると、1 リクエストの記録を両側から突き合わせられる。画面ごとの絞り込み手順は
`frontend/README.md`「操作マニュアル」を参照。

エラーだけを見たいときは `/admin/logs` のレベルで絞る（**5xx は ERROR、4xx は
WARNING**、401 は INFO）。`/healthz`・`/readyz`・`/api/health`・`/metrics` の成功した
アクセスは記録されない（失敗したときは記録される）。

API から直接引くときは Swagger UI（`/docs`）の `GET /api/admin/logs` /
`GET /api/admin/audit-logs` を使う。

### DB へ書くログの量を減らしたいとき

1. `/admin/config` の「ログ」カテゴリを開く。
2. `LOG_DB_MIN_LEVEL` を `WARNING` 等に上げて保存する（再起動は不要）。

stdout 側の出力は `LOG_LEVEL` のままなので、コンテナのログには従来どおり出る。
DB への書き込みを完全に止めるなら `LOG_TO_DATABASE` を off にする（要再起動）。
監査ログはこの設定の影響を受けない（常に記録される）。

### 監査ログの接続元 IP が nginx のアドレスになるとき

`/admin/config` の「一般」カテゴリの `TRUSTED_PROXY_HOPS` に、アプリの前に置いて
いる**信頼できる**リバースプロキシの段数を設定する（同梱の docker-compose 構成は
`1`、設定済み）。

0（既定）のあいだは `X-Forwarded-For` を一切見ない。このヘッダーは送信元が自由に
付けられるため、段数を宣言していない状態で採用すると任意の IP を監査ログへ記録
させられる。アプリをプロキシ無しで直接公開している場合は 0 のままにする。

判定はアプリだけが行う。Gunicorn / Uvicorn 側の転送ヘッダー処理は
`--forwarded-allow-ips=""`（`scripts/entrypoint.sh`）と `proxy_headers=False`
（`main.py`）で切ってある。**自前で起動コマンドを書くときも同じ指定を入れること。**
外すと、サーバー層が `X-Forwarded-For` の左端（＝詐称できる値）で接続元を
書き換えてしまい、この設定が効かなくなる。

### 古いログを自動で消したいとき

保持日数を設定すると、その日数より古い行が定期的に（6 時間ごと・起動直後にも 1 回）
削除される。**ログの 2 つは既定が `0` で消えない。** アプリから届いた診断だけは既定で 30 日を過ぎると消える。

1. `/admin/config` の「ログ」カテゴリを開く。
2. 残したい日数を入れて保存する（再起動は不要。次の周回から効く）。

| 設定キー | 対象 | 既定 |
|---|---|---|
| `LOG_RETENTION_DAYS` | `log`（アプリログ） | `0`（削除しない） |
| `AUDIT_LOG_RETENTION_DAYS` | `audit_log`（監査ログ） | `0`（削除しない） |
| `DIAGNOSTICS_RETENTION_DAYS` | `diagnostic_reports`（アプリから届いた診断。ADR-0109） | `30` |

`0` に戻せば削除は止まる。**消した行は復元できない。** 監査ログに日数を入れる前に、
保持要件（法令・社内規程）を確認すること。

削除した行数は `/admin/logs` に INFO で残る（`Deleted logs past their retention period`）。
何も消さなかった回は記録されない。

### ログを DB から今すぐ消したいとき

保持日数の設定を待たずに消す場合は、期間を指定して削除する。

```sql
DELETE FROM log WHERE created_at < '2026-01-01';
DELETE FROM audit_log WHERE occurred_at < '2026-01-01';
```

`audit_log` は監査記録であり、消す前に保持要件を確認すること。
