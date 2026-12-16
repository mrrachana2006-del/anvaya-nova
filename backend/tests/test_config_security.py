"""SEC-06 tests: strict DEBUG parsing and production SECRET_KEY enforcement."""
from __future__ import annotations

import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from backend.app import config


PROJECT_ROOT = Path(__file__).resolve().parents[2]


EXPLICIT_SECRET = "explicit-test-secret-value-9f2a"
DEV_SECRET = "existing-dev-test-secret-4c81"


def _package_dir(tmp_path: Path) -> Path:
    """Return a throwaway backend/app directory so .dev_secret stays out of the repo."""
    package_dir = tmp_path / "backend" / "app"
    package_dir.mkdir(parents=True)
    return package_dir


# --- DEBUG parsing ---------------------------------------------------------

@pytest.mark.parametrize("raw", ["true", "1", "yes", "on", " TRUE ", " On ", "\tYES\n"])
def test_debug_true_values(monkeypatch: pytest.MonkeyPatch, raw: str) -> None:
    monkeypatch.setenv("DEBUG", raw)
    assert config.parse_bool_env("DEBUG") is True


@pytest.mark.parametrize("raw", ["false", "0", "no", "off", "", "   ", " FALSE ", " Off "])
def test_debug_false_values(monkeypatch: pytest.MonkeyPatch, raw: str) -> None:
    monkeypatch.setenv("DEBUG", raw)
    assert config.parse_bool_env("DEBUG") is False


def test_debug_unset_uses_false_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DEBUG", raising=False)
    assert config.parse_bool_env("DEBUG", "False") is False


def test_debug_is_case_insensitive_and_whitespace_tolerant(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEBUG", "  YeS  ")
    assert config.parse_bool_env("DEBUG") is True
    monkeypatch.setenv("DEBUG", "  oFF  ")
    assert config.parse_bool_env("DEBUG") is False


def test_debug_false_string_does_not_enable_development(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("DEBUG", "False")
    monkeypatch.delenv("SECRET_KEY", raising=False)
    package_dir = _package_dir(tmp_path)

    assert config.parse_bool_env("DEBUG") is False
    with pytest.raises(config.ConfigurationError, match="SECRET_KEY"):
        config.resolve_secret_key(debug=False, package_dir=package_dir)
    assert not (package_dir.parent / ".dev_secret").exists()


def test_debug_zero_does_not_enable_development(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("DEBUG", "0")
    monkeypatch.delenv("SECRET_KEY", raising=False)
    package_dir = _package_dir(tmp_path)

    assert config.parse_bool_env("DEBUG") is False
    with pytest.raises(config.ConfigurationError, match="SECRET_KEY"):
        config.resolve_secret_key(debug=False, package_dir=package_dir)
    assert not (package_dir.parent / ".dev_secret").exists()


@pytest.mark.parametrize("raw", ["maybe", "enabled", "2", "True-ish"])
def test_invalid_debug_value_raises_clear_configuration_error(
    monkeypatch: pytest.MonkeyPatch, raw: str
) -> None:
    monkeypatch.setenv("DEBUG", raw)
    with pytest.raises(config.ConfigurationError) as exc_info:
        config.parse_bool_env("DEBUG")
    message = str(exc_info.value)
    assert "DEBUG" in message
    assert "boolean" in message
    # The offending value is not echoed, so it cannot be mistaken for a secret.
    assert raw not in message


# --- Production SECRET_KEY enforcement -------------------------------------

def test_production_missing_secret_fails(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("SECRET_KEY", raising=False)
    package_dir = _package_dir(tmp_path)

    with pytest.raises(config.ConfigurationError) as exc_info:
        config.resolve_secret_key(debug=False, package_dir=package_dir)
    message = str(exc_info.value)
    assert "SECRET_KEY" in message
    assert "production" in message.lower()
    assert "fallback" in message.lower()
    assert not (package_dir.parent / ".dev_secret").exists()


def test_production_whitespace_only_secret_fails(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("SECRET_KEY", "   \t\n  ")
    package_dir = _package_dir(tmp_path)

    with pytest.raises(config.ConfigurationError, match="SECRET_KEY"):
        config.resolve_secret_key(debug=False, package_dir=package_dir)
    assert not (package_dir.parent / ".dev_secret").exists()


# --- Development fallback --------------------------------------------------

def test_development_missing_secret_generates_dev_secret(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("SECRET_KEY", raising=False)
    package_dir = _package_dir(tmp_path)
    dev_file = package_dir.parent / ".dev_secret"

    generated = config.resolve_secret_key(debug=True, package_dir=package_dir)

    assert generated and generated.strip()
    assert dev_file.is_file()
    assert dev_file.read_text(encoding="utf-8") == generated


def test_development_reuses_existing_dev_secret(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("SECRET_KEY", raising=False)
    package_dir = _package_dir(tmp_path)
    dev_file = package_dir.parent / ".dev_secret"
    dev_file.write_text(DEV_SECRET, encoding="utf-8")

    resolved = config.resolve_secret_key(debug=True, package_dir=package_dir)

    assert resolved == DEV_SECRET
    assert dev_file.read_text(encoding="utf-8") == DEV_SECRET


def test_development_blank_dev_secret_is_replaced(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("SECRET_KEY", raising=False)
    package_dir = _package_dir(tmp_path)
    dev_file = package_dir.parent / ".dev_secret"
    dev_file.write_text("   \n  ", encoding="utf-8")

    resolved = config.resolve_secret_key(debug=True, package_dir=package_dir)

    assert resolved.strip()
    assert dev_file.read_text(encoding="utf-8") == resolved


@pytest.mark.skipif(os.name != "posix", reason="POSIX permission bits are not applicable here")
def test_development_secret_file_permissions_are_restricted(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("SECRET_KEY", raising=False)
    package_dir = _package_dir(tmp_path)

    config.resolve_secret_key(debug=True, package_dir=package_dir)

    dev_file = package_dir.parent / ".dev_secret"
    assert stat.S_IMODE(dev_file.stat().st_mode) == 0o600


def test_explicit_secret_in_development(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("SECRET_KEY", EXPLICIT_SECRET)
    package_dir = _package_dir(tmp_path)

    resolved = config.resolve_secret_key(debug=True, package_dir=package_dir)

    assert resolved == EXPLICIT_SECRET
    assert not (package_dir.parent / ".dev_secret").exists()


def test_explicit_secret_in_production(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("SECRET_KEY", EXPLICIT_SECRET)
    package_dir = _package_dir(tmp_path)

    resolved = config.resolve_secret_key(debug=False, package_dir=package_dir)

    assert resolved == EXPLICIT_SECRET
    assert not (package_dir.parent / ".dev_secret").exists()


# --- No secret leakage -----------------------------------------------------

def test_error_messages_and_logs_never_expose_secrets(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    package_dir = _package_dir(tmp_path)

    # Explicit key in both modes.
    monkeypatch.setenv("SECRET_KEY", EXPLICIT_SECRET)
    assert config.resolve_secret_key(debug=True, package_dir=package_dir) == EXPLICIT_SECRET
    assert config.resolve_secret_key(debug=False, package_dir=package_dir) == EXPLICIT_SECRET

    # Generated dev key.
    monkeypatch.delenv("SECRET_KEY", raising=False)
    generated = config.resolve_secret_key(debug=True, package_dir=package_dir)

    # Failure paths.
    with pytest.raises(config.ConfigurationError):
        config.resolve_secret_key(debug=False, package_dir=package_dir)
    monkeypatch.setenv("DEBUG", "unrecognised-value")
    with pytest.raises(config.ConfigurationError):
        config.parse_bool_env("DEBUG")

    captured = (
        caplog.text
        + capsys.readouterr().out
        + capsys.readouterr().err
    )
    assert EXPLICIT_SECRET not in captured
    assert generated not in captured


# --- Import-time / configuration loading ----------------------------------

def _import_config_subprocess(env_overrides: dict[str, str]) -> subprocess.CompletedProcess[str]:
    """Import config.py in a clean subprocess with only the supplied DEBUG/SECRET_KEY."""
    env = os.environ.copy()
    env.pop("DEBUG", None)
    env.pop("SECRET_KEY", None)
    env.update(env_overrides)
    code = (
        "from backend.app.config import settings; "
        "print('DEBUG', settings.DEBUG, 'HAS_KEY', bool(settings.SECRET_KEY))"
    )
    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=PROJECT_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_production_import_fails_without_secret_subprocess() -> None:
    result = _import_config_subprocess({"DEBUG": "false"})

    assert result.returncode != 0
    assert "SECRET_KEY" in result.stderr
    assert "production" in result.stderr.lower()
    assert "fallback" in result.stderr.lower()


def test_production_import_succeeds_with_explicit_secret_subprocess() -> None:
    result = _import_config_subprocess({"DEBUG": "false", "SECRET_KEY": EXPLICIT_SECRET})

    assert result.returncode == 0, result.stderr
    assert "DEBUG False" in result.stdout
    assert "HAS_KEY True" in result.stdout
    assert EXPLICIT_SECRET not in result.stdout
    assert EXPLICIT_SECRET not in result.stderr
