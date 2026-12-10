# (C) Copyright 2024-2026 Blue Ocean Technologies, Inc., Toronto, ON
# All rights reserved.
#
# This software is provided without warranty under the terms of the AGPL-3.0
# license included in LICENSE and may be redistributed only under the
# conditions described in the aforementioned license. The license is also
# available online at https://www.gnu.org/licenses/agpl-3.0.txt
#
# Thanks for using Microdrop open source!

"""Full copier renders of one-, two- and three-package plugins.

The backend is always `packages[0]`; a plugin may or may not have a UI or a
protocol-controls package above it. Every layout must render a valid
`plugin-layers` contract (when there is anything to layer) and an `AGENTS.md`
that names exactly the packages that exist. The copyright-header tooling is
checked here too, since every render ships it.

copier is not in the pixi-microdrop `test` environment CI runs in, so this
module skips there; run it with copier available, e.g.
`uv run --with copier --with pytest --with pyyaml pytest tests`.
"""

# Standard library imports.
import configparser
import re
import tomllib
from pathlib import Path

# Third-party imports.
import pytest
import yaml

copier = pytest.importorskip("copier")

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent

ONE_PACKAGE_ANSWERS = {
    "package_name": "pump-microdrop-plugin",
    "device_name": "pump",
    "device_label": "Pump",
    "version": "0.1.0",
    "description": "MicroDrop pump plugin: a single package",
    "packages": ["pump_controller"],
    "ui_plugins": ["pump_controller.ui_plugin:PumpUiPlugin"],
    "backend_plugins": ["pump_controller.plugin:PumpControllerPlugin"],
}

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
def one_package_repo(tmp_path_factory):
    rendered_repo = tmp_path_factory.mktemp("one_package")
    _render(rendered_repo, ONE_PACKAGE_ANSWERS)

    return rendered_repo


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


def _agents_md(rendered_repo):
    return (rendered_repo / "AGENTS.md").read_text(encoding="utf-8")


def _package_bullets(agents_md):
    """Return the package names bulleted under `## Packages`, in order."""
    packages_section = agents_md.split("## Packages", 1)[1].split("\n## ", 1)[0]

    return re.findall(r"^- `(\w+)` — ", packages_section, flags=re.MULTILINE)


def test_one_package_render_has_no_layers_contract(one_package_repo):
    config = configparser.ConfigParser()
    config.read(one_package_repo / ".importlinter")

    assert "importlinter:contract:plugin-layers" not in config


def test_one_package_render_agents_md_lists_only_the_backend(one_package_repo):
    agents_md = _agents_md(one_package_repo)

    assert _package_bullets(agents_md) == ["pump_controller"]
    assert "may import the backend" not in agents_md
    assert "From Microdrop plugins only `consts` modules are imported." in agents_md


def test_two_package_render_layers_ui_over_backend(two_package_repo):
    assert _layers(two_package_repo) == ["phage_ui", "phage_controller"]


def test_two_package_render_agents_md_names_only_real_packages(two_package_repo):
    agents_md = _agents_md(two_package_repo)

    assert _package_bullets(agents_md) == ["phage_controller", "phage_ui"]
    assert "- `phage_ui` — dock pane, status-bar icon," in agents_md
    assert "The UI may import the backend's `consts`" in agents_md
    assert "protocol-tree column" not in agents_md
    assert "protocol-controls" not in agents_md


def test_three_package_render_keeps_sibling_layer(three_package_repo):
    assert _layers(three_package_repo) == [
        "heater_controls_ui | heater_protocol_controls",
        "heater_controller",
    ]

    agents_md = _agents_md(three_package_repo)

    assert _package_bullets(agents_md) == THREE_PACKAGE_ANSWERS["packages"]
    assert "`heater_protocol_controls` — protocol-tree column(s)." in agents_md
    assert "UI and protocol-controls may import the backend's" in agents_md


def _insert_license_args(rendered_repo):
    pre_commit_config = yaml.safe_load(
        (rendered_repo / ".pre-commit-config.yaml").read_text(encoding="utf-8")
    )
    hooks = [hook for repo in pre_commit_config["repos"] for hook in repo["hooks"]]
    insert_license = next(hook for hook in hooks if hook["id"] == "insert-license")

    return insert_license["args"]


def test_insert_license_recognises_headers_of_any_years(two_package_repo):
    assert "--allow-past-years" in _insert_license_args(two_package_repo)


@pytest.mark.parametrize("years", ["2024-2026", "2023-2024", "2025"])
def test_insert_license_keeps_a_header_of_other_years(
    two_package_repo, tmp_path, monkeypatch, years
):
    insert_license = pytest.importorskip("pre_commit_hooks.insert_license")
    header = (two_package_repo / ".copyright-header.txt").read_text(encoding="utf-8")
    commented_header = "\n".join(f"# {line}".rstrip() for line in header.splitlines())
    source = commented_header.replace("2024-2026", years)
    source_file = tmp_path / "module.py"
    source_file.write_text(f"{source}\n\nVALUE = 1\n", encoding="utf-8")

    # The rendered config names the header file relative to the repo root.
    monkeypatch.chdir(two_package_repo)
    changed = insert_license.main(
        [*_insert_license_args(two_package_repo), str(source_file)]
    )

    assert changed == 0
    assert source_file.read_text(encoding="utf-8").count("(C) Copyright") == 1


def test_insert_license_stamps_a_file_without_a_header(
    two_package_repo, tmp_path, monkeypatch
):
    insert_license = pytest.importorskip("pre_commit_hooks.insert_license")
    source_file = tmp_path / "module.py"
    source_file.write_text("VALUE = 1\n", encoding="utf-8")

    monkeypatch.chdir(two_package_repo)
    changed = insert_license.main(
        [*_insert_license_args(two_package_repo), str(source_file)]
    )

    stamped = source_file.read_text(encoding="utf-8")

    assert changed == 1
    assert stamped.startswith("# (C) Copyright 2024-2026 Blue Ocean Technologies")
    assert stamped.rstrip().endswith("VALUE = 1")


@pytest.mark.parametrize("years", ["2024-2026", "2025-2026", "2025", "2026-2027"])
def test_ruff_notice_regex_accepts_header_of_any_years(two_package_repo, years):
    ruff_config = tomllib.loads(
        (two_package_repo / "ruff.toml").read_text(encoding="utf-8")
    )
    notice_regex = ruff_config["lint"]["flake8-copyright"]["notice-rgx"]
    header = (two_package_repo / ".copyright-header.txt").read_text(encoding="utf-8")

    assert "2024-2026" in header

    assert re.search(notice_regex, header.replace("2024-2026", years))
