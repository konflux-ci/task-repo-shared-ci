#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "pyyaml==6.0.2",
# ]
# ///

# <TEMPLATED FILE!>
# This file comes from the templates at https://github.com/konflux-ci/task-repo-shared-ci.
# Please consider sending a PR upstream instead of editing the file directly.
# See the SHARED-CI.md document in this repo for more details.

import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import yaml


def catalog_root() -> Path:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--show-toplevel"],
            text=True,
            stderr=subprocess.DEVNULL,
        )
        return Path(out.strip())
    except (OSError, subprocess.CalledProcessError):
        return Path(__file__).resolve().parent.parent


def is_task_file(path: Path, root: Path) -> bool:
    rel = path.relative_to(root)
    match rel.parts:
        case ["task", task_dir, *_, task_file] if task_file.endswith(".yaml"):
            return task_file.removesuffix(".yaml") == task_dir
        case _:
            return False


def iter_task_files(root: Path) -> Iterator[Path]:
    task_root = root / "task"
    if not task_root.is_dir():
        return
    for path in sorted(task_root.rglob("*.yaml")):
        if is_task_file(path, root):
            yield path

WARNING_HEADING = "## Warning"
PARAMETERS_HEADING = "## Parameters"
RESULTS_HEADING = "## Results"
WORKSPACES_HEADING = "## Workspaces"
ADDITIONAL_INFO_HEADING = "## Additional info"
H1_PREFIX = "# "

def get_preserved_sections(readme_text: str) -> tuple[list[str], list[str]]:
    """Return the manually maintained Warning and Additional info sections."""
    warning_lines = []
    additional_info_lines = []
    in_warning = False
    in_additional_info = False

    for line in readme_text.splitlines():
        if line == WARNING_HEADING:
            in_warning = True
            in_additional_info = False
            continue
        elif line == ADDITIONAL_INFO_HEADING:
            in_warning = False
            in_additional_info = True
            additional_info_lines.append(line)
            continue
        elif line.startswith(H1_PREFIX) and not in_additional_info:
            in_warning = False
            in_additional_info = False

        if in_warning:
            warning_lines.append(line)
        elif in_additional_info:
            additional_info_lines.append(line)

    return warning_lines, additional_info_lines


def get_parameter_rows(parameters: list[dict]) -> list[str]:
    """Return README table rows for Task parameters."""
    parameter_rows = []
    for parameter in parameters:
        default = parameter.get("default")
        if default is None:
            default = ""
        elif default == "":
            default = "\"\""
        required = "true" if "default" not in parameter else "false"
        row = "|{}|{}|{}|{}|".format(
            parameter.get("name", ""),
            parameter.get("description", ""),
            default,
            required,
        )
        parameter_rows.append(row)
    return parameter_rows


def _generate_params_section(parameters: list[dict]) -> list[str]:
    sections = [
        PARAMETERS_HEADING,
        "|name|description|default value|required|",
        "|---|---|---|---|",
    ]
    sections.extend(get_parameter_rows(parameters))
    return sections


def _generate_results_section(results: list[dict]) -> list[str]:
    sections = [
        RESULTS_HEADING,
        "|name|description|",
        "|---|---|",
    ]
    sections.extend(
        "|{}|{}|".format(result.get("name", ""), result.get("description", ""))
        for result in results
    )
    return sections


def _generate_workspaces_section(workspaces: list[dict]) -> list[str]:
    sections = [
        WORKSPACES_HEADING,
        "|name|description|optional|",
        "|---|---|---|",
    ]
    sections.extend(
        "|{}|{}|{}|".format(
            workspace.get("name", ""),
            workspace.get("description", ""),
            str(bool(workspace.get("optional", False))).lower(),
        )
        for workspace in workspaces
    )
    return sections


def generate_readme(task_path: Path, readme_path: Path) -> None:
    """Generate a Task README while preserving manually maintained sections."""
    with open(task_path, "r") as task_file:
        task_data = yaml.safe_load(task_file)

    try:
        readme_text = readme_path.read_text(encoding="utf-8")
    except FileNotFoundError:
        readme_text = ""

    metadata = task_data.get("metadata", {})
    spec = task_data.get("spec", {})
    name = metadata.get("name", "")
    warning_lines, additional_info_lines = get_preserved_sections(readme_text)

    sections = []
    warning_content = "\n".join(warning_lines).strip()
    if warning_content:
        sections.extend([WARNING_HEADING, warning_content, ""])

    sections.extend([f"# {name} task", ""])

    description = spec.get("description")
    if description:
        sections.extend([description, ""])

    parameters = spec.get("params", [])
    if parameters:
        sections.extend(_generate_params_section(parameters))
        sections.append("")

    results = spec.get("results", [])
    if results:
        sections.extend(_generate_results_section(results))
        sections.append("")

    workspaces = spec.get("workspaces", [])
    if workspaces:
        sections.extend(_generate_workspaces_section(workspaces))

    rendered_readme = "\n".join(sections)

    if additional_info_lines:
        rendered_readme += "\n\n" + "\n".join(additional_info_lines)
    else:
        rendered_readme += "\n\n" + ADDITIONAL_INFO_HEADING

    rendered_readme += "\n"

    if rendered_readme == readme_text:
        print(f"README is already up to date: {readme_path}")
        return

    readme_path.write_text(rendered_readme, encoding="utf-8")
    print(f"README updated: {readme_path}")


def main() -> None:
    if "--help" in sys.argv or "-h" in sys.argv:
        print("Generate README.md files for Tekton Tasks from their YAML definitions.")
        print("Usage: uv run hack/generate_task_readme.py")
        print()
        print("Auto-discovers task YAML files under task/ and generates or updates README.md.")
        sys.exit(0)

    root = catalog_root()
    errors = []
    for task_file in iter_task_files(root):
        readme_path = task_file.parent / "README.md"
        try:
            generate_readme(task_file, readme_path)
        except yaml.YAMLError as error:
            errors.append(f"Could not load Task YAML at {task_file}: {error}")
        except (OSError, UnicodeError) as error:
            errors.append(f"Could not read the Task YAML or README: {error}")
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
