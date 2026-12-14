---
title: ソフトウェアアーキテクチャ・責務分割仕様書
---

# 1. アーキテクチャ概要

Raspberry Pi Zero 2 W の限られた計算リソース（RAM 512MB）と I2C バスの排他制約を考慮し、**「メイン制御ループ（順序処理）」**を中心に据えつつ、待機時間の発生する入出力のみを**「軽量な並行スレッド（`threading`）」**へ切り出すハイブリッド構成を採用する。

```text
[UART受信スレッド] ──(Lock付き最新値上書き)──┐
  (sensors/imu_reader.py)                    │
                                             ▼
[カメラ推論スレッド] ─(Lock付き最新値上書き)─┼─▶ [メイン制御スレッド (20~50Hz 順序処理)]
  (vision/object_detection.py)               │      ├─ 1. 物理ピン(GPIO)読取
                                             │      ├─ 2. I2Cエンコーダ読取 (L/R直列)
                                             │      ├─ 3. 各スレッドから最新値取得
                                             │      ├─ 4. 自己位置推定・地図更新
                                             │      ├─ 5. 状態遷移(FSM)・PID演算・モーター出力
                                             │      └─ 6. ログキューへ非同期投入 (put_nowait)
                                             │                    │
                                             │                    ▼ (Queue: 非ブロッキング)
                                             │             [ログ保存スレッド]
                                             │               (monitor/logger.py)
```

## 1.1 並行設計の基本方針

1. **センサー系スレッドは「最新1件保持（Latest-Value Buffer）」に徹する**
   - キューに蓄積すると処理遅延時に古いデータで制御してしまうため、`threading.Lock` 保護下で常に最新の1件のみを上書きする。
   - 受け渡し用のデータ型（`src/data_type.py`）は `frozen=True`（イミュータブル）とし、スレッド間のデータ破壊を防ぐ。
2. **I2C バスはメインスレッドで直列実行する**
   - `TCA9548A` のチャンネル切り替え競合を防ぐため、左右 `AS5600` の読み取りはスレッドを分けずメインループ内で順序実行する。
3. **ログ保存は `queue.Queue` で非同期化する**
   - SDカードへの書き込み遅延で制御ループが止まるのを防ぐため、`put_nowait()` でキューへ投入し別スレッドで書き出す。
4. **安全停止（フェイルセーフ）の保証**
   - 全ワーカースレッドに `daemon=True` と `threading.Event` による停止処理を実装し、`main.py` の `finally` ブロックで必ずモーター停止・分離ピン OFF を最優先実行する。

---

# 2. 実行コンテキストの分離

| 実行環境 | 対象モジュール | 役割と制約 |
| :--- | :--- | :--- |
| **Arduino Pro Mini**<br>（C++ / 約100Hz） | `firmware/imu_preprocessing/` | Pololu 2738 の生値取得・キャリブレーション・姿勢角演算と UART 送信のみを行う。 |
| **RasPi 並行スレッド**<br>（`threading` / 並行I/O） | `sensors/imu_reader.py`<br>`vision/object_detection.py`<br>`monitor/logger.py` | ブロッキング待ち（UART受信・カメラ推論取得・SD書込）をメインループから隔離する。 |
| **RasPi メインスレッド**<br>（20〜50Hz 順序処理） | `sensors/encoder_reader.py`<br>`sensors/gpio_monitor.py`<br>`localization/*`, `mapping/*`<br>`core/*`, `motor/*` | I2Cバスの排他制御、自己位置推定、状態遷移（FSM）、PID制御・PWM出力を一定周期で直列実行する。 |

---

# 3. ディレクトリ構成

```text
RocketContest2026/
├─ config/
│   └─ cansat.ini                 # ピン番号・I2Cアドレス・機体寸法・PIDゲイン・閾値
├─ doc/
│   ├─ interface_design.md        # ハードウェアインターフェース仕様書
│   └─ software_architecture.md   # 本仕様書
├─ firmware/
│   └─ imu_preprocessing/
│       └─ imu_preprocessing.ino  # Arduino側 IMU前処理・UART送信ファームウェア
├─ log/                           # 走行ログ出力先（実データは .gitignore 対象）
├─ src/
│   ├─ __init__.py
│   ├─ main.py                    # エントリポイント・メインループ・安全停止
│   ├─ config_loader.py           # cansat.ini の読み込み・バリデーション
│   ├─ constants.py               # 物理定数・機体寸法定数
│   ├─ data_type.py               # 全モジュール共通データ型・Enum定義
│   ├─ core/
│   │   ├─ __init__.py
│   │   ├─ state_machine.py       # 全体状態遷移（FSM）・タイムアウト保護
│   │   └─ navigator.py           # 探索パターン・ターゲット誘導指令の生成
│   ├─ sensors/
│   │   ├─ __init__.py
│   │   ├─ imu_reader.py          # UART受信スレッド（Arduino IMU）
│   │   ├─ encoder_reader.py      # I2C読取（TCA9548A + 左右AS5600）
│   │   └─ gpio_monitor.py        # 物理ピン（着地・分離検知）監視・デバウンス処理
│   ├─ localization/
│   │   ├─ __init__.py
│   │   ├─ odometry.py            # エンコーダ差分からの移動量・旋回角算出
│   │   └─ estimator.py           # IMU姿勢とオドメトリの統合による自己位置推定
│   ├─ vision/
│   │   ├─ __init__.py
│   │   └─ object_detection.py    # AI Camera (IMX500) 推論取得・方位角誤差算出スレッド
│   ├─ mapping/
│   │   ├─ __init__.py
│   │   └─ grid_map.py            # 占有格子地図の更新・探索済み領域管理
│   ├─ motor/
│   │   ├─ __init__.py
│   │   ├─ pid_controller.py      # 方位角・速度 PID 演算ロジック
│   │   └─ motor.py               # PWM出力・左右モーター駆動・緊急停止
│   └─ monitor/
│       ├─ __init__.py
│       ├─ client.py              # 地上局モニターへのテレメトリ送信
│       └─ logger.py              # CSVログ非同期保存スレッド
└─ test/
    ├─ unit/                      # PC上で実行するロジック単体テスト
    └─ hardware/                  # 実機センサー単体確認・キャリブレーションスクリプト
```

---

# 4. モジュール別責務定義

## 4.1 マイコン・設定・共通基盤

| ファイルパス | 責務（やること） | 禁止事項（やらないこと） |
| :--- | :--- | :--- |
| `firmware/imu_preprocessing/`<br>`imu_preprocessing.ino` | ・Pololu 2738 からの I2C 読み取り<br>・キャリブレーション補正と姿勢角算出<br>・チェックサム付き UART パケット送信<br>・RasPi からのリセットコマンド受信 | ・走行判断や着地判定ロジックの実装 |
| `config/cansat.ini` | ・ピン番号、I2Cアドレス、UARTポート定義<br>・タイヤ径・トレッド幅、PIDゲイン<br>・タイムアウト秒数・ゴール判定閾値 | ・ソースコード内へのマジックナンバー直書きの放置 |
| `src/config_loader.py` | ・`cansat.ini` のパースと型変換<br>・設定不足時のデフォルト補完・バリデーション | ・ハードウェアの初期化や状態保持 |
| `src/constants.py` | ・物理定数（$\pi$, 12bit分解能 `4096` 等）<br>・機体寸法の定数保持 | ・実行中に変化する変数の保持 |
| `src/data_type.py` | ・全モジュール共通の `dataclass` / `Enum` 定義<br>・単位の統一（角度は `[rad]`、距離は `[m]`） | ・他モジュールや外部ライブラリのインポート |

## 4.2 入力・センサー層（`src/sensors/`, `src/vision/`）

| ファイルパス | 実行形態 | 入力 | 出力 | 責務と境界 |
| :--- | :--- | :--- | :--- | :--- |
| `sensors/imu_reader.py` | 並行スレッド | UART (`IF-001`) | `Optional[ImuData]` | UARTの1行受信・チェックサム検証・パースを行い、最新1件を `Lock` 付きで保持。`get_latest()` で非ブロッキング提供。 |
| `sensors/encoder_reader.py` | メインスレッド<br>（同期） | I2C (`IF-003~005`) | `EncoderRawData` | `TCA9548A` の Ch0 / Ch1 を順次切り替え、左右 `AS5600` の12bit生角度（`0~4095`）を取得。距離換算は行わない。 |
| `sensors/gpio_monitor.py` | メインスレッド<br>（同期） | GPIO (`IF-008`) | `PinStatus` | 物理ピン（フライトピン/着地スイッチ）の論理レベル読取とデバウンス（チャタリング除去）・ラッチ保持を行う。 |
| `vision/object_detection.py` | 並行スレッド | CSI (`IF-006`) | `DetectionResult` | Raspberry Pi AI Camera (IMX500) から推論メタデータを取得し、ターゲットの水平方位誤差 `bearing_rad` と画面占有率を算出して最新1件を保持。 |

## 4.3 状態推定・環境認識層（`src/localization/`, `src/mapping/`）

ハードウェアに一切依存しない純粋な数値計算層として実装し、保存済みログ CSV を用いた PC 上でのオフライン検証を可能にする。

| ファイルパス | 入力 | 出力 | 責務と境界 |
| :--- | :--- | :--- | :--- |
| `localization/odometry.py` | `EncoderRawData`（前回・今回） | `WheelOdometry` | 12bit生値のラップアラウンド（`4095 ↔ 0` 跨ぎ）補正、タイヤ径・トレッド幅を用いた左右輪移動量・旋回角変位の算出。 |
| `localization/estimator.py` | `ImuData`, `WheelOdometry`, `dt` | `Pose2D` | IMU方位角とオドメトリ移動量を統合し、ローカル座標系での現在位置 $(x, y, \text{yaw})$ を推定。スリップ検出時の補正も担当。 |
| `mapping/grid_map.py` | `Pose2D`, `DetectionResult` | グリッド地図状態 | 走行済みエリアの記録（探索効率化）や障害物・ターゲット推定位置の2次元グリッド管理。モーター制御は行わない。 |

## 4.4 意思決定・駆動・監視層（`src/core/`, `src/motor/`, `src/monitor/`）

| ファイルパス | 実行形態 | 入力 | 出力 | 責務と境界 |
| :--- | :--- | :--- | :--- | :--- |
| `core/state_machine.py` | メインスレッド | `PinStatus`, `ImuData`, `Pose2D`, `DetectionResult` | `(MissionState, DriveCommand)` | 状態遷移（`STANDBY` → `DESCENDING` → `LANDED` → `SEARCH` → `APPROACH` → `GOAL`）の判定、分離通電フラグ管理、タイムアウト保護。 |
| `core/navigator.py` | メインスレッド | `Pose2D`, `DetectionResult`, 地図状態 | `DriveCommand` | `SEARCH` 時の探索パターン生成（渦巻き・グリッド探索）と `APPROACH` 時の目標方位角計算。 |
| `motor/pid_controller.py` | メインスレッド | 目標値, 現在値, `dt` | 制御操作量 | 方位角PID・速度PIDの純粋な演算（アンチワインドアップ・出力リミット処理を含む）。GPIOは操作しない。 |
| `motor/motor.py` | メインスレッド | `DriveCommand`, 現在方位 | `MotorOutput` + PWM出力 | `pid_controller` を用いて左右デューティ比を計算し、モータードライバへPWM出力する。`stop()` による即時停止を保証。 |
| `monitor/logger.py` | 並行スレッド | `TelemetryPacket` | CSVファイル / 通信 | `queue.Queue` からデータを取り出し、SDカードへのCSV追記や地上局モニター（`client.py`）への送信を非同期実行。 |
| `src/main.py` | メインスレッド | 設定・各モジュール | アプリケーション制御 | 全体の初期化、ワーカースレッドの `start()` / `stop()`、メインループ周期管理、`finally` での `emergency_stop()` 保証。 |

---

# 5. モジュール間の依存関係ルール

循環インポートと密結合を防ぐため、モジュール間の `import` は以下の階層における**上位から下位への一方向のみ**に制限する。

```text
[Level 3: 統合]       main.py
                         │
[Level 2: 制御・推定] core/ , localization/ , mapping/ , motor/ , monitor/
                         │
[Level 1: ハード抽象] sensors/ , vision/ , config_loader.py
                         │
[Level 0: 共通基盤]   data_type.py , constants.py   （※他モジュールへの依存禁止）
```

- **同階層間の直接参照禁止:** 例として `motor/` から `vision/` や `localization/` を直接インポートしない。データの受け渡しは必ず `main.py` および `core/` を経由して `data_type.py` の型で行う。