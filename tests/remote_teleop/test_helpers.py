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

from lerobot.remote_teleop.helpers import (
    TeleopActionPayload,
    deserialize_action_payload,
    map_action_keys,
    serialize_action_payload,
)


def test_action_payload_roundtrip():
    payload = TeleopActionPayload(
        timestamp=time.time(),
        sequence_id=7,
        action={"leader_joint.pos": 42.0},
    )

    restored = deserialize_action_payload(serialize_action_payload(payload))

    assert restored == payload


def test_map_action_keys_preserves_unmapped_keys():
    action = {
        "leader_joint.pos": 1.0,
        "same_joint.pos": 2.0,
    }

    mapped = map_action_keys(action, {"leader_joint.pos": "follower_joint.pos"})

    assert mapped == {
        "follower_joint.pos": 1.0,
        "same_joint.pos": 2.0,
    }

