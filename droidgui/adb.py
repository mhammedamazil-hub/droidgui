import logging
import math
import re
import shlex
import subprocess
from dataclasses import dataclass
from .diagnostics import connection_guidance
from .errors import AdbError, CommandTimeout, Disconnected, SelectionError, Unauthorized

log = logging.getLogger("droidgui")


@dataclass(frozen=True)
class DeviceInfo:
    serial: str
    state: str


class Transport:
    def __init__(self, adb: str, timeout: float, serial: str = ""):
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout must be finite and positive")
        self.adb, self.timeout, self.serial = adb, timeout, serial
        self.closed = False

    def run(self, *args: str, label: str = "") -> bytes:
        if self.closed:
            raise Disconnected("Session closed; call connect again")
        name = label or args[0]
        cmd = [self.adb] + (["-s", self.serial] if self.serial else []) + list(args)
        log.debug("ADB %s on %s", name, self.serial or "host")
        try:
            p = subprocess.run(
                cmd, capture_output=True, timeout=self.timeout, stdin=subprocess.DEVNULL
            )
        except subprocess.TimeoutExpired:
            raise CommandTimeout(
                f"{name} timed out after {self.timeout}s; check state before repeating"
            ) from None
        except OSError as e:
            raise AdbError(
                "Cannot execute adb; install Android Platform Tools or supply adb=path"
            ) from e
        msg = p.stderr.lower()
        if p.returncode or re.search(
            rb"(?im)^(error:|exception occurred|security exception|java.lang.|failed to connect|cannot connect|aborted:|\*\* no activities)",
            p.stdout[:2048],
        ):
            msg += p.stdout.lower()
            if b"unauthorized" in msg:
                raise Unauthorized("Unlock device and approve USB debugging")
            if any(
                s in msg
                for s in (b"offline", b"no devices", b"closed", b"disconnected")
            ) or (b"device" in msg and b"not found" in msg):
                raise Disconnected(
                    "Device unavailable; check cable or wireless pairing and reconnect"
                )
            raise AdbError(
                f"{name} failed (exit {p.returncode}); check device permissions and command support"
            )
        return p.stdout

    def shell(self, *words: str) -> bytes:
        return self.run("shell", shlex.join(words), label=" ".join(words[:2]))


def devices(*, adb: str = "adb", timeout: float = 15) -> list[DeviceInfo]:
    rows = Transport(adb, timeout).run("devices").decode().splitlines()
    return [
        DeviceInfo(*line.split()[:2])
        for line in rows
        if "\t" in line and len(line.split()) >= 2
    ]


def select(serial: str | None, adb: str, timeout: float) -> Transport:
    matches = [
        d
        for d in devices(adb=adb, timeout=timeout)
        if serial is None or serial == d.serial
    ]
    if not matches:
        raise Disconnected(connection_guidance())
    if len(matches) != 1:
        raise SelectionError("Multiple devices; pass an explicit serial to connect")
    d = matches[0]
    if d.state == "unauthorized":
        raise Unauthorized("Approve debugging on the unlocked device")
    if d.state != "device":
        raise Disconnected(f"Device state: {d.state}; reconnect before using")
    return Transport(adb, timeout, d.serial)
