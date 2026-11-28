"""Detection of files that commonly hold credentials.

The auditor runs git commands on repositories it does not own, so it must
never stage a file that looks like a secret into a commit.
"""

from fnmatch import fnmatch
from pathlib import Path

#: File names that hold credentials or key material. Matched against the
#: file name only, at any depth of the repository.
SECRET_FILE_PATTERNS: tuple[str, ...] = (
    # Environment files (every variant, not only the ".local" ones)
    ".env",
    ".env.*",
    ".envrc",
    # Package registries and package-manager auth
    ".npmrc",
    ".pypirc",
    ".netrc",
    # Key material
    "*.pem",
    "*.key",
    "*.p12",
    "*.pfx",
    "*.jks",
    "*.keystore",
    "id_rsa",
    "id_dsa",
    "id_ecdsa",
    "id_ed25519",
    # Cloud and service credentials
    "credentials.json",
    "secrets.json",
    "service-account.json",
    "serviceaccount.json",
    "gcloud.json",
)


def is_secret_file(path: str | Path) -> bool:
    """Return True when the file name matches a secret-bearing convention.

    Only the file name is considered, so the check works for any depth
    inside a repository. ``.env`` is matched exactly and ``.env.production``
    by the ``.env.*`` pattern; a name that merely contains ".env", such as
    ``environment.py``, is not a match.
    """
    name = Path(path).name
    return any(fnmatch(name, pattern) for pattern in SECRET_FILE_PATTERNS)


def find_secret_files(repo_path: str | Path) -> list[str]:
    """List the secret-bearing files present in a repository.

    Returns the paths relative to ``repo_path``, sorted. The repository's
    own ``.git`` directory is never descended into.
    """
    root = Path(repo_path)
    if not root.is_dir():
        return []
    found: list[str] = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(root)
        if ".git" in relative.parts:
            continue
        if is_secret_file(path):
            found.append(relative.as_posix())
    return sorted(found)
