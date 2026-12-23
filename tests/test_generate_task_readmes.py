#!/usr/bin/env python3
"""Tests for hack/generate_task_readme.py."""

import sys
from collections.abc import Callable
from pathlib import Path
from textwrap import dedent
from unittest import mock

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]


def _task(
    name: str = "hello",
    params: list[dict[str, str]] | None = None,
    results: list[dict[str, str]] | None = None,
    workspaces: list[dict[str, str | bool]] | None = None,
) -> str:
    spec = {"description": "A test task.", "steps": []}
    if params:
        spec["params"] = params
    if results:
        spec["results"] = results
    if workspaces:
        spec["workspaces"] = workspaces
    return yaml.dump(
        {"apiVersion": "tekton.dev/v1", "kind": "Task", "metadata": {"name": name}, "spec": spec},
        default_flow_style=False, sort_keys=False,
    )


@pytest.fixture
def task_repo(tmp_path: Path) -> Callable[..., Path]:
    def setup(task_yaml: str | None = None, readme: str = "") -> Path:
        task_dir = tmp_path / "task" / "hello"
        task_dir.mkdir(parents=True)
        (task_dir / "hello.yaml").write_text(task_yaml or _task())
        if readme:
            (task_dir / "README.md").write_text(readme)
        return task_dir

    return setup


@pytest.fixture
def run_generator(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Callable[[], None]:
    monkeypatch.syspath_prepend(str(REPO_ROOT))
    monkeypatch.setattr(sys, "argv", ["generate_task_readme.py"])
    from hack import generate_task_readme

    def run() -> None:
        with mock.patch.object(generate_task_readme, "catalog_root", return_value=tmp_path):
            generate_task_readme.main()

    return run


def test_idempotent(
    tmp_path: Path, task_repo: Callable[..., Path],
    run_generator: Callable[[], None], capsys: pytest.CaptureFixture[str],
) -> None:
    """Re-generation produces identical output."""
    task_repo(task_yaml=_task(
        params=[{"name": "X", "description": "x"}],
    ))
    run_generator()
    first = (tmp_path / "task" / "hello" / "README.md").read_text()
    run_generator()
    assert first == (tmp_path / "task" / "hello" / "README.md").read_text()
    assert "already up to date" in capsys.readouterr().out


def test_wrong_section_order(task_repo: Callable[..., Path], run_generator: Callable[[], None]) -> None:
    """Sections in wrong order get rewritten correctly."""
    task_dir = task_repo(task_yaml=_task(
        params=[{"name": "X", "description": "x"}],
        results=[{"name": "Y", "description": "y"}],
    ), readme=dedent("""\
        # hello task

        ## Results
        |name|description|
        |---|---|
        |Y|y|

        ## Parameters
        |name|description|default value|required|
        |---|---|---|---|
        |X|x||false|

        ## Additional info
    """))
    run_generator()
    readme = (task_dir / "README.md").read_text()
    assert readme == dedent("""\
        # hello task

        A test task.

        ## Parameters
        |name|description|default value|required|
        |---|---|---|---|
        |X|x||true|

        ## Results
        |name|description|
        |---|---|
        |Y|y|

        ## Additional info
    """)



def test_unknown_sections_preserved(task_repo: Callable[..., Path], run_generator: Callable[[], None]) -> None:
    """Custom sections survive regeneration."""
    task_dir = task_repo(readme=dedent("""\
        # hello task

        A test task.

        ## Some Random Section
        Keep this custom section.

        ## Additional info
    """))
    run_generator()
    readme = (task_dir / "README.md").read_text()
    assert readme == dedent("""\
        # hello task

        A test task.

        ## Some Random Section
        Keep this custom section.

        ## Additional info
    """)



def test_creates_readme_when_missing(task_repo: Callable[..., Path], run_generator: Callable[[], None]) -> None:
    """README is created from scratch when none exists."""
    task_dir = task_repo(task_yaml=_task(
        params=[
            {"name": "IMAGE", "description": "Image ref", "default": "", "type": "string"},
            {"name": "FILTER", "description": "Match a|b", "default": "a|b"},
        ],
        results=[{"name": "DIGEST", "description": "Digest for a|b"}],
        workspaces=[{"name": "source", "description": "Source code for a|b"}],
    ))
    assert not (task_dir / "README.md").exists()
    run_generator()
    readme = (task_dir / "README.md").read_text()
    assert readme == dedent("""\
        # hello task

        A test task.

        ## Parameters
        |name|description|default value|required|
        |---|---|---|---|
        |IMAGE|Image ref|""|false|
        |FILTER|Match a\\|b|a\\|b|false|

        ## Results
        |name|description|
        |---|---|
        |DIGEST|Digest for a\\|b|

        ## Workspaces
        |name|description|optional|
        |---|---|---|
        |source|Source code for a\\|b|false|
    """)



def test_preserves_warning_and_additional_info_sections(task_repo: Callable[..., Path], run_generator: Callable[[], None]) -> None:
    """Warning and Additional info sections are preserved."""
    task_dir = task_repo(task_yaml=_task(), readme=dedent("""\
        ## Warning
        This is a warning.

        # hello task

        ## Additional info

        Keep this custom note.
    """))
    run_generator()
    readme = (task_dir / "README.md").read_text()
    assert readme == dedent("""\
        # hello task

        A test task.

        ## Warning
        This is a warning.

        ## Additional info

        Keep this custom note.
    """)



def test_no_params_or_results(task_repo: Callable[..., Path], run_generator: Callable[[], None]) -> None:
    """README is generated correctly when no params or results."""
    task_dir = task_repo(task_yaml=_task())
    run_generator()
    readme = (task_dir / "README.md").read_text()
    assert readme == dedent("""\
        # hello task

        A test task.
    """)


@pytest.mark.parametrize(
    ("old_sections", "expected_custom_sections"),
    [
        (
            "## Additional details\n\nCustom note.\n\n## Something else\n\nMore notes.",
            "## Additional details\n\nCustom note.\n\n## Something else\n\nMore notes.",
        ),
        (
            "## Additional details\n\nCustom note.\n\n## Warning\n\nWatch out.",
            "## Additional details\n\nCustom note.\n\n## Warning\n\nWatch out.",
        ),
        (
            "## Additional details\n\nCustom note.\n\n## Warning\n\nWatch out.\n\n"
            "## Something else\n\nMore notes.",
            "## Additional details\n\nCustom note.\n\n## Warning\n\nWatch out.\n\n"
            "## Something else\n\nMore notes.",
        ),
        (
            "## Additional details\n\nCustom note.\n\n### Warning\n\nNested warning.\n\n"
            "## Something else\n\nMore notes.",
            "## Additional details\n\nCustom note.\n\n### Warning\n\nNested warning.\n\n"
            "## Something else\n\nMore notes.",
        ),
        (
            "## Additional details\n\nCustom note.\n\n"
            "## Parameters\n|name|description|default value|required|\n"
            "|---|---|---|---|\n|OLD_PARAM|Old parameter||true|\n\n"
            "## Usage\n\nUse the task here.\n\n"
            "## Results\n|name|description|\n|---|---|\n|OLD_RESULT|Old result|",
            "## Additional details\n\nCustom note.\n\n## Usage\n\nUse the task here.\n",
        ),
        (
            "## Additional info\n\n```markdown\n## Parameters\n## Warning\n```",
            "## Additional info\n\n```markdown\n## Parameters\n## Warning\n```",
        ),
    ],
    ids=[
        "unknown-after-additional-info",
        "warning-after-additional-info",
        "unknown-after-warning",
        "nested-warning",
        "additional-info-before-generated-sections",
        "headings-in-code-fence",
    ],
)
def test_regenerates_readme_with_reordered_sections(
    task_repo: Callable[..., Path],
    run_generator: Callable[[], None],
    old_sections: str,
    expected_custom_sections: str,
) -> None:
    task_dir = task_repo(
        task_yaml=_task(
            params=[{"name": "NEW_PARAM", "description": "New parameter"}],
            results=[{"name": "NEW_RESULT", "description": "New result"}],
        ),
        readme=f"# hello task\n\nOld description.\n\n{old_sections}\n",
    )
    expected = dedent("""\
        # hello task

        A test task.

        ## Parameters
        |name|description|default value|required|
        |---|---|---|---|
        |NEW_PARAM|New parameter||true|

        ## Results
        |name|description|
        |---|---|
        |NEW_RESULT|New result|

    """) + expected_custom_sections + "\n"
    readme = task_dir / "README.md"

    run_generator()
    assert readme.read_text() == expected

    run_generator()
    assert readme.read_text() == expected
