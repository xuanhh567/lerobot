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

from dataclasses import dataclass

import pytest

from lerobot.motors import Motor, MotorCalibration, MotorNormMode
from lerobot.motors.starai import StaraiMotorsBus


@dataclass
class FakeServo:
    angle_monitor: float
    power: int = 0
    voltage: int = 0
    current: int = 0
    temp: float = 0.0
    status: int = 0


class FakePortHandler:
    def __init__(self):
        self.is_open = True
        self.servos = {
            0: FakeServo(170.0),
            1: FakeServo(-170.0),
        }
        self.motors_data = {0: type("Monitor", (), {"current_position": 4096})()}
        self.monitor_calls: list[list[int]] = []
        self.sync_read = {"Monitor": self._stale_sync_read}
        self.sync_write = {"Goal_Position": lambda _values: None}
        self.write = {"Stop_On_Control_Mode": lambda *_args: None}

    def _stale_sync_read(self, _servos_id):
        raise AssertionError("sync_read Monitor cache should not be used when fresh servo data is available")

    def send_sync_servo_monitor(self, servo_ids):
        self.monitor_calls.append(list(servo_ids))

    def openPort(self):
        self.is_open = True

    def closePort(self):
        self.is_open = False

    def ping(self, _motor_id):
        return True

    def ResetLoop(self, _motor_id):
        return None


def make_bus(monkeypatch: pytest.MonkeyPatch, handler: FakePortHandler) -> StaraiMotorsBus:
    monkeypatch.setattr(StaraiMotorsBus, "_make_port_handler", lambda _self: handler)
    return StaraiMotorsBus(
        port="/dev/null",
        motors={
            "Motor_0": Motor(0, "rx8-u50", MotorNormMode.RANGE_M100_100),
            "Motor_1": Motor(1, "rx8-u50", MotorNormMode.RANGE_M100_100),
        },
        calibration={
            "Motor_0": MotorCalibration(0, 0, 0, 0, 4095),
            "Motor_1": MotorCalibration(1, 0, 0, 0, 4095),
        },
    )


def test_sync_read_uses_fresh_monitor_values_and_does_not_mutate_sdk_cache(monkeypatch):
    handler = FakePortHandler()
    bus = make_bus(monkeypatch, handler)

    first = bus.sync_read("Present_Position", normalize=False)
    handler.servos[0].angle_monitor = -170.0
    second = bus.sync_read("Present_Position", "Motor_0", normalize=False)

    assert first == {"Motor_0": 3982, "Motor_1": 113}
    assert second == {"Motor_0": 113}
    assert handler.motors_data[0].current_position == 4096
    assert handler.monitor_calls == [[0, 1], [0]]


def test_sync_read_normalizes_with_calibration(monkeypatch):
    handler = FakePortHandler()
    handler.servos[0].angle_monitor = 0.0
    bus = make_bus(monkeypatch, handler)

    assert bus.sync_read("Present_Position", "Motor_0") == {"Motor_0": pytest.approx(0.0, abs=0.1)}

