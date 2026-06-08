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

import time

import pytest

pytest.importorskip("grpc")

from lerobot.remote_teleop.configs import RemoteTeleopRobotClientConfig  # noqa: E402
from lerobot.remote_teleop.helpers import TeleopActionPayload, serialize_action_payload  # noqa: E402
from lerobot.remote_teleop.robot_client import RemoteTeleopRobotClient  # noqa: E402
from lerobot.transport import services_pb2  # noqa: E402
from tests.mocks.mock_robot import MockRobot, MockRobotConfig  # noqa: E402


class RecordingRobot(MockRobot):
    def __init__(self, config: MockRobotConfig):
        super().__init__(config)
        self.sent_actions = []

    def send_action(self, action):
        self.sent_actions.append(action)
        return action


def _client(robot: RecordingRobot, action_key_map: dict[str, str] | None = None) -> RemoteTeleopRobotClient:
    cfg = RemoteTeleopRobotClientConfig(
        robot=robot.config,
        server_address="localhost:9090",
        action_key_map=action_key_map or {},
    )
    return RemoteTeleopRobotClient(cfg, robot=robot)


def _message(sequence_id: int, action: dict[str, float]):
    payload = TeleopActionPayload(timestamp=time.time(), sequence_id=sequence_id, action=action)
    return services_pb2.TeleopAction(data=serialize_action_payload(payload))


def test_uncalibrated_robot_exits_before_remote_teleop():
    robot = RecordingRobot(MockRobotConfig(calibrated=False))
    client = _client(robot)

    with pytest.raises(RuntimeError, match="not calibrated"):
        client.connect_robot()

    assert not robot.is_connected


def test_handle_action_message_discards_stale_sequence():
    robot = RecordingRobot(MockRobotConfig())
    robot.connect(calibrate=False)
    client = _client(robot)

    assert client.handle_action_message(_message(2, {"motor_1.pos": 1.0}))
    assert not client.handle_action_message(_message(1, {"motor_1.pos": 99.0}))

    assert robot.sent_actions == [{"motor_1.pos": 1.0}]


def test_handle_action_message_maps_action_keys():
    robot = RecordingRobot(MockRobotConfig())
    robot.connect(calibrate=False)
    client = _client(robot, {"leader_1.pos": "motor_1.pos"})

    assert client.handle_action_message(_message(0, {"leader_1.pos": 3.0}))

    assert robot.sent_actions == [{"motor_1.pos": 3.0}]


def test_watchdog_expired_after_timeout():
    robot = RecordingRobot(MockRobotConfig())
    client = _client(robot)
    client.last_action_time = 10.0
    client.cfg.watchdog_timeout_s = 0.5

    assert client.watchdog_expired(now=10.6)

