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

from dataclasses import dataclass, field

from lerobot.robots.config import RobotConfig
from lerobot.teleoperators.config import TeleoperatorConfig


@dataclass
class RemoteTeleopServerConfig:
    """Configuration for the leader-side remote teleoperation server."""

    teleop: TeleoperatorConfig
    host: str = "0.0.0.0"
    port: int = 9090
    fps: int = 30

    def __post_init__(self) -> None:
        if not 1 <= self.port <= 65535:
            raise ValueError(f"port must be between 1 and 65535, got {self.port}")
        if self.fps <= 0:
            raise ValueError(f"fps must be positive, got {self.fps}")


@dataclass
class RemoteTeleopRobotClientConfig:
    """Configuration for the follower-side remote teleoperation robot client."""

    robot: RobotConfig
    server_address: str
    watchdog_timeout_s: float = 0.5
    action_key_map: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.server_address:
            raise ValueError("server_address cannot be empty")
        if self.watchdog_timeout_s <= 0:
            raise ValueError(f"watchdog_timeout_s must be positive, got {self.watchdog_timeout_s}")

