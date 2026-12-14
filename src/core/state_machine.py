import time
from typing import Optional, Tuple

from src.data_type import DetectionResult, DriveCommand, ImuData, MissionState, PinStatus, Pose2D

class StateMachine:
    """
    CanSat全体の状態遷移(FSM)と行動決定を管理するクラス
    """
    def __init__(self) -> None:
        self.state: MissionState = MissionState.STANDBY
        self.should_burn_separation: bool = False

    def _transition_to(self, new_state: MissionState, now: float) -> None:
        if self.state != new_state:
            print(f"[FSM] {self.state.name} -> {new_state.name}")
            self.state = new_state
            self._state_entered_at = now

    def update(
            self,
            now: float,
            pin: PinStatus,
            imu: Optional[ImuData],
            pose: Pose2D,
            detection: DetectionResult,
    ) -> Tuple[MissionState, DriveCommand]:
        """_summary_
        1制御周期ごとの状態更新と走行指令の生成を行う．
        戻り値：現在のMissionState, DriveCommand
        """
        elapsed_in_state = now - self._state_entered_at
        self.should_burn_separation = False

        match self.state:
            case MissionState.STANDBY:
                #物理ピン検知
                if pin.is_triggered:
                    self._transition_to(MissionState.DESCENDING, now)
                return self.state, DriveCommand(target_linear_vel=0.0, target_yaw=pose.yaw)

            case MissionState.DESCENDING:
