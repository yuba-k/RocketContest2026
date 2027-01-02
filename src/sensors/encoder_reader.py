import time
from typing import Optional

import adafruit_as5600
import adafruit_tca9548a
import board

from src.data_type import EncoderRawData


class EncoderReader:
    """IF-003~005: TCA9548A経由で左右AS5600の12bit生角度を読み取るクラス"""

    def __init__(
        self,
        i2c=None,
        ch_left: int = 0,
        ch_right: int = 1,
        retries: int = 2,
    ) -> None:
        try:
            self._i2c = i2c if i2c is not None else board.I2C()
            self._tca = adafruit_tca9548a.TCA9548A(self._i2c)
            self._sensor_left = adafruit_as5600.AS5600(self._tca[ch_left])
            self._sensor_right = adafruit_as5600.AS5600(self._tca[ch_right])
            self._retries = retries
        except Exception as e:
            raise RuntimeError(f"エンコーダの初期化に失敗: {e}") from e

    def read(self) -> Optional[EncoderRawData]:
        """左右の12bit生値 (0 ~ 4095) を取得する。I2Cエラー時はNoneを返す"""
        for _ in range(self._retries + 1):
            try:
                left_raw = int(self._sensor_left.angle)
                right_raw = int(self._sensor_right.angle)
                return EncoderRawData(
                    timestamp=time.monotonic(),
                    left_raw=left_raw,
                    right_raw=right_raw,
                )
            except OSError:
                time.sleep(0.002)
        return None