import math
import board
import adafruit_as5600
import adafruit_tca9548a


class Encoder:
    _COUNTS_PER_REV = 4096.0

    def __init__(
        self,
        radius: float,
        i2c=None,
        ch_left: int = 0,
        ch_right: int = 1,
        invert_left: bool = True,
        invert_right: bool = False,
    ) -> None:
        try:
            self._i2c = i2c if i2c is not None else board.I2C()
            self._tca = adafruit_tca9548a.TCA9548A(self._i2c)
            self._sensor_left = adafruit_as5600.AS5600(self._tca[ch_left])
            self._sensor_right = adafruit_as5600.AS5600(self._tca[ch_right])
            self._radius = radius
            self._sign_left = -1.0 if invert_left else 1.0
            self._sign_right = -1.0 if invert_right else 1.0
            self.reset_base()
        except Exception as e:
            raise RuntimeError(f"エンコーダの初期化に失敗: {e}") from e

    def reset_base(self) -> None:
        self._prev_angle_left, self._prev_angle_right = self._get_angle()

    def _get_angle(self) -> tuple[float, float]:
        # AS5600.angle は 0..4095 の12bit値（ライブラリ仕様に合わせて要確認）
        scale = 360.0 / self._COUNTS_PER_REV
        angle_left = self._sign_left * self._sensor_left.angle * scale
        angle_right = self._sign_right * self._sensor_right.angle * scale
        return angle_left, angle_right

    @staticmethod
    def _angle_diff(current: float, previous: float) -> float:
        delta = current - previous
        if delta > 180.0:
            delta -= 360.0
        elif delta < -180.0:
            delta += 360.0
        return delta

    def get_delta_distance(self) -> tuple[float, float]:
        angle_left, angle_right = self._get_angle()

        delta_angle_left = self._angle_diff(angle_left, self._prev_angle_left)
        delta_angle_right = self._angle_diff(angle_right, self._prev_angle_right)

        self._prev_angle_left = angle_left
        self._prev_angle_right = angle_right

        distance_left = self._radius * math.radians(delta_angle_left)
        distance_right = self._radius * math.radians(delta_angle_right)

        return distance_left, distance_right