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
from lerobot.teleoperators import make_teleoperator_from_config
from lerobot.teleoperators.starai_violin import StaraiViolin, StaraiViolinConfig


class FakePortHandler:
    is_open = False
    sync_read = {"Monitor": lambda _ids: {}}
    sync_write = {"Goal_Position": lambda _values: None}
    write = {"Stop_On_Control_Mode": lambda *_args: None}


def test_violin_type_and_factory(monkeypatch, tmp_path):
    monkeypatch.setattr(StaraiMotorsBus, "_make_port_handler", lambda _self: FakePortHandler())
    cfg = StaraiViolinConfig(port="/dev/null", id="violin", calibration_dir=tmp_path)

    teleop = make_teleoperator_from_config(cfg)

    assert cfg.type == "lerobot_teleoperator_violin"
    assert isinstance(teleop, StaraiViolin)
    assert set(teleop.action_features) == {
        "Motor_0.pos",
        "Motor_1.pos",
        "Motor_2.pos",
        "Motor_3.pos",
        "Motor_4.pos",
        "Motor_5.pos",
        "gripper.pos",
    }


def test_violin_connect_does_not_move_to_initial_position(monkeypatch, tmp_path):
    monkeypatch.setattr(StaraiMotorsBus, "_make_port_handler", lambda _self: FakePortHandler())
    teleop = StaraiViolin(StaraiViolinConfig(port="/dev/null", id="violin", calibration_dir=tmp_path))
    teleop.calibration = {
        motor: MotorCalibration(idx, 0, 0, 0, 4095) for idx, motor in enumerate(teleop.bus.motors)
    }
    teleop.bus.calibration = teleop.calibration
    teleop.bus = MagicMock()
    teleop.bus.is_connected = False
    teleop.move_to_initial_position = MagicMock()

    teleop.connect(calibrate=False)

    teleop.bus.connect.assert_called_once()
    teleop.move_to_initial_position.assert_not_called()

