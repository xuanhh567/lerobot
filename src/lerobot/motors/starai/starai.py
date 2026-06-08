#!/usr/bin/env python

# Copyright 2026 The HuggingFace Inc. team. All rights reserved.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

from __future__ import annotations

import logging
import time
from collections.abc import Sequence
from copy import deepcopy
from enum import Enum
from typing import Any

from lerobot.motors.encoding_utils import decode_sign_magnitude, encode_sign_magnitude
from lerobot.motors.motors_bus import Motor, MotorCalibration, MotorNormMode, MotorsBus, NameOrID, Value
from lerobot.utils.errors import DeviceNotConnectedError
from lerobot.utils.import_utils import require_package

from .tables import MODEL_NUMBER_TABLE

DEFAULT_PROTOCOL_VERSION = 0
DEFAULT_BAUDRATE = 1_000_000
DEFAULT_TIMEOUT_MS = 1000

DEFAULT_ACC_TIME = 50
DEFAULT_DEC_TIME = 50
DEFAULT_MOTION_TIME = 200

NORMALIZED_DATA = ["Goal_Position", "Present_Position"]

logger = logging.getLogger(__name__)


class DriveMode(Enum):
    NON_INVERTED = 0
    INVERTED = 1


class TorqueMode(Enum):
    ENABLED = 1
    DISABLED = 0


class StaraiMotorsBus(MotorsBus):
    default_baudrate = DEFAULT_BAUDRATE
    default_timeout = DEFAULT_TIMEOUT_MS
    model_number_table = deepcopy(MODEL_NUMBER_TABLE)
    model_ctrl_table = {model: {} for model in MODEL_NUMBER_TABLE}
    model_encoding_table = {model: {} for model in MODEL_NUMBER_TABLE}
    model_resolution_table = {model: 4096 for model in MODEL_NUMBER_TABLE}
    normalized_data = deepcopy(NORMALIZED_DATA)

    def __init__(
        self,
        port: str,
        motors: dict[str, Motor],
        calibration: dict[str, MotorCalibration] | None = None,
        protocol_version: int = DEFAULT_PROTOCOL_VERSION,
        default_motion_time: int = DEFAULT_MOTION_TIME,
    ):
        self.port = port
        self.motors = motors
        self.calibration = calibration if calibration else {}
        self.protocol_version = protocol_version
        self.apply_drive_mode = True
        self.default_motion_time = default_motion_time
        self.port_handler = self._make_port_handler()

        self._id_to_model_dict = {m.id: m.model for m in self.motors.values()}
        self._id_to_name_dict = {m.id: motor for motor, m in self.motors.items()}
        self._model_nb_to_model_dict = {v: k for k, v in self.model_number_table.items()}

        self._validate_motor_ids()

    def _make_port_handler(self) -> Any:
        require_package("fashionstar-uart-sdk", extra="starai", import_name="fashionstar_uart_sdk")
        from fashionstar_uart_sdk.uart_pocket_handler import PortHandler as StaraiPortHandler

        return StaraiPortHandler(self.port, self.default_baudrate)

    def _make_sync_position_control_options(
        self,
        motor_id: int,
        target_position: int,
        motion_time: int,
    ) -> Any:
        require_package("fashionstar-uart-sdk", extra="starai", import_name="fashionstar_uart_sdk")
        from fashionstar_uart_sdk.uart_pocket_handler import SyncPositionControlOptions

        return SyncPositionControlOptions(
            motor_id,
            target_position,
            motion_time,
            0,
            DEFAULT_ACC_TIME,
            DEFAULT_DEC_TIME,
        )

    def _validate_motor_ids(self) -> None:
        if len(self._id_to_name_dict) != len(self.motors):
            raise ValueError(f"Some motors have the same id!\n{self}")
        unknown_models = {m.model for m in self.motors.values()} - set(self.model_number_table)
        if unknown_models:
            raise ValueError(f"Unsupported StarAI motor model(s): {sorted(unknown_models)}")

    def _get_motors_list(self, motors: NameOrID | Sequence[NameOrID] | None) -> list[str]:
        if motors is None:
            return list(self.motors)
        if isinstance(motors, str):
            return [motors]
        if isinstance(motors, int):
            return [self._id_to_name_dict[motors]]
        if isinstance(motors, Sequence):
            return [m if isinstance(m, str) else self._id_to_name_dict[m] for m in motors]
        raise TypeError(motors)

    @property
    def is_connected(self) -> bool:
        return self.port_handler.is_open

    def connect(self, handshake: bool = True) -> None:
        self.port_handler.openPort()
        if handshake:
            for name, motor in self.motors.items():
                if not self.port_handler.ping(motor.id):
                    raise ConnectionError(f"StarAI motor '{name}' not found on id {motor.id}.")
        self.disable_torque(mode="unlocked")
        self.port_handler.ResetLoop(0xFF)
        logger.debug("%s connected.", self.__class__.__name__)

    def disconnect(self, disable_torque: bool = True) -> None:
        if disable_torque and self.is_connected:
            self.disable_torque()
        self.port_handler.closePort()
        logger.debug("%s disconnected.", self.__class__.__name__)

    def _assert_protocol_is_compatible(self, instruction_name: str) -> None:
        return

    def _handshake(self) -> None:
        return

    def _find_single_motor(self, motor: str, initial_baudrate: int | None = None) -> tuple[int, int]:
        raise NotImplementedError("StarAI setup_motor is not supported by this bus.")

    def configure_motors(
        self,
        return_delay_time: int = 0,
        maximum_acceleration: int = 254,
        acceleration: int = 254,
    ) -> None:
        return

    def set_half_turn_homings(
        self, motors: NameOrID | Sequence[NameOrID] | None = None
    ) -> dict[NameOrID, Value]:
        names = self._get_motors_list(motors)
        return dict.fromkeys(names, 0)

    def _get_half_turn_homings(self, positions: dict[NameOrID, Value]) -> dict[NameOrID, Value]:
        return dict.fromkeys(positions, 0)

    def _read_fresh_monitor_positions(self, servos_id: dict[str, int]) -> dict[str, float]:
        handler = self.port_handler
        if hasattr(handler, "send_sync_servo_monitor") and hasattr(handler, "servos"):
            handler.send_sync_servo_monitor(servo_ids=list(servos_id.values()))
            return {name: handler.servos[motor_id].angle_monitor for name, motor_id in servos_id.items()}

        monitor_data = handler.sync_read["Monitor"](servos_id)
        return {name: monitor_data[name].current_position for name in servos_id}

    @staticmethod
    def _degrees_to_raw(position_degrees: float) -> int:
        bounded = min(180.0, max(-180.0, position_degrees))
        return int((bounded + 180.0) / 360.0 * 4096)

    def _normalize_motor_value(self, motor: str, value: Value) -> float:
        if not self.calibration:
            raise RuntimeError(f"{self} has no calibration registered.")

        min_ = self.calibration[motor].range_min
        max_ = self.calibration[motor].range_max
        drive_mode = self.apply_drive_mode and self.calibration[motor].drive_mode
        if max_ == min_:
            raise ValueError(f"Invalid calibration for motor '{motor}': min and max are equal.")

        bounded_val = min(max_, max(min_, value))
        if self.motors[motor].norm_mode is MotorNormMode.RANGE_M100_100:
            norm = (((bounded_val - min_) / (max_ - min_)) * 200) - 100
            return -norm if drive_mode else norm
        if self.motors[motor].norm_mode is MotorNormMode.RANGE_0_100:
            norm = ((bounded_val - min_) / (max_ - min_)) * 100
            return 100 - norm if drive_mode else norm
        if self.motors[motor].norm_mode is MotorNormMode.DEGREES:
            mid = (min_ + max_) / 2
            return (bounded_val - mid) * 360 / 4095
        raise NotImplementedError

    def _unnormalize_motor_value(self, motor: str, value: Value) -> int:
        if not self.calibration:
            raise RuntimeError(f"{self} has no calibration registered.")

        min_ = self.calibration[motor].range_min
        max_ = self.calibration[motor].range_max
        drive_mode = self.apply_drive_mode and self.calibration[motor].drive_mode
        if max_ == min_:
            raise ValueError(f"Invalid calibration for motor '{motor}': min and max are equal.")

        if self.motors[motor].norm_mode is MotorNormMode.RANGE_M100_100:
            user_value = -value if drive_mode else value
            bounded_val = min(100.0, max(-100.0, user_value))
            return int(((bounded_val + 100) / 200) * (max_ - min_) + min_)
        if self.motors[motor].norm_mode is MotorNormMode.RANGE_0_100:
            user_value = 100 - value if drive_mode else value
            bounded_val = min(100.0, max(0.0, user_value))
            return int((bounded_val / 100) * (max_ - min_) + min_)
        if self.motors[motor].norm_mode is MotorNormMode.DEGREES:
            mid = (min_ + max_) / 2
            return int((value * 4095 / 360) + mid)
        raise NotImplementedError

    def sync_read(
        self,
        data_name: str,
        motors: NameOrID | Sequence[NameOrID] | None = None,
        *,
        normalize: bool = True,
        num_retry: int = 0,
    ) -> dict[str, Value]:
        if not self.is_connected:
            raise DeviceNotConnectedError(
                f"{self.__class__.__name__}('{self.port}') is not connected. "
                f"You need to run `{self.__class__.__name__}.connect()`."
            )
        if data_name not in {"Monitor", "Present_Position"}:
            raise NotImplementedError(f"StarAI sync_read only supports Present_Position/Monitor, got {data_name}.")

        names = self._get_motors_list(motors)
        servos_id = {name: self.motors[name].id for name in names}
        monitor_positions = self._read_fresh_monitor_positions(servos_id)
        read_data = {name: self._degrees_to_raw(monitor_positions[name]) for name in names}

        if normalize:
            return {name: self._normalize_motor_value(name, val) for name, val in read_data.items()}
        return read_data

    def read(
        self,
        data_name: str,
        motor: str,
        *,
        normalize: bool = True,
        num_retry: int = 0,
    ) -> Value:
        return self.sync_read(data_name, motor, normalize=normalize, num_retry=num_retry)[motor]

    def sync_write(
        self,
        data_name: str,
        values: Value | dict[str, Value],
        *,
        normalize: bool = True,
        motion_time: int | None = None,
    ) -> None:
        if not self.is_connected:
            raise DeviceNotConnectedError(
                f"{self.__class__.__name__}('{self.port}') is not connected. "
                f"You need to run `{self.__class__.__name__}.connect()`."
            )
        if data_name != "Goal_Position":
            raise NotImplementedError(f"StarAI sync_write only supports Goal_Position, got {data_name}.")

        if isinstance(values, (int, float)):
            target_values = dict.fromkeys(self.motors, values)
        elif isinstance(values, dict):
            target_values = values
        else:
            raise TypeError(f"'values' is expected to be a single value or a dict. Got {values}")

        data_motion_time = self.default_motion_time if motion_time is None else motion_time
        write_data = {}
        for motor, value in target_values.items():
            raw_value = self._unnormalize_motor_value(motor, value) if normalize else int(value)
            target_position = int(((raw_value / 4096 * 360) - 180) * 10)
            write_data[motor] = self._make_sync_position_control_options(
                self.motors[motor].id,
                target_position,
                data_motion_time,
            )

        if "gripper" in write_data:
            write_data["gripper"].power = 100 if self.motors["gripper"].model == "rx8-u50" else 1000
            write_data["gripper"].motion_time = 100

        self.port_handler.sync_write["Goal_Position"](write_data)

    def write(
        self,
        data_name: str,
        motor: str,
        value: Value,
        *,
        normalize: bool = True,
        num_retry: int = 0,
    ) -> None:
        if data_name == "Goal_Position":
            self.sync_write(data_name, {motor: value}, normalize=normalize)
            return
        raise NotImplementedError(f"StarAI write only supports Goal_Position, got {data_name}.")

    @property
    def is_calibrated(self) -> bool:
        motors_calibration = self.read_calibration()
        if set(motors_calibration) != set(self.calibration):
            return False

        same_ranges = all(
            self.calibration[motor].range_min == cal.range_min
            and self.calibration[motor].range_max == cal.range_max
            for motor, cal in motors_calibration.items()
        )
        if self.protocol_version == 1:
            return same_ranges

        same_offsets = all(
            self.calibration[motor].homing_offset == cal.homing_offset
            for motor, cal in motors_calibration.items()
        )
        return same_ranges and same_offsets

    def read_calibration(self) -> dict[str, MotorCalibration]:
        return {
            motor: MotorCalibration(
                id=m.id,
                drive_mode=0,
                homing_offset=0,
                range_min=-1024 * 360.0,
                range_max=1024 * 360.0,
            )
            for motor, m in self.motors.items()
        }

    def write_calibration(self, calibration_dict: dict[str, MotorCalibration], cache: bool = True) -> None:
        self.calibration = calibration_dict or {}

    def disable_torque(
        self,
        motors: NameOrID | Sequence[NameOrID] | None = None,
        num_retry: int = 0,
        mode: str = "damping",
    ) -> None:
        time.sleep(0.01)
        for motor in self._get_motors_list(motors):
            self.port_handler.write["Stop_On_Control_Mode"](self.motors[motor].id, mode, 900)

    def _disable_torque(self, motor_id: int, model: str, num_retry: int = 0) -> None:
        self.port_handler.write["Stop_On_Control_Mode"](motor_id, "damping", 900)

    def enable_torque(self, motors: NameOrID | Sequence[NameOrID] | None = None, num_retry: int = 0) -> None:
        for motor in self._get_motors_list(motors):
            self.port_handler.write["Stop_On_Control_Mode"](self.motors[motor].id, "locked", 0)

    def _encode_sign(self, data_name: str, ids_values: dict[int, int]) -> dict[int, int]:
        for id_ in ids_values:
            model = self._id_to_model(id_)
            encoding_table = self.model_encoding_table.get(model)
            if encoding_table and data_name in encoding_table:
                ids_values[id_] = encode_sign_magnitude(ids_values[id_], encoding_table[data_name])
        return ids_values

    def _decode_sign(self, data_name: str, ids_values: dict[int, int]) -> dict[int, int]:
        for id_ in ids_values:
            model = self._id_to_model(id_)
            encoding_table = self.model_encoding_table.get(model)
            if encoding_table and data_name in encoding_table:
                ids_values[id_] = decode_sign_magnitude(ids_values[id_], encoding_table[data_name])
        return ids_values

    def _split_into_byte_chunks(self, value: int, length: int) -> list[int]:
        return []

    def broadcast_ping(self, num_retry: int = 0, raise_on_error: bool = False) -> dict[int, int] | None:
        return None

    def _read_model_number(self, motor_ids: list[int], raise_on_error: bool = False) -> dict[int, int]:
        return {}
