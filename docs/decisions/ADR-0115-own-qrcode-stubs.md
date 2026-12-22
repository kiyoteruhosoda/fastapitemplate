# ADR-0115: qrcode の型は自前の stub で持ち、types-qrcode（と Pillow）を入れない

- 日付: 2026-12-22
- 状態: 承認

## 文脈

QR は SVG で描くので、このアプリの Python は Pillow を使わない。それでも入っていたのは、mypy のための `types-qrcode` が
Pillow に依存しているから。2026-12-22 に Pillow 13.0.0 の CVE-2026-137940 が公開され（直した版は未公開）、
使っていない部品の弱点で依存の検査が落ちる形になった。

## 決定

`types-qrcode` を外し、使っている分（`qrcode.make` と `SvgPathImage`）だけの型を `stubs/qrcode/` に置く。
mypy は `mypy_path` で読む。

## 理由

- 使わない部品を持たなければ、その弱点に付き合わずに済む。検査に例外を足す必要も無い（持ち主の決定: 簡単なものは自作で済ませる）
- 採らなかった案: 検査から除く（直した版が出た後も例外が残りやすい）／uv の `override-dependencies` で Pillow だけ落とす
  （後で本当に使うとき黙って入らない）／qrcode の型の検査をやめる

## 影響

- qrcode のほかの機能を使うときは、`stubs/qrcode/` に型を足す（足りなければ mypy が落ちる）
- 本番の動きは変わらない（`types-qrcode` は開発用）
