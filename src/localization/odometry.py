import math
from typing import Optional

from src.data_type import EncoderRawData, WheelOdometry


class OdometryCalculator:
    """AS5600の12bit生値から移動量・旋回角変位を算出する純粋計算クラス"""

    _COUNTS_PER_REV = 4096

    def __init__(
        self,
        wheel_radius: float,
        tread_width: float,
        invert_left: bool = True,
        invert_right: bool = False,
    ) -> None:
        self._radius = wheel_radius
        self._tread = tread_width
        self._sign_left = -1.0 if invert_left else 1.0
        self._sign_right = -1.0 if invert_right else 1.0
        self._prev_raw: Optional[EncoderRawData] = None

    def reset(self, initial_raw: EncoderRawData) -> None:
        self._prev_raw = initial_raw

    @classmethod
    def _count_diff(cls, current: int, previous: int) -> int:
        delta = current - previous
        half = cls._COUNTS_PER_REV // 2
        if delta > half:
            delta -= cls._COUNTS_PER_REV
        elif delta < -half:
            delta += cls._COUNTS_PER_REV
        return delta

    def update(self, current: EncoderRawData) -> WheelOdometry:
        if self._prev_raw is None:
            self._prev_raw = current
            return WheelOdometry(
                timestamp=current.timestamp,
                delta_left_m=0.0,
                delta_right_m=0.0,
                delta_distance=0.0,
                delta_yaw=0.0,
            )

        d_left_cnt = self._sign_left * self._count_diff(current.left_raw, self._prev_raw.left_raw)
        d_right_cnt = self._sign_right * self._count_diff(current.right_raw, self._prev_raw.right_raw)
        self._prev_raw = current

        rad_per_count = (2.0 * math.pi) / self._COUNTS_PER_REV
        delta_left_m = self._radius * d_left_cnt * rad_per_count
        delta_right_m = self._radius * d_right_cnt * rad_per_count

        delta_distance = (delta_left_m + delta_right_m) * 0.5
        delta_yaw = (delta_right_m - delta_left_m) / self._tread

        return WheelOdometry(
            timestamp=current.timestamp,
            delta_left_m=delta_left_m,
            delta_right_m=delta_right_m,
            delta_distance=delta_distance,
            delta_yaw=delta_yaw,
        )