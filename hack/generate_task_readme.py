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

import re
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

PARAMETERS_HEADING = "## Parameters"
RESULTS_HEADING = "## Results"
WORKSPACES_HEADING = "## Workspaces"
GENERATED_SECTION_HEADINGS = {PARAMETERS_HEADING, RESULTS_HEADING, WORKSPACES_HEADING}
FENCE_PATTERN = re.compile(
    r"""
    [ ]{0,3}                        # Up to three leading spaces
    (?P<marker>`{3,}|~{3,})          # At least three backticks or tildes
    (?P<trailing_text>.*)            # Language tag or other text after the marker
    """,
    re.VERBOSE,
)


def get_preserved_sections(readme_text: str) -> str:
    """Keep level-two sections that are outside the generated README content."""
    preserved_lines: list[str] = []
    preserve_section = False
    open_fence = ""

    for line in readme_text.splitlines(keepends=True):
        fence_match = FENCE_PATTERN.fullmatch(line.rstrip("\r\n"))
        if open_fence:
            if fence_match:
                fence = fence_match["marker"]
                trailing_text = fence_match["trailing_text"]
                if fence.startswith(open_fence) and not trailing_text.strip():
                    open_fence = ""
        elif fence_match:
            open_fence = fence_match["marker"]
        else:
            heading = line.rstrip()
            if heading.startswith("# "):
                preserve_section = False
            elif heading.startswith("## ") or heading == "##":
                preserve_section = heading not in GENERATED_SECTION_HEADINGS

        if preserve_section:
            preserved_lines.append(line)

    return "".join(preserved_lines)


def _table_row(*cells: object) -> str:
    escaped_cells = (str(cell).replace("|", r"\|") for cell in cells)
    return "|" + "|".join(escaped_cells) + "|"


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
        row = _table_row(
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
        _table_row(result.get("name", ""), result.get("description", ""))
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
        _table_row(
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
    sections = [f"# {name} task", ""]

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

    generated_readme = "\n".join(sections).rstrip("\n") + "\n"
    if readme_text == generated_readme:
        preserved_sections = ""
    else:
        existing_sections = readme_text.removeprefix(generated_readme + "\n")
        preserved_sections = get_preserved_sections(existing_sections)

    rendered_readme = generated_readme
    if preserved_sections:
        rendered_readme += "\n" + preserved_sections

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
