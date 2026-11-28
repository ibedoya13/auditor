"""Tests for the detection of secret-bearing files before staging a commit."""

from auditor.secrets import (
    SECRET_FILE_PATTERNS,
    find_secret_files,
    is_secret_file,
)


def test_env_files_are_treated_as_secret() -> None:
    """Every .env variant is a secret file, including the non-local ones."""
    assert is_secret_file(".env")
    assert is_secret_file(".env.local")
    assert is_secret_file(".env.production")
    assert is_secret_file(".env.development")
    assert is_secret_file(".env.test")


def test_npmrc_is_treated_as_secret() -> None:
    """.npmrc holds the npm registry auth token."""
    assert is_secret_file(".npmrc")


def test_private_key_files_are_treated_as_secret() -> None:
    """Key material never belongs in a commit."""
    assert is_secret_file("server.pem")
    assert is_secret_file("private.key")
    assert is_secret_file("cert.p12")
    assert is_secret_file("cert.pfx")
    assert is_secret_file("id_rsa")


def test_cloud_credential_files_are_treated_as_secret() -> None:
    """Cloud provider credential files are secret."""
    assert is_secret_file("credentials.json")
    assert is_secret_file("secrets.json")
    assert is_secret_file("service-account.json")
    assert is_secret_file("gcloud.json")


def test_nested_secret_files_are_treated_as_secret() -> None:
    """The check applies to the file name, at any depth."""
    assert is_secret_file("sub/dir/.npmrc")
    assert is_secret_file("packages/app/.env.production")


def test_ordinary_files_are_not_secret() -> None:
    """Regular project files must not be flagged."""
    assert not is_secret_file("package.json")
    assert not is_secret_file("src/index.js")
    assert not is_secret_file("README.md")
    assert not is_secret_file("environment.py")


def test_secret_patterns_are_not_matched_as_substrings() -> None:
    """'environment.py' must not match because of the '.env' inside it."""
    assert not is_secret_file("environment.py")
    assert not is_secret_file("my.env.js")


def test_find_secret_files_lists_only_the_secrets(tmp_path) -> None:
    """The scan reports the secret files present in the tree."""
    (tmp_path / ".npmrc").write_text("token")
    (tmp_path / "package.json").write_text("{}")
    nested = tmp_path / "sub"
    nested.mkdir()
    (nested / ".env.production").write_text("SECRET=1")

    found = find_secret_files(tmp_path)

    assert ".npmrc" in found
    assert "sub/.env.production" in found
    assert not any("package.json" in path for path in found)


def test_find_secret_files_returns_empty_for_a_clean_tree(tmp_path) -> None:
    """A tree without secrets produces no findings."""
    (tmp_path / "package.json").write_text("{}")
    assert find_secret_files(tmp_path) == []


def test_secret_patterns_cover_the_node_conventions() -> None:
    """The pattern list keeps the npm/Node conventions in scope."""
    assert ".npmrc" in SECRET_FILE_PATTERNS
    assert any(pattern.startswith(".env") for pattern in SECRET_FILE_PATTERNS)
