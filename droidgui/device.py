from __future__ import annotations
import base64
from collections import Counter
import math
import re
import struct
import time
import uuid
from pathlib import Path
from typing import Callable, TypeVar
from urllib.parse import urlsplit
from .adb import Transport, select
from .errors import (
    AdbError,
    InvalidCoordinate,
    NotFound,
    ObservationError,
    UnsupportedText,
    WaitTimeout,
)
from .ui import Bounds, Element, Node, parse, validate

T = TypeVar("T")


def connect(
    serial: str | None = None, *, adb: str = "adb", timeout: float = 15
) -> Device:
    return Device(select(serial, adb, timeout))


def connect_network(address: str, *, adb: str = "adb", timeout: float = 15) -> Device:
    host, _, port = address.rpartition(":")
    if (
        not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]*", host)
        or not port.isdecimal()
        or not 0 < int(port) < 65536
    ):
        raise ValueError("Use paired host:port")
    Transport(adb, timeout).run("connect", address)
    device = connect(address, adb=adb, timeout=timeout)
    device.network = True
    return device


class Device:
    def __init__(self, transport: Transport):
        self._adb = transport
        self.serial = transport.serial
        self.network = False

    def disconnect(self) -> None:
        if self.network and not self._adb.closed:
            Transport(self._adb.adb, self._adb.timeout).run("disconnect", self.serial)
        self._adb.closed = True

    def screenshot(self, path: str | Path | None = None) -> bytes:
        png = self._adb.run("exec-out", "screencap", "-p", label="screencap")
        if not (
            png.startswith(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR")
            and png.endswith(b"IEND\xaeB`\x82")
            and len(png) > 50
        ):
            raise ObservationError(
                "Missing or truncated PNG; check screen capture permission"
            )
        if path is not None:
            Path(path).write_bytes(png)
        return png

    def size(self) -> tuple[int, int]:
        return struct.unpack(">II", self.screenshot()[16:24])

    def orientation(self) -> str:
        w, h = self.size()
        return "square" if w == h else "portrait" if h > w else "landscape"

    def hierarchy(self) -> bytes:
        path = "/data/local/tmp/droidgui-" + uuid.uuid4().hex + ".xml"
        script = f"trap 'rm -f {path}' EXIT; uiautomator dump {path} >/dev/null && cat {path}"
        return self._adb.run("shell", script, label="uiautomator dump")

    def nodes(self) -> list[Node]:
        return parse(self.hierarchy())

    def find_all(self, **query) -> list[Element]:
        validate(query)
        nodes = [n for n in self.nodes() if n.matches(query)]
        counts = Counter(n.identity() for n in nodes)
        return [Element(self, query, n, counts[n.identity()] > 1) for n in nodes]

    def find(self, **query) -> Element:
        matches = self.find_all(**query)
        if not matches:
            raise NotFound(f"No element matching {list(query)}")
        return matches[0]

    def exists(self, **query) -> bool:
        return bool(self.find_all(**query))

    def wait_until(
        self,
        condition: Callable[[Device], T],
        timeout: float = 10,
        interval: float = 0.3,
    ) -> T:
        if (
            timeout < 0
            or interval <= 0
            or not all(map(math.isfinite, (timeout, interval)))
        ):
            raise ValueError("Invalid wait timing")
        end = time.monotonic() + timeout
        last = None
        while True:
            try:
                result = condition(self)
                if result:
                    return result
                last = None
            except (NotFound, ObservationError) as exc:
                last = exc
            left = end - time.monotonic()
            if left <= 0:
                raise WaitTimeout(
                    f"{condition.__name__ if hasattr(condition, '__name__') else 'Condition'} not met after {timeout}s; inspect screenshot before retrying"
                ) from last
            time.sleep(min(interval, left))

    def wait_for(self, timeout: float = 10, **query) -> Element:
        return self.wait_until(lambda d: d.find(**query), timeout)

    def wait_gone(self, timeout: float = 10, **query) -> bool:
        return self.wait_until(lambda d: not d.exists(**query), timeout)

    def wait_for_change(self, before: bytes, timeout: float = 10) -> bool:
        return self.wait_until(lambda d: d.screenshot() != before, timeout)

    def _points(self, *points: tuple[int, int]) -> None:
        w, h = self.size()
        for x, y in points:
            if type(x) != int or type(y) != int or not (0 <= x < w and 0 <= y < h):
                raise InvalidCoordinate(f"Point outside {w}x{h} display or not integer")

    def tap(self, x: int, y: int) -> None:
        self._points((x, y))
        self._adb.shell("input", "tap", str(x), str(y))

    def double_tap(self, x: int, y: int) -> None:
        self._points((x, y))
        self._adb.run(
            "shell", f"input tap {x} {y} && input tap {x} {y}", label="double tap"
        )

    def _move(
        self, kind: str, x: int, y: int, x2: int, y2: int, duration: float
    ) -> None:
        if not 0.001 <= duration < self._adb.timeout:
            raise ValueError(
                "Duration in seconds must be >= .001 and below command timeout"
            )
        self._points((x, y), (x2, y2))
        self._adb.shell(
            "input", kind, *map(str, (x, y, x2, y2, round(duration * 1000)))
        )

    def swipe(self, x: int, y: int, x2: int, y2: int, duration: float = 0.35) -> None:
        self._move("swipe", x, y, x2, y2, duration)

    def drag(self, x: int, y: int, x2: int, y2: int, duration: float = 0.8) -> None:
        self._move("draganddrop", x, y, x2, y2, duration)

    def long_press(self, x: int, y: int, duration: float = 1) -> None:
        self.swipe(x, y, x, y, duration)

    def scroll(self, direction: str = "down", region: Bounds | None = None) -> None:
        if direction not in ("up", "down"):
            raise ValueError("Use up or down")
        l, t, r, b = region or (0, 0, *self.size())
        if r <= l or b - t < 4:
            raise InvalidCoordinate("Empty scroll region")
        x = (l + r) // 2
        high, low = t + (b - t) // 4, t + 3 * (b - t) // 4
        if direction == "up":
            high, low = low, high
        self.swipe(x, low, x, high)

    def scroll_to(
        self, max_scrolls: int = 5, region: Bounds | None = None, **query
    ) -> Element:
        for i in range(max_scrolls + 1):
            found = self.find_all(**query)
            if found:
                return found[0]
            if i < max_scrolls:
                self.scroll(region=region)
        raise NotFound("Scroll limit reached")

    def press(self, key: str) -> None:
        key = key.upper().removeprefix("KEYCODE_")
        if not re.fullmatch("[A-Z0-9_]+", key):
            raise ValueError("Expected Android key name")
        self._adb.shell("input", "keyevent", "KEYCODE_" + key)

    def home(self) -> None:
        self.press("HOME")

    def back(self) -> None:
        self.press("BACK")

    def app_switch(self) -> None:
        self.press("APP_SWITCH")

    def launch_app(self, package: str) -> None:
        if not re.fullmatch(r"[A-Za-z][\w.]*", package):
            raise ValueError("Invalid package")
        self._adb.shell(
            "monkey", "-p", package, "-c", "android.intent.category.LAUNCHER", "1"
        )

    def open_url(self, url: str) -> None:
        parsed = urlsplit(url)
        if parsed.scheme not in ("https", "http") or not parsed.hostname:
            raise ValueError("Expected HTTP(S) URL")
        self._adb.shell("am", "start", "-a", "android.intent.action.VIEW", "-d", url)

    def type_text(self, text: str, *, ime: bool = False) -> None:
        if not text:
            return
        if ime:
            current = self._adb.shell(
                "settings", "get", "secure", "default_input_method"
            ).strip()
            if current != b"com.android.adbkeyboard/.AdbIME":
                raise UnsupportedText("Select trusted ADB Keyboard first")
            payload = base64.b64encode(text.encode()).decode()
            result = self._adb.shell(
                "am",
                "broadcast",
                "-p",
                "com.android.adbkeyboard",
                "-a",
                "ADB_INPUT_B64",
                "--es",
                "msg",
                payload,
            )
            if b"Broadcast completed" not in result:
                raise AdbError("IME broadcast not confirmed")
        else:
            if not text.isascii() or not text.isprintable():
                raise UnsupportedText("Printable ASCII only without ime=True")
            # Avoid Android input interpreting literal %s as a space.
            for part in re.split(r"(?<=%)(?=s)", text):
                self._adb.shell("input", "text", part.replace(" ", "%s"))
