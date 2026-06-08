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

import pytest

pytest.importorskip("grpc")

from lerobot.remote_teleop.configs import RemoteTeleopServerConfig  # noqa: E402
from lerobot.remote_teleop.server import connect_calibrated_teleop  # noqa: E402
from tests.mocks.mock_teleop import MockTeleopConfig  # noqa: E402


def test_uncalibrated_teleop_exits_before_remote_teleop():
    cfg = RemoteTeleopServerConfig(teleop=MockTeleopConfig(calibrated=False))

    with pytest.raises(RuntimeError, match="not calibrated"):
        connect_calibrated_teleop(cfg)

