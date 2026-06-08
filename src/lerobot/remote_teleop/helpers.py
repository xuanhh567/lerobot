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

import pickle  # nosec B403: payloads are exchanged between trusted LeRobot peers.
from dataclasses import dataclass

from lerobot.types import RobotAction


@dataclass(frozen=True)
class TeleopActionPayload:
    timestamp: float
    sequence_id: int
    action: RobotAction


def serialize_action_payload(payload: TeleopActionPayload) -> bytes:
    return pickle.dumps(payload)


def deserialize_action_payload(data: bytes) -> TeleopActionPayload:
    payload = pickle.loads(data)  # nosec B301
    if not isinstance(payload, TeleopActionPayload):
        raise TypeError(f"Expected TeleopActionPayload, got {type(payload)}")
    return payload


def map_action_keys(action: RobotAction, action_key_map: dict[str, str]) -> RobotAction:
    """Map leader action keys to follower action keys.

    Unmapped keys are preserved, which makes SO leader/follower pairs work without
    configuration because their joint action names already match.
    """

    return {action_key_map.get(key, key): value for key, value in action.items()}


def assert_precalibrated_before_connect(device: object, device_label: str) -> None:
    """Fail before connecting hardware when no local calibration is available.

    SO-style devices can read motor calibration inside ``is_calibrated``, so we
    first trust calibration already loaded from disk. Devices that do not use a
    calibration file can still opt in by returning ``True`` from ``is_calibrated``
    before connection.
    """

    if getattr(device, "calibration", None):
        return

    try:
        if bool(getattr(device, "is_calibrated")):
            return
    except Exception:
        pass

    raise RuntimeError(f"{device_label} {device} is not calibrated. Run lerobot-calibrate before remote teleop.")
