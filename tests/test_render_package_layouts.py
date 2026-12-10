# (C) Copyright 2024-2026 Blue Ocean Technologies, Inc., Toronto, ON
# All rights reserved.
#
# This software is provided without warranty under the terms of the AGPL-3.0
# license included in LICENSE and may be redistributed only under the
# conditions described in the aforementioned license. The license is also
# available online at https://www.gnu.org/licenses/agpl-3.0.txt
#
# Thanks for using Microdrop open source!

"""Full copier renders of two- and three-package plugins.

The backend is always `packages[0]`; a plugin may or may not have a
protocol-controls package next to its UI package. Both layouts must render a
valid `plugin-layers` contract and an `AGENTS.md` that only names packages
that exist. The copyright-header tooling is checked here too, since every
render ships it.
"""

# Standard library imports.
import configparser
import re
from pathlib import Path

# Third-party imports.
import copier
import pytest
import tomllib
import yaml

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent

TWO_PACKAGE_ANSWERS = {
    "package_name": "phage-microdrop-plugin",
    "device_name": "phage",
    "device_label": "Phage",
    "version": "0.1.0",
    "description": "MicroDrop phage plugin: backend + UI, no protocol controls",
    "packages": ["phage_controller", "phage_ui"],
    "ui_plugins": ["phage_ui.plugin:PhageUiPlugin"],
    "backend_plugins": ["phage_controller.plugin:PhageControllerPlugin"],
}

THREE_PACKAGE_ANSWERS = {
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


@pytest.fixture(scope="module")
def two_package_repo(tmp_path_factory):
    rendered_repo = tmp_path_factory.mktemp("two_package")
    _render(rendered_repo, TWO_PACKAGE_ANSWERS)

    return rendered_repo


@pytest.fixture(scope="module")
def three_package_repo(tmp_path_factory):
    rendered_repo = tmp_path_factory.mktemp("three_package")
    _render(rendered_repo, THREE_PACKAGE_ANSWERS)

    return rendered_repo


def _layers(rendered_repo):
    config = configparser.ConfigParser()
    config.read(rendered_repo / ".importlinter")

    contract = config["importlinter:contract:plugin-layers"]

    return contract["layers"].strip().splitlines()


def test_two_package_render_layers_ui_over_backend(two_package_repo):
    assert _layers(two_package_repo) == ["phage_ui", "phage_controller"]


def test_two_package_render_agents_md_names_only_real_packages(two_package_repo):
    agents_md = (two_package_repo / "AGENTS.md").read_text(encoding="utf-8")

    assert "``" not in agents_md
    assert "protocol-tree column" not in agents_md
    assert "protocol-controls" not in agents_md
    assert "`phage_controller`" in agents_md
    assert "`phage_ui`" in agents_md


def test_three_package_render_keeps_sibling_layer(three_package_repo):
    assert _layers(three_package_repo) == [
        "heater_controls_ui | heater_protocol_controls",
        "heater_controller",
    ]

    agents_md = (three_package_repo / "AGENTS.md").read_text(encoding="utf-8")

    assert "`heater_protocol_controls` — protocol-tree column(s)." in agents_md


def test_insert_license_recognises_headers_of_any_years(two_package_repo):
    pre_commit_config = yaml.safe_load(
        (two_package_repo / ".pre-commit-config.yaml").read_text(encoding="utf-8")
    )
    hooks = [hook for repo in pre_commit_config["repos"] for hook in repo["hooks"]]
    insert_license = next(hook for hook in hooks if hook["id"] == "insert-license")

    assert "--allow-past-years" in insert_license["args"]


@pytest.mark.parametrize("years", ["2024-2026", "2025-2026", "2025", "2026-2027"])
def test_ruff_notice_regex_accepts_header_of_any_years(two_package_repo, years):
    ruff_config = tomllib.loads(
        (two_package_repo / "ruff.toml").read_text(encoding="utf-8")
    )
    notice_regex = ruff_config["lint"]["flake8-copyright"]["notice-rgx"]
    header = (two_package_repo / ".copyright-header.txt").read_text(encoding="utf-8")

    assert "2024-2026" in header

    assert re.search(notice_regex, header.replace("2024-2026", years))
