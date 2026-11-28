"""Tests for the guard that keeps secret files out of the remediation commit.

The auditor commits on repositories it does not own, so a credential file
that is present but not tracked by git must never end up in the commit.
"""

import subprocess
from pathlib import Path

import pytest

from auditor.actions import (
    SECRET_EXCLUDED_MESSAGE,
    stage_remediation_changes,
)


def init_repo(repo: Path) -> None:
    """Create a git repo with one commit, so HEAD exists."""
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(
        ["git", "-C", str(repo), "config", "user.email", "t@t.t"], check=True
    )
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "t"], check=True)
    (repo / "package.json").write_text("{}")
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-qm", "init"], check=True)


def staged_files(repo: Path) -> list[str]:
    """List the files currently in the index."""
    result = subprocess.run(
        ["git", "-C", str(repo), "diff", "--cached", "--name-only", "-z"],
        capture_output=True,
        text=True,
        check=True,
    )
    return [name for name in result.stdout.split("\0") if name]


def test_untracked_npmrc_is_not_staged(tmp_path: Path) -> None:
    """An untracked .npmrc must not be swept into the commit."""
    repo = tmp_path / "repo"
    repo.mkdir()
    init_repo(repo)
    (repo / ".npmrc").write_text("//registry.npmjs.org/:_authToken=npm_secret")
    (repo / "package-lock.json").write_text("{}")

    stage_remediation_changes(str(repo))

    staged = staged_files(repo)
    assert ".npmrc" not in staged
    assert "package-lock.json" in staged


def test_untracked_env_production_is_not_staged(tmp_path: Path) -> None:
    """An untracked .env.production must not be swept into the commit."""
    repo = tmp_path / "repo"
    repo.mkdir()
    init_repo(repo)
    (repo / ".env.production").write_text("SECRET=1")
    (repo / "package-lock.json").write_text("{}")

    stage_remediation_changes(str(repo))

    assert ".env.production" not in staged_files(repo)


def test_nested_npmrc_is_not_staged(tmp_path: Path) -> None:
    """A credential file in a subdirectory is also left out."""
    repo = tmp_path / "repo"
    repo.mkdir()
    init_repo(repo)
    nested = repo / "packages" / "app"
    nested.mkdir(parents=True)
    (nested / ".npmrc").write_text("//registry.npmjs.org/:_authToken=npm_secret")
    (repo / "package-lock.json").write_text("{}")

    stage_remediation_changes(str(repo))

    assert "packages/app/.npmrc" not in staged_files(repo)


def test_regular_changes_are_staged(tmp_path: Path) -> None:
    """The remediation files are still staged."""
    repo = tmp_path / "repo"
    repo.mkdir()
    init_repo(repo)
    (repo / "package-lock.json").write_text("{}")
    (repo / "package.json").write_text('{"overrides": {}}')

    stage_remediation_changes(str(repo))

    staged = staged_files(repo)
    assert "package-lock.json" in staged
    assert "package.json" in staged


def test_deleted_tracked_file_is_staged(tmp_path: Path) -> None:
    """A deletion of a tracked file is part of the remediation."""
    repo = tmp_path / "repo"
    repo.mkdir()
    init_repo(repo)
    (repo / "old-lock.json").write_text('{"old": true}')
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-qm", "add lock"], check=True)
    (repo / "old-lock.json").unlink()
    (repo / "package-lock.json").write_text('{"new": true}')

    stage_remediation_changes(str(repo))

    staged = staged_files(repo)
    assert "old-lock.json" in staged
    assert "package-lock.json" in staged


def test_already_tracked_secret_file_is_left_untouched(tmp_path: Path) -> None:
    """A secret already tracked by git is kept out of the commit too.

    The auditor's commit only carries dependency changes, so a credential
    file never rides along, no matter whether it was tracked before.
    """
    repo = tmp_path / "repo"
    repo.mkdir()
    init_repo(repo)
    (repo / ".npmrc").write_text("token")
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-qm", "add npmrc"], check=True)
    (repo / ".npmrc").write_text("token-changed")
    (repo / "package-lock.json").write_text("{}")

    stage_remediation_changes(str(repo))

    assert ".npmrc" not in staged_files(repo)


def test_secret_files_are_left_on_disk(tmp_path: Path) -> None:
    """Excluding a file from the commit does not delete it."""
    repo = tmp_path / "repo"
    repo.mkdir()
    init_repo(repo)
    npmrc = repo / ".npmrc"
    npmrc.write_text("token")

    stage_remediation_changes(str(repo))

    assert npmrc.exists()
    assert npmrc.read_text() == "token"


def test_staging_reports_the_excluded_files(tmp_path: Path) -> None:
    """The caller is told which files were kept out of the commit."""
    repo = tmp_path / "repo"
    repo.mkdir()
    init_repo(repo)
    (repo / ".npmrc").write_text("token")

    excluded = stage_remediation_changes(str(repo))

    assert ".npmrc" in excluded


def test_staging_reports_nothing_excluded_on_a_clean_tree(tmp_path: Path) -> None:
    """Without credential files there is nothing to report."""
    repo = tmp_path / "repo"
    repo.mkdir()
    init_repo(repo)
    (repo / "package-lock.json").write_text("{}")

    excluded = stage_remediation_changes(str(repo))

    assert excluded == []


def test_excluded_message_names_the_files(tmp_path: Path) -> None:
    """The message tells the user which files were skipped and why."""
    repo = tmp_path / "repo"
    repo.mkdir()
    init_repo(repo)
    (repo / ".npmrc").write_text("token")
    (repo / "package-lock.json").write_text("{}")

    message = SECRET_EXCLUDED_MESSAGE.format(files=", ".join([".npmrc"]))

    assert ".npmrc" in message
    assert "npmrc" in message.lower()


def test_staging_works_in_a_repo_without_commits(tmp_path: Path) -> None:
    """A repo with no commit yet is still handled."""
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(
        ["git", "-C", str(repo), "config", "user.email", "t@t.t"], check=True
    )
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "t"], check=True)
    (repo / ".npmrc").write_text("token")
    (repo / "package-lock.json").write_text("{}")

    stage_remediation_changes(str(repo))

    staged = staged_files(repo)
    assert ".npmrc" not in staged
    assert "package-lock.json" in staged


@pytest.mark.parametrize("name", [".npmrc", ".env.production", "id_rsa", "server.pem"])
def test_exclusion_covers_the_common_credential_names(
    tmp_path: Path, name: str
) -> None:
    """Each credential convention is kept out of the commit."""
    repo = tmp_path / "repo"
    repo.mkdir()
    init_repo(repo)
    (repo / name).write_text("secret")
    (repo / "package-lock.json").write_text("{}")

    stage_remediation_changes(str(repo))

    assert name not in staged_files(repo)
