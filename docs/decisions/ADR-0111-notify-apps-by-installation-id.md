# ADR-0111: スマホアプリへの通知の宛先を、登録トークンから Firebase Installation ID（FID）へ移す

- 日付: 2026-11-04（決定）・2026-12-09（取り込み）
- 状態: 承認
- 関係: ADR-0081 §5（端末への通知は FCM）。flutterbase ADR-0013（アプリ側）。photonest ADR-0116（同じ形）

## 文脈

firebase_messaging 17 で、アプリが宛先を受け取る `getToken()`／`onTokenRefresh` が非推奨になった。
代わりの `register()`／`onRegistered` が渡すのは登録トークンではなく **FID**。FCM の HTTP v1 も
`message.token` を非推奨にし、`message.fid` を足した（「移る間は `token` の欄も FID を受け付ける」）。
持ち主が 2026-11-04 に「新しい方式に移る」と決め、DB は「種類の列を足す」を選んだ。

`app_device_tokens` に入っている宛先は、端末のアプリが新しい版になるまで登録トークンのまま。

## 決定

1. `app_device_tokens` に **`kind`（`token` / `fid`）** を足す。既にある行は全部 `token`。⚠ `token` の列は
   名前を変えず、「登録トークンか FID」の意味になる
2. 登録（`POST /api/notifications/device/register`）は `kind` を受ける。送らない古いアプリは `token`
3. 送るときは `kind` で欄を選ぶ（`fid` → `message.fid`、`token` → `message.token`）。**移る間は両方へ送る**
4. 消すのは今までどおり、FCM が `UNREGISTERED`（404）を返したとき

## 影響

- 古いアプリも新しいアプリも、途切れずに届く
- 派生アプリで FCM を使うなら、同じ移行（列と送り分け）を取り込む。取り込まないままでも、移る間は
  `kind` を読み飛ばして `message.token` で送るので届く
