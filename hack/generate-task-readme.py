#!/usr/bin/env python3
import argparse
from pathlib import Path

# <TEMPLATED FILE!>
# This file comes from the templates at https://github.com/konflux-ci/task-repo-shared-ci.
# Please consider sending a PR upstream instead of editing the file directly.
# See the SHARED-CI.md document in this repo for more details.

import yaml

WARNING_HEADING = "## Warning"
ADDITIONAL_INFO_HEADING = "## Additional info"
H1_PREFIX = "# "


def get_preserved_sections(readme_text):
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


def get_parameter_rows(parameters):
    """Return README table rows for Task parameters."""
    parameter_rows = []
    for parameter in parameters:
        default = parameter.get("default")
        if default is None:
            default = ""
        elif default == "":
            default = '""'
        required = "true" if "default" not in parameter else "false"
        row = "|{}|{}|{}|{}|".format(
            parameter.get("name", ""),
            parameter.get("description", ""),
            default,
            required,
        )
        parameter_rows.append(row)
    return parameter_rows


def generate_readme(task_path, readme_path):
    """Generate a Task README while preserving manually maintained sections."""
    with open(task_path, 'r') as task_file:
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
        sections.extend([
            "## Parameters",
            "|name|description|default value|required|",
            "|---|---|---|---|",
        ])
        sections.extend(get_parameter_rows(parameters))
        sections.append("")

    results = spec.get("results", [])
    if results:
        sections.extend([
            "## Results",
            "|name|description|",
            "|---|---|",
        ])
        sections.extend(
            f"|{result.get('name', '')}|{result.get('description', '')}|"
            for result in results
        )
        sections.append("")

    workspaces = spec.get("workspaces", [])
    if workspaces:
        sections.extend([
            "## Workspaces",
            "|name|description|optional|",
            "|---|---|---|",
        ])
        sections.extend(
            "|{}|{}|{}|".format(
                workspace.get("name", ""),
                workspace.get("description", ""),
                str(bool(workspace.get("optional", False))).lower(),
            )
            for workspace in workspaces
        )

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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task_path", type=Path, help="Path to the Tekton Task YAML")
    parser.add_argument("readme_path", type=Path, help="Path to the output README")
    args = parser.parse_args()

    if not args.task_path.is_file():
        parser.error(f"Task file not found: {args.task_path}")

    try:
        generate_readme(args.task_path, args.readme_path)
    except yaml.YAMLError as error:
        parser.exit(1, f"Could not load Task YAML at {args.task_path}: {error}\n")
    except (OSError, UnicodeError) as error:
        parser.exit(1, f"Could not read the Task YAML or README: {error}\n")
    except NotImplementedError as error:
        parser.exit(1, f"{error}\n")


if __name__ == '__main__':
    main()
