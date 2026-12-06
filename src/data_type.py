from dataclasses import dataclass
from enum import Enum, auto


class MissionState(Enum):
    """CanSatのミッション状態遷移（FSM）定義"""
    STANDBY = auto()         # 地上待機・キャリブレーション完了待ち
    DESCENDING = auto()      # ロケット放出・パラシュート降下中
    LANDED = auto()          # 着地検知・分離機構作動（ニクロム線溶断など）
    SEARCH = auto()          # ターゲット探索走行
    APPROACH = auto()        # AIカメラ認識に基づくターゲット誘導接近
    GOAL = auto()            # ゴール到達・停止完了
    EMERGENCY_STOP = auto()  # 異常検知・フェイルセーフ停止


@dataclass(frozen=True)
class PinStatus:
    """IF-008: 物理ピン（着地・分離検知スイッチ）の状態"""
    timestamp: float
    is_triggered: bool      # デバウンス確定後の状態（True = 着地/分離検知済み）
    raw_level: bool         # 生のGPIO論理レベル（ログデバッグ用）


@dataclass(frozen=True)
class ImuData:
    """IF-001/002: Arduino Pro Mini (Pololu 2738) からUART受信する姿勢・加速度データ"""
    timestamp: float
    roll: float       # [rad] ロール角
    pitch: float      # [rad] ピッチ角
    yaw: float        # [rad] ヨー角（方位角）
    heading: float     # [rad] 方位角 (0~2pi)


@dataclass(frozen=True)
class EncoderRawData:
    """IF-003~005: TCA9548A経由で左右AS5600から取得する12bit生角度データ"""
    timestamp: float
    left_raw: int     # 0 ~ 4095
    right_raw: int    # 0 ~ 4095


@dataclass(frozen=True)
class WheelOdometry:
    """オドメトリ計算結果（1ステップあたりの移動量）"""
    timestamp: float
    delta_left_m: float    # [m] 左輪移動距離
    delta_right_m: float   # [m] 右輪移動距離
    delta_distance: float  # [m] 機体中心の並進移動量
    delta_yaw: float       # [rad] エンコーダ由来の旋回角変位


@dataclass(frozen=True)
class Pose2D:
    """localization層が出力する推定自己位置（ローカル座標系）"""
    timestamp: float
    x: float          # [m] 東方向または初期前方
    y: float          # [m] 北方向または初期左方
    yaw: float        # [rad] 現在の機体方位角


@dataclass(frozen=True)
class DetectionResult:
    """IF-006: Raspberry Pi AI Camera (IMX500) によるターゲット検出結果"""
    timestamp: float
    detected: bool
    label: str
    confidence: float       # 信頼度 (0.0 ~ 1.0)
    bearing_rad: float      # [rad] カメラ中心からの水平方位誤差（左正/右負など座標系を統一）
    bbox_area_ratio: float  # バウンディングボックスの画面占有率 (0.0 ~ 1.0)


@dataclass(frozen=True)
class DriveCommand:
    """core層からmotor層へ渡す目標走行指令"""
    target_linear_vel: float   # 目標並進速度 [m/s] または基準スロットル (-1.0 ~ 1.0)
    target_yaw: float          # 目標方位角 [rad]（方位PID制御用）
    turn_rate: float = 0.0     # 直接旋回指令（探索時のその場旋回用 -1.0 ~ 1.0）


@dataclass(frozen=True)
class MotorOutput:
    """motor層が最終的にハードウェアへ出力するPWMデューティ比"""
    left_duty: float   # -1.0（最大後退） ~ +1.0（最大前進）
    right_duty: float  # -1.0（最大後退） ~ +1.0（最大前進）


@dataclass(frozen=True)
class TelemetryPacket:
    """monitor層がログ保存・地上局送信に使うスナップショット"""
    timestamp: float
    state: MissionState
    pose: Pose2D
    imu: ImuData
    detection: DetectionResult
    motor: MotorOutput