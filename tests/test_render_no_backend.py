# (C) Copyright 2024-2026 Blue Ocean Technologies, Inc., Toronto, ON
# All rights reserved.
#
# This software is provided without warranty under the terms of the AGPL-3.0
# license included in LICENSE and may be redistributed only under the
# conditions described in the aforementioned license. The license is also
# available online at https://www.gnu.org/licenses/agpl-3.0.txt
#
# Thanks for using Microdrop open source!

"""Full copier renders that exercise the optional backend group.

A frontend-only plugin passes `backend_plugins: []` (the default). The
template must render a manifest with only a UI group, an `.importlinter`
with no `plugin-layers` contract (which would otherwise index the
nonexistent `packages[1]`/`packages[2]`), and an `AGENTS.md` that does not
assume a 3-package backend/ui/protocol-controls layout.
"""

# Standard library imports.
from pathlib import Path

# Third-party imports.
import copier
import tomllib

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent

NO_BACKEND_ANSWERS = {
    "package_name": "gamepad-microdrop-plugin",
    "device_name": "gamepad",
    "device_label": "Gamepad",
    "version": "0.1.0",
    "description": "MicroDrop gamepad plugin: frontend controls, no backend",
    "packages": ["gamepad_controls"],
    "ui_plugins": ["gamepad_controls.plugin:GamepadControlsPlugin"],
}

WITH_BACKEND_ANSWERS = {
    "package_name": "heater-microdrop-plugin",
    "device_name": "heater",
    "device_label": "Heater",
    "version": "1.10.1",
    "description": "MicroDrop heater plugin",
    "packages": ["heater_controller", "heater_controls_ui", "heater_protocol_controls"],
    "ui_plugins": ["heater_controls_ui.plugin:HeaterControlsUiPlugin"],
    "backend_plugins": ["heater_controller.plugin:HeaterControllerPlugin"],
}


def _render(tmp_path, answers):
    # `vcs_ref="HEAD"` renders the current checkout rather than copier's
    # default of the latest git tag, which would silently test the last
    # release instead of the change under test.
    copier.run_copy(
        str(TEMPLATE_ROOT),
        tmp_path,
        data=answers,
        vcs_ref="HEAD",
        defaults=True,
        overwrite=True,
        unsafe=True,
        quiet=True,
    )


def test_no_backend_render_has_no_backend_group(tmp_path):
    _render(tmp_path, NO_BACKEND_ANSWERS)

    manifest = tomllib.loads((tmp_path / "microdrop_plugin.toml").read_text())
    assert [g["name"] for g in manifest["groups"]] == ["gamepad_ui"]

    import_linter_config = (tmp_path / ".importlinter").read_text()
    assert "plugin-layers" not in import_linter_config

    agents_md = (tmp_path / "AGENTS.md").read_text()
    assert "gamepad_controls" in agents_md
    assert "frontend-only" in agents_md


def test_with_backend_render_keeps_backend_group(tmp_path):
    _render(tmp_path, WITH_BACKEND_ANSWERS)

    manifest = tomllib.loads((tmp_path / "microdrop_plugin.toml").read_text())
    assert [g["name"] for g in manifest["groups"]] == ["heater_ui", "heater_backend"]

    import_linter_config = (tmp_path / ".importlinter").read_text()
    assert "plugin-layers" in import_linter_config
