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

## ミニPCでの解説生成と保存

初回は管理用接続で Alembic を適用する。移行履歴には agent_alembic_version を使う。
.env.worker（権限600）の DATABASE_URL は、prediction_sets、trifecta_predictions、prediction_evidence、paper_decisions に SELECT、race_analyses に SELECT・INSERT・UPDATE を持つ専用ユーザーとする。精算や結果は参照しない。

```sh
docker compose -f compose.worker.yaml build worker
docker compose -f compose.worker.yaml run --rm -T worker process-pending --dry-run
docker compose -f compose.worker.yaml up -d worker
docker compose -f compose.worker.yaml ps
docker compose -f compose.worker.yaml logs --tail 30 worker
```

15秒ごとに公開済みの大村の live 予測を最大10件処理する。8モデルの確率と投票結果、展示時気象、級別、全国勝率差から判定を検算し、一致した解説だけを保存する。固定ルールによる生成で外部LLMは呼ばない。API側では予測自体の公開条件も適用する。

process-pending --replay は検証用予測のみを処理し、解説の公開時刻はNULLのままにする。--dry-run 併用で保存せずに件数と状態を確認できる。analyze --dry-run --input はファイルからの基本解説用で、DBの購入条件は参照しない。

同一予測と同じ設定版の完了行は変更しない。処理中断時は120秒後に再取得する。入力不整合は failed で本文を残さない。再処理が必要な場合は原因を修正し、configs/base.yaml の rule_version を更新して再ビルドする。ヘルスチェックは巡回の成功を示す。失敗件数はログまたは race_analyses の status、error_code で確認する。
