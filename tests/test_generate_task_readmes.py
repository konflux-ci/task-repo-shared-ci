#!/usr/bin/env python3
"""Tests for hack/generate_task_readme.py."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from textwrap import dedent

import pytest
import yaml

SCRIPT = Path(__file__).parent.parent / "hack" / "generate_task_readme.py"


def _task(name="hello", params=None, results=None, workspaces=None):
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
def task_repo(tmp_path):
    def setup(task_yaml=None, readme=""):
        task_dir = tmp_path / "task" / "hello"
        task_dir.mkdir(parents=True)
        (task_dir / "hello.yaml").write_text(task_yaml or _task())
        if readme:
            (task_dir / "README.md").write_text(readme)
        for cmd in [
            ["git", "init"],
            ["git", "config", "user.email", "t@t"],
            ["git", "config", "user.name", "T"],
            ["git", "add", "."],
            ["git", "commit", "-m", "init"],
        ]:
            subprocess.run(cmd, cwd=tmp_path, capture_output=True, check=True)
        return task_dir

    return setup


def _run(tmp_path):
    return subprocess.run(
        [sys.executable, str(SCRIPT)], cwd=tmp_path, capture_output=True, text=True,
    )


def test_idempotent(tmp_path, task_repo):
    """Re-generation produces identical output."""
    task_repo(task_yaml=_task(
        params=[{"name": "X", "description": "x"}],
    ))
    _run(tmp_path)
    first = (tmp_path / "task" / "hello" / "README.md").read_text()
    r = _run(tmp_path)
    assert first == (tmp_path / "task" / "hello" / "README.md").read_text()
    assert "already up to date" in r.stdout


def test_wrong_section_order(tmp_path, task_repo):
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
    _run(tmp_path)
    readme = (task_dir / "README.md").read_text()
    assert readme.index("## Parameters") < readme.index("## Results")


def test_unknown_sections_dropped(tmp_path, task_repo):
    """Non-standard sections are dropped on regeneration."""
    task_dir = task_repo(readme=dedent("""\
        # hello task

        A test task.

        ## Some Random Section
        This should not survive.

        ## Additional info
    """))
    _run(tmp_path)
    readme = (task_dir / "README.md").read_text()
    assert "Some Random Section" not in readme
    assert "## Additional info" in readme


def test_creates_readme_when_missing(tmp_path, task_repo):
    """README is created from scratch when none exists."""
    task_dir = task_repo(task_yaml=_task(
        params=[{"name": "IMAGE", "description": "Image ref", "default": "", "type": "string"}],
        results=[{"name": "DIGEST", "description": "Image digest"}],
        workspaces=[{"name": "source", "description": "Source code"}],
    ))
    assert not (task_dir / "README.md").exists()
    r = _run(tmp_path)
    assert r.returncode == 0
    readme = (task_dir / "README.md").read_text()
    assert "# hello task" in readme
    assert "## Parameters" in readme
    assert "## Results" in readme
    assert "## Workspaces" in readme
    assert "## Additional info" in readme

def test_preserves_warning_and_additional_info_sections(tmp_path, task_repo):
    """Warning and Additional info sections are preserved."""
    task_dir = task_repo(task_yaml=_task(), readme=dedent("""\
        # hello task

        ## Warning
        This is a warning.

        ## Additional info
    """))
    r = _run(tmp_path)
    assert r.returncode == 0, r.stderr
    readme = (task_dir / "README.md").read_text()
    assert "## Warning" in readme
    assert "This is a warning." in readme
    assert "## Additional info" in readme
    assert readme.index("## Warning") < readme.index("# hello task")

def test_no_params_or_results(tmp_path, task_repo):
    """README is generated correctly when no params or results."""
    task_dir = task_repo(task_yaml=_task())
    r = _run(tmp_path)
    assert r.returncode == 0, r.stderr
    readme = (task_dir / "README.md").read_text()
    assert "## Parameters" not in readme
    assert "## Results" not in readme
    assert "## Workspaces" not in readme
