# ARCHITECTURE — 設計ガイド

本テンプレートのレイヤー構成・命名規則・DDD 実装パターンを解説する。
操作手順は `OPERATIONS.md`、設定キー一覧は管理画面（Config）を参照。

## レイヤー構成（DDD 4層）

```
Presentation → Application → Domain ← Infrastructure
```

- **Domain** — ビジネスロジック。フレームワーク・DB に依存しない純粋な Python。
  エンティティ（`dataclass`）、値オブジェクト（`frozen dataclass`）、
  リポジトリインターフェース（`ABC`）、ドメイン例外。
- **Application** — ユースケース・トランザクション境界。DTO への変換もここで行う。
- **Infrastructure** — Domain のリポジトリインターフェースを SQLAlchemy 等で実装する。
- **Presentation** — FastAPI Router と Pydantic Schema。HTTP の関心事のみ。

依存方向は Presentation → Application → Domain。
Infrastructure は Domain のインターフェースを実装する（依存性逆転）。

この向きは `tests/unit/test_layer_dependencies.py` が AST で検証する。禁止するのは
**逆流**で、次の向きは import した時点でテストが落ちる。

| 層 | 依存できない先 |
|---|---|
| Domain | Application / Infrastructure / Presentation |
| Application | Infrastructure / Presentation |
| Infrastructure | Application / Presentation |

Domain がフレームワーク・DB（`fastapi` / `sqlalchemy` / `pydantic` 等）を import
することも同様に落ちる。

`Presentation → Infrastructure` は**禁止しない**。最も外側の層が具体実装を組み立てて
`Depends()` に渡すのは正しい向きで、DI の配線はどこかで行う必要がある（ADR-0072 §1）。

## bounded_contexts と shared の使い分け

- 機能は `bounded_contexts/<context>/` として追加する。1コンテキスト = 1業務領域。
  `bounded_contexts/example/`（Item CRUD）が最小構成の見本。資源 1 件ずつの可否（持ち主・共有）が
  要る機能は `bounded_contexts/notes/`（共有メモ。ADR-0078 §6）が見本。テナントごとの決まりを読む側の
  見本は、アイテムの一覧の並び順（コンテンツ設定 `item_list_order`。ADR-0085）。
  現在のコンテキストは `example`（見本）・`notes`（資源ごとの可否の見本）・`account_security`（二要素認証・パスキー）・
  `audit`（監査ログ／アプリログの記録と閲覧）・`email_sender`（メール送信）・
  `identity_federation`（SSO）・`notification`（お知らせの配信とベル・画面上部・Web Push。ADR-0081 §3）・
  `app_release`（スマホアプリの最新版を知らせる。ADR-0081 §4）・`diagnostics`（アプリの品質改善モードの診断を受けて
  見せる。ADR-0109）。
- 複数コンテキストから使う横断的な要素だけを `shared/` に置く:
  - `shared/domain/auth/` — 認可マスタデータ（`master_data.py` が唯一の出所）
  - `shared/infrastructure/models/` — 共有 SQLAlchemy モデル（User / Role / Permission /
    UserGroup / SystemSetting / Log / PasswordResetToken）。グループはロールと同じく
    「人の組み立て」なのでここに置く（通知の概念に閉じない。ADR-0081 §3）
  - `shared/kernel/` — settings / logging / database / restart / scheduling /
    timestamps（技術基盤。ドメイン知識を持たない）
- `presentation/fastapi/` はコンテキスト横断の API（認証・管理系）と
  アプリケーションファクトリ（`app.py`）を持つ。

## 認証・認可の設計

- 認証は JWT（access / refresh の2トークン）。発行・検証は
  `presentation/fastapi/services/token_service.py`。
- ログインの資格情報検証（パスワード照合 → 第二要素 → 監査記録）は
  `presentation/fastapi/services/login_service.py`。失敗の応答はどの理由でも
  `invalid_credentials` に揃え、どこで落ちたかは監査ログの `reason` にだけ残す。
- 認可は **scope（権限コード値）** ベース。ロール名で分岐しない。
  - 有効 scope は**アクティブロール**（JWT の `active_role` クレーム）が決める。
    未指定（`null`）ならユーザーの全ロールが持つ権限の和集合、ロールを 1 つ選んで
    いればそのロール 1 つ分の権限（ADR-0078 §1）。切り替えは
    `POST /api/auth/switch-role` によるトークンの再発行で行う。
  - エンドポイントでは `Depends(require_permission("user:manage"))` のように宣言する
    （指定した scope を**すべて**要求する）。読み取りが複数の職掌にまたがる資源だけ
    `require_any_permission(...)`（いずれか 1 つ）を使う（ADR-0078 §2）。
  - 検証済みの主体は `AuthenticatedPrincipal`（`shared/application/`）として渡る。
    `active_role` も持つが、これは表示・切り替えのためで認可には使わない。
- 認可は 2 段に分ける（ADR-0078 §6）。
  - **機能を使えるか**は scope。トークンだけで確かめ、DB を引かない（ADR-0076 §5）。scope は機能単位で、
    資源の ID や資源ごとの可否は入れない（入れると資源の数だけトークンが膨らむ）。
  - **この 1 件を扱えるか**は、持ち主・グループの所属などのデータで、リクエストのたびに DB で確かめる。
    1 件の可否はエンティティが答え（`Note.readable_by` / `changeable_by`）、ユースケースが確かめ、
    一覧はリポジトリが同じ決まりを SQL で書いて絞る。読めないものは 404、読めるが変えられないものは 403。
- ロール・権限コード・初期管理者は `shared/domain/auth/master_data.py` で一元管理し、
  マイグレーションのシードと `scripts/seed_master_data.py` が参照する。
  投入は 2 つに分かれている（ADR-0078 §3）。`seed_master_data` は**ロールと権限だけ**、
  `ensure_default_admin` が初期管理者を据える。後者を呼ぶのは据え付けの `0002` と
  投入スクリプトだけで、権限を足すマイグレーションは前者しか呼ばない。

- ログインごとの控えを `refresh_sessions` に持つ（ADR-0091）。リフレッシュトークンは更新のたびに振り替え、使い回しはそのログインだけを
  終わらせる。ログアウトも同じ。トークンを Cookie へ載せる口は `establish_session` を必ず通す（通さないと控えが無く更新できない）。
  更新で寿命を延ばすかは `REFRESH_TOKEN_SLIDING_ENABLED` で決める（ADR-0101）。

- 第二の要素（二要素認証・パスキー）は `bounded_contexts/account_security/` が持つ
  （ADR-0076 §2）。パスワード認証は上記のまま、ログイン時に TOTP を検証する／パスキー
  だけでトークンを発行する、という形で足している。詳細はコンテキストの README。

サービスアカウント認証・外部 IdP 連携は初期スコープに含めない（ADR-0076 §1）。

## テナントの設計（ADR-0079）

- **内側と外側。** テナントの内側は上の認証・認可そのもので、テナント管理者（`owner`）が管理する。
  外側（テナントの登録・停止・削除、テナント管理者の指名、全体の設定・アプリログ）はテナントに
  属さないシステム管理者（`system-admin`）が持ち、API は `/api/system/*`。2 つの席は兼ねない
  （付けるロールの選び方と、トークンに載せる権限の両方で守る。ADR-0079 §3）。
- **主体のテナント**はトークンのクレーム `tenant` に載り、`AuthenticatedPrincipal.tenant_id` で渡る。
  `None` は「どのテナントでもない」で、全部のテナントではない。
- **絞りはリポジトリの入口で掛ける**（ADR-0079 §2）。テナントの中身を扱うリポジトリはテナントを
  コンストラクタで受け取る（見本は `SqlItemRepository`）。テナントは
  `presentation/fastapi/dependencies/tenant.py` の依存関数が取り出し、テナントに属さない主体は 403。
  共有の表（利用者・グループ・ロール）は `shared/infrastructure/tenant_scope.py` の `TenantMembers` を
  入口にし、ルーターで `select(User)` を書かない。
- **全部の表が誰のものかを宣言する**（`shared/infrastructure/models/tenancy.py`）。テナントの表 /
  利用者に付く表 / 全体の表。宣言漏れは `tests/integration/test_table_tenancy.py` が落とし、テナントの
  削除もこの宣言に従って表を消す。
- **入口**はテナントごと（`/t/<slug>/login`）。SSO の連携先（発行者とクライアント ID）はテナントの行が
  持つ（ADR-0079 §4）。

## ログと監査の設計

「システムが何をしたか」（アプリログ・`log`）と「誰が何をしたか」（監査ログ・
`audit_log`）を別のテーブルとして持つ（ADR-0075 §1）。どちらも `requestId` を持つので、
1 リクエストの記録を両側から突き合わせられる。

書き手と読み手で責務が分かれている。

| | 書き手 | 読み手 |
|---|---|---|
| アプリログ | `shared/kernel/logging`（全レイヤーが `logging` で書く横断的関心事） | `bounded_contexts/audit/`（管理画面の検索） |
| 監査ログ | `bounded_contexts/audit/`（ルーターがユースケースを呼ぶ） | 同左 |

アプリログの書き込みだけ `shared/` に残しているのは、全モジュールが `logging` を使う
ため。書き込み側をコンテキストに閉じ込めると、全コードが audit コンテキストへ依存する。

監査に必要なリクエスト情報（`requestId`・IP・User-Agent・操作主体）は
`shared/kernel/logging/request_context.py` の `contextvars` で伝播する。ミドルウェアが
接続元を、認証依存関数が操作主体を設定するため、ルーターは追跡情報を引数で受け取らず、
「誰が」を渡し忘れて記録が空になることもない。

監査イベントは処理の途中では**控えに積むだけ**で（I/O なし・失敗しない）、リクエストの
処理が完全に終わってから**別トランザクションでまとめて書く**（audit コンテキストの
ミドルウェア）。理由は 2 つ。

- 失敗したログインは 401 で終わり、リクエストのセッションはロールバックされる。
  同じセッションで書くと最も記録したいイベントが消える。
- 処理の途中で別コネクションから書くと、SQLite ではリクエストのセッションが握った
  書き込みロックと衝突する（`database is locked`）。

書き込みは**素の ASGI ミドルウェア**で行う。FastAPI は `yield` を使う依存
（`get_db` の commit）をレスポンス送出の後に閉じるため、`BaseHTTPMiddleware` の
`call_next` が戻った時点ではまだセッションが開いている。記録の失敗では本処理を
落とさない（アプリログへ ERROR で残して続行する）。

実行者（`actor_user_id`）を入れるのは**認証済みのリクエストだけ**。未認証で叩ける
操作（ログイン失敗・パスワードリセット）は「誰がやったか」が分かっていないので、
分かっている「誰に対しての操作か」を `target` に入れる。

## 自己再起動の設計

管理画面から保存した設定のうち、起動時にしか読まれないもの（ログ・CORS）は
保存だけでは反映されない。`shared/kernel/restart/` がその橋渡しをする。

- 設定定義の `restart_scopes` が「反映にどのサービスの再起動が要るか」を宣言する。
- 管理 API は要求を DB（`system_settings` の `app.restart_request`）へ書く。
- 各プロセスは起動時に `RestartWatcher` を立て、自分宛の要求の token が変わったら
  自分自身を終了させる。復帰はコンテナの restart policy に任せる。

要求を DB 経由にするのは、管理 API を処理したプロセスと再起動すべきプロセスが
別だから（Gunicorn は複数ワーカー）。判定を時刻ではなく token の変化で行うのは、
時計のずれで再起動ループに陥らないようにするため（ADR-0074 §2）。

## 定期実行の設計

一定間隔で繰り返す仕事は `shared/kernel/scheduling` の `IntervalWorker` に載せる。
スケジューラのライブラリは入れていない（ADR-0075 §3）。

```python
start_interval_worker("log-retention", purge_expired_logs_once, 6 * 60 * 60)
```

- 仕事の中身は知らない。何を繰り返すかは呼び出し側が渡す。
- **渡す仕事は冪等でなければならない。** Gunicorn は複数ワーカーで動くので、同じ仕事が
  プロセスの数だけ走る。排他の仕組みは持たない。
- 起動直後に 1 回走り、以後は間隔ごとに走る。1 回の失敗ではスレッドを止めない
  （止まると以降が黙って動かなくなる）。
- `TESTING` のときは起動しない。

組み立て（ユースケース + Infrastructure の実装）は最も外側の層で行う。
Infrastructure は Application を import できないため
（例: `bounded_contexts/audit/presentation/log_retention.py`）。

## 設定管理の設計

`shared/kernel/settings/settings.py` の `ApplicationSettings` が
「**DB（system_settings テーブル）> 環境変数 > デフォルト値**」の優先順位で
値を解決する（ADR-0074 §1）。⚠ **環境変数は「配るときの初期値」**であって、
運用中に決め直す場所は管理画面である。

- DB 層は TTL キャッシュ付き。管理画面からの保存時は
  `SystemSettingService` が `invalidate()` を呼び即時反映する。
- DB 未接続（マイグレーション前等）では環境変数とデフォルト値のみで動く。読めない
  状態に入った／戻ったときだけログへ 1 行残す（TTL ごとに出すと溢れるため）。
- `DATABASE_URI` などブートストラップに必要なキーは DB 上書きの対象外
  （解決に DB 接続が必要なキーを DB から読むと再帰するため）。

## ログの設計

- `presentation/fastapi/middleware/request_logging.py` がリクエストごとに
  `requestId` を採番し、`contextvars` 経由で全ログレコードへ伝播する。
- `shared/kernel/logging/db_log_handler.py` が JSON 構造化ログを `log` テーブルへ
  書き込む。stdout への JSON 出力と併用する。
- PII 禁止。ユーザー識別子はハッシュ（`user.id_hash`）のみ。

**失敗の記録は `presentation/fastapi/error_handling.py` に集約する**（ADR-0075 §2）。
`HTTPException`・入力検証エラー・ドメイン例外は、送出された時点でルーターを抜けて
例外ハンドラが応答へ変えるため、ルーターに `logger` を足しても記録されない。

| 経路 | 記録するもの | ロガー |
|---|---|---|
| アクセスログ（ミドルウェア） | `http_request`（method / path / status / duration。認証済みなら `user_id_hash` も） | `app.request` |
| `HTTPException`・ドメイン例外 | `request_failed`（+ `error_code`） | `presentation.fastapi.error_handling` |
| 入力検証エラー | `request_validation_failed`（+ `invalid_fields`。値は入れない） | 同上 |
| 想定外の例外 | `unhandled_exception`（+ traceback） | 同上 |

- レベルはステータスコードから決める（`log_level_for_status()`）。5xx → ERROR、
  4xx → WARNING、401 と成功 → INFO。アクセスログと失敗の記録が同じ関数を使う。
- 死活監視・メトリクスのパス（`/healthz` `/readyz` `/api/health` `/metrics`）は
  **成功したらアクセスログに残さない**（失敗は残す）。
- 新しいドメイン例外ハンドラを足すときは `log_failed_request()` を呼ぶ。
- 想定外の例外は `InternalErrorMiddleware`（最も内側）が応答へ変える。ここで
  受け止めないと、アクセスログの 500 の行も、ログのまとめ書きも飛ばされる。
- ログ基盤自身の失敗は黙らせない。`DbLogHandler` は `handleError()`（stderr）で
  知らせ、設定の DB 読み取り不能は状態が変わったときだけ 1 行警告する。

## フロントエンド

`frontend/` は React + TypeScript + Vite の SPA スケルトン。

- `services/api.ts` — fetch ラッパー。JWT の保持・期限切れ時の refresh・401 処理。
- `store/` — 認証状態（React Context）。
- `pages/` — 画面単位。管理画面は scope で表示制御する。
- `i18n/` — 言語別 JSON（en / ja）。キーは英語。訳の抜けは
  `tests/unit/test_i18n_dictionaries.py` が検出する。
- `theme/` — テーマ（light / dark / system）。配色は `index.css` の CSS 変数で持ち、
  `<html data-theme>` を切り替えて解決する。
- 言語・テーマの既定値と選択肢は `GET /api/ui/settings`（公開）から受け取り、
  利用者の選択は `localStorage` に持つ（ADR-0080 §1）。
- ビルド成果物（`frontend/dist`）は FastAPI の `routers/spa.py` が配信する。
  開発時は Vite dev server（`npm run dev`）から API へプロキシする。
- テストは対象と同じ階層に `*.test.ts(x)` として置く（Vitest + jsdom +
  Testing Library）。描画が例外を投げることの検証には
  `src/test-support/renderErrors.ts` を使う。

## 命名規則

- Pydantic スキーマ: `〇〇Request` / `〇〇Response`
- リポジトリインターフェース: `I〇〇Repository`（Domain）、実装は `Sql〇〇Repository` 等
- ユースケース: 動詞句のクラス名（`CreateItem`、`ListItems`）
- 権限コード: `<資源>:<操作>`（例 `item:view`、`system-settings:write`）。見ると変えるは `:view` と `:write` に分ける（ADR-0084 §3）
