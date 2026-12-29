import math
import queue  # 不要になったが互換性のため残すなら別用途で
import threading
import time
from typing import Dict, Optional

import serial

from src.data_type import ImuData


class ImuReader:
    def __init__(self, port: str, baudrate: int, timeout: float = 0.1) -> None:
        self._port = port
        self._baudrate = baudrate
        self._timeout = timeout

        self._ser: Optional[serial.Serial] = None
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._latest_data: Optional[ImuData] = None

    def open(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._ser = serial.Serial(self._port, self._baudrate, timeout=self._timeout)
        self._ser.reset_input_buffer()  # 起動前に溜まった古い・中途半端なデータを破棄
        self._thread = threading.Thread(
            target=self._update, name="ImuReaderThread", daemon=True
        )
        self._thread.start()

    def _update(self) -> None:
        while not self._stop_event.is_set():
            if self._ser is None:
                break
            try:
                raw_line = self._ser.readline().decode("ascii", errors="ignore").strip()
                if not raw_line:
                    continue

                parsed = self.parse(raw_line)
                data = ImuData(
                    timestamp=time.monotonic(),
                    roll=parsed["roll"],
                    pitch=parsed["pitch"],
                    yaw=parsed["yaw"],
                    heading=parsed["degree"],  # [rad]統一なら math.radians(parsed["degree"])
                )
                with self._lock:
                    self._latest_data = data

            except (ValueError, IndexError):
                # 途中切れパケットやノイズはメインループを止めずに破棄
                continue
            except serial.SerialException as e:
                print(f"[ImuReader] Serial error: {e}")
                break

    def get_data(self) -> ImuData:
        with self._lock:
            if self._latest_data is not None:
                return self._latest_data
        return ImuData(
            timestamp=time.monotonic(),
            roll=float("inf"),
            pitch=float("inf"),
            yaw=float("inf"),
            heading=float("inf"),
        )

    def close(self) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
            self._thread = None
        if self._ser is not None and self._ser.is_open:
            self._ser.close()
            self._ser = None

    @staticmethod
    def parse(data: str) -> Dict[str, float]:
        parsed = data.split(",")
        if len(parsed) < 4:
            raise ValueError(f"Invalid IMU packet: {data!r}")
        return {
            "roll": float(parsed[0].split(":")[1]),
            "pitch": float(parsed[1].split(":")[1]),
            "yaw": float(parsed[2].split(":")[1]),
            "degree": float(parsed[3].split(":")[1]),
        }