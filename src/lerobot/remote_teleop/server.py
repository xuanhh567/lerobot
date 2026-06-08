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
import time
from concurrent import futures
from dataclasses import asdict
from pprint import pformat
from threading import Event

import draccus
import grpc

from lerobot.teleoperators import (  # noqa: F401
    Teleoperator,
    bi_rebot_102_leader,
    bi_so_leader,
    gamepad,
    koch_leader,
    omx_leader,
    rebot_102_leader,
    so_leader,
)
from lerobot.teleoperators.utils import make_teleoperator_from_config
from lerobot.transport import services_pb2, services_pb2_grpc  # type: ignore
from lerobot.utils.robot_utils import precise_sleep
from lerobot.utils.utils import init_logging

from .configs import RemoteTeleopServerConfig
from .helpers import TeleopActionPayload, assert_precalibrated_before_connect, serialize_action_payload


class RemoteTeleopServer(services_pb2_grpc.RemoteTeleopServicer):
    """Leader-side gRPC servicer that streams teleoperator actions."""

    def __init__(self, teleop: Teleoperator, fps: int):
        self.teleop = teleop
        self.fps = fps
        self.sequence_id = 0
        self.shutdown_event = Event()
        self.logger = logging.getLogger("remote_teleop_server")

    def Ready(self, request, context):  # noqa: N802
        self.logger.info("Remote teleop client connected: %s", context.peer())
        return services_pb2.Empty()

    def StreamActions(self, request, context):  # noqa: N802
        self.logger.info("Streaming teleop actions to %s", context.peer())
        while not self.shutdown_event.is_set() and context.is_active():
            loop_start = time.perf_counter()
            action = self.teleop.get_action()
            payload = TeleopActionPayload(
                timestamp=time.time(),
                sequence_id=self.sequence_id,
                action=action,
            )
            self.sequence_id += 1

            yield services_pb2.TeleopAction(data=serialize_action_payload(payload))

            dt_s = time.perf_counter() - loop_start
            precise_sleep(max(1.0 / self.fps - dt_s, 0.0))

    def stop(self) -> None:
        self.shutdown_event.set()


def connect_calibrated_teleop(cfg: RemoteTeleopServerConfig) -> Teleoperator:
    teleop = make_teleoperator_from_config(cfg.teleop)
    assert_precalibrated_before_connect(teleop, "Teleoperator")
    teleop.connect(calibrate=False)
    if not teleop.is_calibrated:
        teleop.disconnect()
        raise RuntimeError(
            f"Teleoperator {teleop} is not calibrated. Run lerobot-calibrate before remote teleop."
        )
    return teleop


@draccus.wrap()
def serve(cfg: RemoteTeleopServerConfig) -> None:
    init_logging()
    logging.info(pformat(asdict(cfg)))

    teleop = connect_calibrated_teleop(cfg)
    servicer = RemoteTeleopServer(teleop=teleop, fps=cfg.fps)
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=4))
    services_pb2_grpc.add_RemoteTeleopServicer_to_server(servicer, server)
    server.add_insecure_port(f"{cfg.host}:{cfg.port}")

    try:
        logging.info("Remote teleop server started on %s:%s", cfg.host, cfg.port)
        server.start()
        server.wait_for_termination()
    finally:
        servicer.stop()
        server.stop(grace=None)
        teleop.disconnect()


def main() -> None:
    serve()


if __name__ == "__main__":
    main()
