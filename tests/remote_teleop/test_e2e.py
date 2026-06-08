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

from concurrent import futures

import pytest

pytest.importorskip("grpc")

import grpc  # noqa: E402

from lerobot.remote_teleop.configs import RemoteTeleopRobotClientConfig  # noqa: E402
from lerobot.remote_teleop.helpers import TeleopActionPayload, serialize_action_payload  # noqa: E402
from lerobot.remote_teleop.robot_client import RemoteTeleopRobotClient  # noqa: E402
from lerobot.remote_teleop.server import RemoteTeleopServer  # noqa: E402
from lerobot.transport import services_pb2, services_pb2_grpc  # noqa: E402
from tests.mocks.mock_robot import MockRobot, MockRobotConfig  # noqa: E402
from tests.mocks.mock_teleop import MockTeleop, MockTeleopConfig  # noqa: E402


class RecordingRobot(MockRobot):
    def __init__(self, config: MockRobotConfig):
        super().__init__(config)
        self.sent_actions = []

    def send_action(self, action):
        self.sent_actions.append(action)
        return action


class FiniteRemoteTeleopServer(RemoteTeleopServer):
    def StreamActions(self, request, context):  # noqa: N802
        for sequence_id in range(3):
            action = self.teleop.get_action()
            payload = TeleopActionPayload(timestamp=0.0, sequence_id=sequence_id, action=action)
            yield services_pb2.TeleopAction(data=serialize_action_payload(payload))


def test_remote_teleop_e2e_streams_actions_to_robot():
    teleop = MockTeleop(MockTeleopConfig(static_values=[1.0, 2.0, 3.0], random_values=False))
    teleop.connect(calibrate=False)
    servicer = FiniteRemoteTeleopServer(teleop=teleop, fps=60)

    server = grpc.server(futures.ThreadPoolExecutor(max_workers=2))
    services_pb2_grpc.add_RemoteTeleopServicer_to_server(servicer, server)
    port = server.add_insecure_port("localhost:0")
    server.start()

    robot = RecordingRobot(MockRobotConfig())
    cfg = RemoteTeleopRobotClientConfig(
        robot=robot.config,
        server_address=f"localhost:{port}",
        watchdog_timeout_s=1.0,
    )
    client = RemoteTeleopRobotClient(cfg, robot=robot)

    try:
        client.run()
    finally:
        servicer.stop()
        server.stop(grace=None)
        teleop.disconnect()

    assert robot.sent_actions
    assert robot.sent_actions[0] == {
        "motor_1.pos": 1.0,
        "motor_2.pos": 2.0,
        "motor_3.pos": 3.0,
    }
