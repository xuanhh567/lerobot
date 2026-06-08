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

import logging
import queue
import threading
import time
from dataclasses import asdict
from pprint import pformat

import draccus
import grpc

from lerobot.robots import (  # noqa: F401
    Robot,
    bi_rebot_b601_follower,
    bi_so_follower,
    koch_follower,
    omx_follower,
    rebot_b601_follower,
    so_follower,
)
from lerobot.robots.utils import make_robot_from_config
from lerobot.transport import services_pb2, services_pb2_grpc  # type: ignore
from lerobot.transport.utils import grpc_channel_options
from lerobot.utils.utils import init_logging

from .configs import RemoteTeleopRobotClientConfig
from .helpers import assert_precalibrated_before_connect, deserialize_action_payload, map_action_keys


class RemoteTeleopRobotClient:
    """Follower-side client that executes actions streamed by a remote teleop server."""

    def __init__(self, cfg: RemoteTeleopRobotClientConfig, robot: Robot | None = None):
        self.cfg = cfg
        self.robot = robot if robot is not None else make_robot_from_config(cfg.robot)
        self.channel = None
        self.stub = None
        self.latest_sequence_id = -1
        self.last_action_time = 0.0
        self.shutdown_event = threading.Event()
        self.logger = logging.getLogger("remote_teleop_robot_client")

    def connect_robot(self) -> None:
        assert_precalibrated_before_connect(self.robot, "Robot")
        self.robot.connect(calibrate=False)
        if not self.robot.is_calibrated:
            self.robot.disconnect()
            raise RuntimeError(f"Robot {self.robot} is not calibrated. Run lerobot-calibrate before remote teleop.")

    def connect_server(self) -> None:
        self.channel = grpc.insecure_channel(self.cfg.server_address, grpc_channel_options())
        self.stub = services_pb2_grpc.RemoteTeleopStub(self.channel)
        self.stub.Ready(services_pb2.Empty())
        self.logger.info("Connected to remote teleop server at %s", self.cfg.server_address)

    def handle_action_message(self, message) -> bool:
        payload = deserialize_action_payload(message.data)
        if payload.sequence_id <= self.latest_sequence_id:
            self.logger.debug("Dropping stale action #%s", payload.sequence_id)
            return False

        action = map_action_keys(payload.action, self.cfg.action_key_map)
        self.robot.send_action(action)
        self.latest_sequence_id = payload.sequence_id
        self.last_action_time = time.monotonic()
        return True

    def watchdog_expired(self, now: float | None = None) -> bool:
        if self.last_action_time <= 0:
            return False
        now = time.monotonic() if now is None else now
        return now - self.last_action_time > self.cfg.watchdog_timeout_s

    def run(self) -> None:
        self.connect_robot()
        self.connect_server()
        self.last_action_time = time.monotonic()
        action_queue: queue.Queue = queue.Queue(maxsize=1)

        def read_actions() -> None:
            try:
                for message in self.stub.StreamActions(services_pb2.Empty()):
                    if self.shutdown_event.is_set():
                        return
                    try:
                        if action_queue.full():
                            action_queue.get_nowait()
                        action_queue.put_nowait(message)
                    except queue.Full:
                        pass
            except grpc.RpcError as e:
                if not self.shutdown_event.is_set():
                    self.logger.error("Remote teleop stream failed: %s", e)

        reader = threading.Thread(target=read_actions, daemon=True)
        reader.start()

        try:
            while not self.shutdown_event.is_set():
                try:
                    message = action_queue.get(timeout=self.cfg.watchdog_timeout_s)
                except queue.Empty:
                    self.logger.warning(
                        "Remote teleop watchdog expired after %.3fs without action",
                        self.cfg.watchdog_timeout_s,
                    )
                    break
                self.handle_action_message(message)
        finally:
            self.stop()
            reader.join(timeout=1.0)

    def stop(self) -> None:
        self.shutdown_event.set()
        if self.channel is not None:
            self.channel.close()
            self.channel = None
        if self.robot.is_connected:
            self.robot.disconnect()


@draccus.wrap()
def run_client(cfg: RemoteTeleopRobotClientConfig) -> None:
    init_logging()
    logging.info(pformat(asdict(cfg)))
    client = RemoteTeleopRobotClient(cfg)
    client.run()


def main() -> None:
    run_client()


if __name__ == "__main__":
    main()
