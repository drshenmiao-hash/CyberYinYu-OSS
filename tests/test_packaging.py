"""Release archive contents must not include secrets, logs, or memory files."""

from __future__ import annotations

import importlib.util
import tarfile
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _load_builder():
    # The project folder is named "packaging", which collides with the PyPA
    # packaging package that pytest/pip install. Load the file directly.
    spec = importlib.util.spec_from_file_location(
        "cyberyinyu_build_release",
        ROOT / "packaging" / "build_release.py",
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


builder = _load_builder()


@pytest.mark.parametrize(
    "path",
    [
        "otowa.env",
        "otowa.env.bak",
        ".env",
        ".env.local",
        "logs/bot.log",
        "data/usage.sqlite3",
        "data/heat_mode.json",
        "data/tool_rate_limits.sqlite3",
        "memory/global.json",
        "memory/groups/123.json",
        "secret.pem",
        "id_rsa.key",
    ],
)
def test_sensitive_paths_are_flagged(path: str) -> None:
    assert builder.is_sensitive_release_path(Path(path)) is True


@pytest.mark.parametrize(
    "path",
    [
        ".env.example",
        "README.md",
        "bot.py",
        "memory/GROUP_MEMORY_TEMPLATE.md",
        "memory/GLOBAL_MEMORY.md",
        "packaging/linux/install.sh",
    ],
)
def test_public_paths_are_allowed(path: str) -> None:
    assert builder.is_sensitive_release_path(Path(path)) is False


def test_linux_installer_preserves_runtime_data() -> None:
    script = (ROOT / "packaging" / "linux" / "install.sh").read_text(encoding="utf-8")
    for token in ("otowa.env", "memory/groups", "memory/global.json", "logs", "data", ".venv"):
        assert f"--exclude='{token}'" in script or f'--exclude="{token}"' in script


def _archive_names(root: Path) -> set[str]:
    names: set[str] = set()
    tarball = next(root.glob("cyberyinyu-*-linux.tar.gz"))
    with tarfile.open(tarball, "r:gz") as archive:
        names.update(archive.getnames())
    zipped = next(root.glob("cyberyinyu-*-windows.zip"))
    with zipfile.ZipFile(zipped) as archive:
        names.update(archive.namelist())
    return names


def test_release_archives_exclude_sensitive_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(builder, "DIST", tmp_path)
    assert builder.main() == 0
    names = _archive_names(tmp_path)
    assert names, "release archives were empty"
    posix_names = {name.replace("\\", "/") for name in names}

    forbidden_substrings = (
        "/otowa.env",
        "otowa.env/",
        "/.env/",
        "/logs/",
        "/data/",
        "memory/groups/",
        "memory/global.json",
        "heat_mode.json",
        ".sqlite3",
        ".pem",
        "/.git/",
    )
    leaked = [
        name
        for name in posix_names
        if any(part in f"/{name}" if not part.startswith(".") else part in name for part in forbidden_substrings)
        and ".env.example" not in name
        and not name.endswith(".env.example")
    ]
    # Simpler explicit checks:
    assert not any(Path(name).name == "otowa.env" for name in posix_names)
    assert not any("memory/groups/" in name for name in posix_names)
    assert not any(name.endswith("memory/global.json") for name in posix_names)
    assert not any("/logs/" in name or name.endswith("/logs") for name in posix_names)
    assert not any("/data/" in name for name in posix_names)
    assert not any(name.endswith((".sqlite3", ".pem", ".key")) for name in posix_names)

    assert any(name.endswith("bot.py") for name in posix_names)
    assert any(name.endswith(".env.example") for name in posix_names)
    assert any(name.endswith("install.sh") for name in posix_names)
    assert any(name.endswith("install.ps1") for name in posix_names)
    assert (tmp_path / "SHA256SUMS").is_file()
    checksums = (tmp_path / "SHA256SUMS").read_text(encoding="utf-8")
    assert f"cyberyinyu-{builder.VERSION}-linux.tar.gz" in checksums
    assert f"cyberyinyu-{builder.VERSION}-windows.zip" in checksums
    # silence unused
    del leaked
