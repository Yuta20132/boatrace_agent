# boatrace_agent

ボートレース予測（`predictor`）の出力を検証し、根拠付きの解説を生成するエージェント。
詳細な設計は `document/boatrace_agent_design.md` を参照してください。

## セットアップ（Docker Compose）

```bash
cp .env.example .env
docker compose build
```

## 実行例

```bash
# dry-run（DBに書き込まず、フィクスチャ入力から検証済みJSONを返す）
docker compose run --rm agent analyze --prediction-id pred_001 --dry-run --input /path/to/prediction.json

# 本番実行（DB保存）
docker compose run --rm agent analyze --prediction-id pred_001

# 未処理の予測をまとめて処理
docker compose run --rm agent process-pending --limit 10

# テスト実行
docker compose run --rm --entrypoint python agent -m pytest
```

## マイグレーション

`agent` は自サービス所有のテーブル（`race_analyses`）のみを Alembic で管理します。

```bash
docker compose run --rm --entrypoint alembic agent upgrade head
```

## ミニPCで予測を参照する

予測3表にSELECT権限だけを持つユーザーの DATABASE_URL を .env.reader に設定する。既存の共有MySQLを参照し、ローカルMySQLや解説ジョブは起動しない。

```sh
docker compose -f compose.reader.yaml run --rm -T reader read-prediction --prediction-id "$ID"
```

通常は公開済みliveのみ。末尾に --replay を付けると検証用の非公開replayだけを読む。120通りと予測時点までに利用可能な根拠を PredictionSetInput としてJSON出力する。出力ファイルは analyze --dry-run --input で使用できる。
