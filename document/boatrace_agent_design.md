# boatrace_agent 設計書

**初期設計案｜Python・uv・Docker Compose・MySQL**

## 1. 目的と責務

大村12Rの画面を開いたときに「どの組番の確率が高いか」「展示で確認できた事実は何か」「判断に使えない情報は何か」を短く読めるようにする。利用者が判断するための情報を示す。投票処理は扱わない。

| 処理 | 担当 |
|---|---|
| 確率の計算・補正、入力時点の固定 | predictor |
| 上位候補・差・欠損の計算、根拠の検証、文章の組み立て | agentのPython処理 |
| 重要な情報の選択と並べ方 | 初期版は固定ルール。拡張時にLLMを比較 |
| 公開済み予測と対応する解説の返却 | API |

最初に固定ルールで再現可能な解説を作る。LLMの利用は、同じレースで比較して読みやすさや判断に役立つ情報量が改善するかを確認して決める。

## 2. 予測・解説・画面の共通仕様 v1

```mermaid
flowchart TD
  A["crawler・取得履歴と収集データ"] --> B["predictor・締切5分前の予測"]
  B --> C["予測一式と入力の記録"]
  C --> D["agent・根拠を選択"]
  D --> E["検証済みの解説"]
  C --> F["FastAPI"]
  E --> F
  A --> F
  F --> G["React・レース詳細"]
```

大村（24）の通常の6艇レースから始める。以下の例は架空のデータ。日時はUTCのISO 8601、開催日は日本時間の日付。MySQLのBIGINT識別子はJSONでは文字列、艇番は整数、確率は0〜1で渡す。

| キー | 意味 |
|---|---|
| race_id | crawlerの races.id。開催日・場番号・レース番号の組でも検索できる |
| run_id | predictorの学習実行を一意に表す文字列。実験名と実行IDを含める |
| prediction_id | 1レース・1モデル実行・1基準時刻・1入力版に対する不変の予測ID |
| prediction_at_utc | 当時の race_programs.closed_at_utc から5分を引いた入力の基準時刻 |
| published_at_utc | 予測または解説を利用可能にした時刻。基準時刻とは別に記録する |
| analysis_id | 1回の解説を識別するID。必ず1つの prediction_id に対応する |

### データの受け渡し

predictorの初期出力はParquet。連携時に以下のテーブルを追加する案とする。既存の収集用26テーブルにこれらは含まれない。各サービスが自分のテーブルのマイグレーションを管理し、他サービスのテーブルは読み取り専用とする。

| 所有者・追加テーブル | 保存単位と主要列 |
|---|---|
| predictor / prediction_sets | prediction_id を主キーに race_id、run_id、prediction_at_utc、closed_at_utc、input_hash、mode、published_at_utc。race_id・run_id・prediction_at_utc・input_hash・mode で一意 |
| predictor / trifecta_predictions | prediction_id と first_entry・second_entry・third_entry が複合主キー。probability を丸めず保存 |
| predictor / prediction_evidence | prediction_id と evidence_id が複合主キー。metric、entry_number、value、unit、source_table、fetch_id、available_at_utc を保存 |
| agent / race_analyses | analysis_id を主キーに prediction_id、version_key、status、payload、attempts、error_code、published_at_utc。prediction_id・version_key で一意 |

初回はParquetを読む変換処理で組番を検査し、推論時に記録した入力証跡と同時にDBへ保存する。証跡のない既存ファイルは検証用に限定する。1レース120組が揃い、重複・同一艇の繰り返し・非有限値がなく、各確率が0〜1、総和と1との差が1e-6以内なら一括コミットする。

- 予測の入力は source_fetches.available_at_utc がNULLでなく基準時刻以下のものだけ。変更時は新しい prediction_id を発行する。
- 通常画面では mode=live かつ採用中の run_id の公開済み予測を選ぶ。過去データでの再計算は mode=replay として分離する。
- 解説は画面に表示する prediction_id と一致するものだけを返す。解説を待つ間も確率は閲覧できる。
- 同じ時点の画面を再現する場合は、予測と解説それぞれの公開時刻も画面の参照時刻以下に絞る。実際の結果は別に扱う。

## 3. 処理手順

1. predictorの公開後にワーカーが未処理の予測を取得する。レース単位で対象を固定し、実行中に別の予測へ切り替えない。
2. 120組を確率降順、同率なら艇番の辞書順に並べる。各艇の1着確率はその艇が1着の20組を合計する。表示時にだけ百分率へ丸める。
3. 入力証跡の時刻・単位・艇番を検査する。対象レースの本番ST、確定着順、結果時気象、払戻、締切後オッズは除外する。
4. 展示タイムが6艇分あれば最速・同率・平均との差を計算する。欠損時は揃っている艇数を表示し、全艇順位を断定しない。
5. 予測と観測事実を別の項目に整理する。特徴量の寄与が算出されていない限り、展示が予測の原因だとは説明しない。
6. 根拠の参照先と本文の数値を照合し、検証済みのJSONだけを公開する。画面からのGETでは生成しない。

### 入力例

下記は120組を検証した後の要約。元の全組番は predictor 側に保持する。

```json
{
  "prediction_id": "pred_001",
  "race_id": "48201",
  "prediction_at_utc": "2026-12-19T11:35:00Z",
  "top": [{"combination": [1, 3, 2], "probability": 0.084}],
  "evidence": [
    {"evidence_id": "e1", "metric": "exhibition_time_sec", "entry_number": 1,
     "value": 6.72, "unit": "s", "source_table": "entry_previews",
     "fetch_id": "871", "available_at_utc": "2026-12-19T11:32:00Z"}
  ],
  "missing": ["original_exhibitions"]
}
```

### 公開例

```json
{
  "analysis_id": "ana_001",
  "prediction_id": "pred_001",
  "status": "ready",
  "published_at_utc": "2026-12-19T11:35:12Z",
  "payload": {
    "summary": "3連単の予測確率は1-3-2が最も高く、8.4%です。",
    "observations": [
      {"text": "1号艇の通常展示タイムは6.72秒です。", "evidence_ids": ["e1"]}
    ],
    "limitations": ["独自展示は基準時刻までに確認できませんでした。"]
  }
}
```

## 4. LLMの利用と障害時の処理

LLMには候補ID、根拠ID、欠損フラグを含む小さな入力を渡す。出力は候補IDと根拠IDの順序、注意点のコードに制限し、数値や艇番はPythonで元データから埋める。外部コメントは引用データとして隔離し、モデルにSQL実行や外部アクセスの権限を与えない。

| 状況 | 動作 |
|---|---|
| 同一予測・同一設定の再実行 | version_key にルール版・モデル・プロンプト・出力形式の版を含め、一意制約で二重登録を防ぐ |
| 実行中にワーカーが停止 | runningのリース期限を管理し、期限切れだけ再取得する。所有トークンが一致した処理だけが公開できる |
| LLMのタイムアウト、未知のID | 固定ルールで生成し、status=fallback として公開。理由は内部ログへ記録 |
| 証跡が未来、予測が不正 | failed。本文を公開せず、エラーコードを記録する |
| 入力後に欠場・中止を確認 | APIが現状の警告を返す。旧予測を有効な候補として再提示しない |

ワーカー用に race_analyses に lease_until_utc、worker_token、updated_at_utc を追加する。状態は pending → running → ready / fallback / failed。通常の完了行は更新せず、ルール変更時は別版を作る。

## 5. 初期構成とCLI案

```text
boatrace_agent/
├── AGENTS.md
├── README.md
├── Dockerfile
├── docker-compose.yaml
├── pyproject.toml
├── uv.lock
├── .env.example
├── configs/base.yaml
├── prompts/selection_v1.md
├── migrations/
├── src/boatrace_agent/
│   ├── cli.py
│   ├── config.py
│   ├── repositories/{predictions,analyses}.py
│   ├── schemas/{inputs,outputs}.py
│   ├── services/{ranking,evidence,selection,render,validate}.py
│   ├── clients/llm.py
│   └── jobs/analyze.py
└── tests/{fixtures,unit,integration}/
```

中括弧は同じ階層のファイルをまとめた表記。TyperでCLI、Pydanticで入出力検証、SQLAlchemyとPyMySQLでDB接続、Alembicで自分のテーブルだけを管理する。ComposeのagentサービスにCLIを設定する。

```bash
docker compose run --rm agent analyze --prediction-id pred_001 --dry-run
docker compose run --rm agent analyze --prediction-id pred_001
docker compose run --rm agent process-pending --limit 10
docker compose run --rm --entrypoint python agent -m pytest
```

dry-runではDBに書き込まず、既定では外部LLMを呼ばない。ミニPCでは予測公開後の起動と定期的な未処理分の回収を組み合わせる。処理時間、失敗件数、代替生成率、締切後に完成した件数を記録する。

## 6. 実装順と受け入れテスト

- [ ] Phase 1　固定データから120組を検証し、各艇の1着確率の総和が1になることを確認する。
- [ ] Phase 2　固定ルールで解説を生成し、欠損、同率、未来の取得履歴をテストする。
- [ ] Phase 3　DB保存とAPI連携を追加し、同時実行でも同一版が1行だけ公開されることを確認する。
- [ ] Phase 4　LLM選択を任意で有効化する。架空の根拠IDや障害を注入し、固定ルールで代替できることを確認する。
- [ ] Phase 5　大村の実データで誤った数値・根拠の件数、処理時間、生成費用を比較する。誤った数値を含む出力は公開しない。
