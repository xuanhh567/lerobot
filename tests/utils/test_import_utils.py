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

from lerobot.utils import import_utils


class FakeDistribution:
    def __init__(self, name: str):
        self.metadata = {"Name": name}


def test_register_third_party_plugins_skips_starai_replacements(monkeypatch):
    imported = []
    distributions = [
        FakeDistribution("lerobot_teleoperator_violin"),
        FakeDistribution("lerobot_teleoperator_bimanual_leader"),
        FakeDistribution("lerobot_robot_viola"),
        FakeDistribution("lerobot_robot_cello"),
        FakeDistribution("lerobot_robot_bimanual_follower"),
        FakeDistribution("lerobot_robot_custom"),
    ]

    monkeypatch.setattr(import_utils.importlib.metadata, "distributions", lambda: distributions)
    monkeypatch.setattr(import_utils.importlib, "import_module", imported.append)

    import_utils.register_third_party_plugins()

    assert imported == ["lerobot_robot_custom"]

