"""Environment detection and first-run diagnostics for DroidGUI."""

from __future__ import annotations

import os
import platform
import shutil
import sys
from dataclasses import dataclass


@dataclass(frozen=True)
class DiagnosticReport:
    """Snapshot of the local environment for Android automation setup."""

    python_version: str
    platform_name: str
    is_termux: bool
    adb_path: str | None
    guidance: tuple[str, ...]


def is_termux() -> bool:
    """Return True when running inside a Termux environment on Android."""
    prefix = os.environ.get("PREFIX", "")
    return "TERMUX_VERSION" in os.environ or "/com.termux/" in prefix


def find_adb(adb: str = "adb") -> str | None:
    """Return the resolved path to the adb executable, or None if missing."""
    return shutil.which(adb)


def connection_guidance(*, termux: bool | None = None) -> str:
    """Return actionable guidance when no active ADB device is found."""
    in_termux = is_termux() if termux is None else termux
    if in_termux:
        return (
            "No active ADB device found in Termux. Note that `adb pair` only trusts "
            "the device and does not connect to it. In Android Developer options -> "
            "Wireless debugging, note the separate IP address & Port (not the pairing "
            "port) and run: `adb connect 127.0.0.1:<CONNECT_PORT>` (or your device "
            "Wi-Fi IP), then retry `dg.connect()`."
        )
    return (
        "No active ADB device found. Connect via USB with debugging approved, or "
        "for Wireless debugging run `adb connect <IP>:<CONNECT_PORT>` using the "
        "separate connect port shown on the main Wireless debugging screen "
        "(pairing alone does not connect). Then check `adb devices`."
    )


def diagnose(adb: str = "adb") -> DiagnosticReport:
    """Collect local environment diagnostics without modifying device state."""
    termux = is_termux()
    adb_path = find_adb(adb)
    tips: list[str] = []
    if adb_path is None:
        if termux:
            tips.append("Install ADB in Termux: `pkg install android-tools`.")
        else:
            tips.append(
                "Install Android SDK Platform Tools and add `adb` to your PATH."
            )
    else:
        tips.append(connection_guidance(termux=termux))
    return DiagnosticReport(
        python_version=platform.python_version(),
        platform_name=sys.platform,
        is_termux=termux,
        adb_path=adb_path,
        guidance=tuple(tips),
    )
