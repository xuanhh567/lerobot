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

from unittest.mock import MagicMock

from lerobot.motors import MotorCalibration
from lerobot.motors.starai import StaraiMotorsBus
from lerobot.robots import make_robot_from_config
from lerobot.robots.starai_cello import StaraiCello, StaraiCelloConfig
from lerobot.robots.starai_viola import StaraiViola, StaraiViolaConfig


class FakePortHandler:
    is_open = False
    sync_read = {"Monitor": lambda _ids: {}}
    sync_write = {"Goal_Position": lambda _values: None}
    write = {"Stop_On_Control_Mode": lambda *_args: None}


def test_viola_and_cello_types_factory_to_builtin_classes(monkeypatch, tmp_path):
    monkeypatch.setattr(StaraiMotorsBus, "_make_port_handler", lambda _self: FakePortHandler())

    viola_cfg = StaraiViolaConfig(port="/dev/null", id="viola", calibration_dir=tmp_path)
    cello_cfg = StaraiCelloConfig(port="/dev/null", id="cello", calibration_dir=tmp_path)
    viola = make_robot_from_config(viola_cfg)
    cello = make_robot_from_config(cello_cfg)

    assert viola_cfg.type == "lerobot_robot_viola"
    assert cello_cfg.type == "lerobot_robot_cello"
    assert isinstance(viola, StaraiViola)
    assert isinstance(cello, StaraiCello)
    assert {motor.model for motor in viola.bus.motors.values()} == {"ra8-u25"}
    assert {motor.model for motor in cello.bus.motors.values()} == {"rx8-u25"}


def test_starai_robot_connect_does_not_move_to_initial_position(monkeypatch, tmp_path):
    monkeypatch.setattr(StaraiMotorsBus, "_make_port_handler", lambda _self: FakePortHandler())
    robot = StaraiViola(StaraiViolaConfig(port="/dev/null", id="viola", calibration_dir=tmp_path))
    robot.calibration = {
        motor: MotorCalibration(idx, 0, 0, 0, 4095) for idx, motor in enumerate(robot.bus.motors)
    }
    robot.bus.calibration = robot.calibration
    robot.bus = MagicMock()
    robot.bus.is_connected = False
    robot.move_to_initial_position = MagicMock()

    robot.connect(calibrate=False)

    robot.bus.connect.assert_called_once()
    robot.move_to_initial_position.assert_not_called()

