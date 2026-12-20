"""PyAutoGUI-style top-level developer API backed by an active DroidGUI session."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Callable, TypeVar

from .adb import DeviceInfo, devices as _list_devices
from .device import Device, connect as _connect_device
from .diagnostics import DiagnosticReport, diagnose
from .errors import Disconnected, DroidError
from .ui import Bounds, Element, Node
from .vision import Match, locate

T = TypeVar("T")

FAILSAFE: bool = False
_active: Device | None = None
_last_position: tuple[int, int] = (0, 0)


def connect(
    serial: str | None = None, *, adb: str = "adb", timeout: float = 15
) -> Device:
    """Connect to an authorized Android device and set it as the active session."""
    global _active
    device = _connect_device(serial, adb=adb, timeout=timeout)
    _active = device
    return device


def disconnect() -> None:
    """Disconnect the active session, if one exists."""
    global _active
    if _active is not None:
        try:
            _active.disconnect()
        finally:
            _active = None


def get_device() -> Device:
    """Return the active Device session or raise Disconnected."""
    if _active is None:
        raise Disconnected(
            "No active DroidGUI session; call droidgui.connect() first."
        )
    return _active


def devices(*, adb: str = "adb", timeout: float = 15) -> list[DeviceInfo]:
    """List devices currently reported by `adb devices`."""
    return _list_devices(adb=adb, timeout=timeout)


def position() -> tuple[int, int]:
    """Return the last pointer coordinate passed to a touch/gesture operation.

    Android touchscreens do not expose a persistent system cursor, so this
    reflects the last coordinate targeted by DroidGUI.
    """
    return _last_position


def move_to(x: int, y: int) -> None:
    """Record a target coordinate without injecting a touch event."""
    global _last_position
    if type(x) is not int or type(y) is not int:
        raise ValueError("x and y must be integers")
    _last_position = (x, y)


def tap(x: int, y: int) -> None:
    """Tap the screen at pixel coordinates (x, y)."""
    global _last_position
    get_device().tap(x, y)
    _last_position = (x, y)


def double_click(x: int, y: int) -> None:
    """Double-tap the screen at pixel coordinates (x, y)."""
    global _last_position
    get_device().double_tap(x, y)
    _last_position = (x, y)


def long_press(x: int, y: int, duration: float = 1.0) -> None:
    """Long-press at (x, y) for `duration` seconds."""
    global _last_position
    get_device().long_press(x, y, duration=duration)
    _last_position = (x, y)


def swipe(
    x1: int, y1: int, x2: int, y2: int, duration: float = 0.35
) -> None:
    """Swipe from (x1, y1) to (x2, y2) over `duration` seconds."""
    global _last_position
    get_device().swipe(x1, y1, x2, y2, duration=duration)
    _last_position = (x2, y2)


def drag(
    x1: int, y1: int, x2: int, y2: int, duration: float = 0.8
) -> None:
    """Drag from (x1, y1) to (x2, y2) over `duration` seconds."""
    global _last_position
    get_device().drag(x1, y1, x2, y2, duration=duration)
    _last_position = (x2, y2)


def scroll(
    amount: int | str = 1,
    x: int | None = None,
    y: int | None = None,
) -> None:
    """Scroll vertically.

    Positive `amount` (or `"down"`) scrolls down; negative `amount` (or `"up"`)
    scrolls up. Passing 0 is a no-op.
    """
    device = get_device()
    if isinstance(amount, str):
        device.scroll(direction=amount)
        return
    if type(amount) is not int:
        raise ValueError("amount must be an integer or 'up'/'down'")
    if amount == 0:
        return
    direction = "down" if amount > 0 else "up"
    for _ in range(abs(amount)):
        if x is not None and y is not None:
            w, h = device.size()
            offset = max(2, h // 4)
            y_start = min(h - 1, y + offset // 2) if direction == "down" else max(0, y - offset // 2)
            y_end = max(0, y - offset // 2) if direction == "down" else min(h - 1, y + offset // 2)
            device.swipe(x, y_start, x, y_end)
        else:
            device.scroll(direction=direction)


def press(key: str) -> None:
    """Press an Android keycode (e.g. 'ENTER', 'BACK', 'HOME')."""
    get_device().press(key)


def key_down(key: str) -> None:
    """Not supported directly over standard `adb shell input keyevent`."""
    raise NotImplementedError(
        "Android's `input keyevent` does not support separate key_down events "
        "without a companion input service; use press() or hotkey()."
    )


def key_up(key: str) -> None:
    """Not supported directly over standard `adb shell input keyevent`."""
    raise NotImplementedError(
        "Android's `input keyevent` does not support separate key_up events "
        "without a companion input service; use press() or hotkey()."
    )


def hotkey(*keys: str) -> None:
    """Send a simple key combination using Android `input keycombination`."""
    if not keys:
        raise ValueError("Specify at least one key")
    normalized = [k.upper().removeprefix("KEYCODE_") for k in keys]
    alias = {"CTRL": "CTRL_LEFT", "ALT": "ALT_LEFT", "SHIFT": "SHIFT_LEFT"}
    mapped = ["KEYCODE_" + alias.get(k, k) for k in normalized]
    get_device()._adb.shell("input", "keycombination", *mapped)


def typewrite(text: str, interval: float = 0.0, *, ime: bool = False) -> None:
    """Type text into the focused Android field."""
    if interval < 0:
        raise ValueError("interval must be non-negative")
    device = get_device()
    if interval > 0 and not ime:
        for ch in text:
            device.type_text(ch, ime=False)
            time.sleep(interval)
    else:
        device.type_text(text, ime=ime)


def screenshot(path: str | Path | None = None) -> bytes:
    """Capture a PNG screenshot from the active device."""
    return get_device().screenshot(path=path)


def screen_size() -> tuple[int, int]:
    """Return `(width, height)` in pixels for the active device display."""
    return get_device().size()


def pixel(x: int, y: int) -> tuple[int, int, int]:
    """Return the `(R, G, B)` pixel color at `(x, y)` from a fresh screenshot.

    Requires the optional `vision` dependencies (`opencv-python-headless`, `numpy`).
    """
    try:
        import cv2
        import numpy as np
    except ImportError as exc:
        raise DroidError(
            "pixel() requires optional vision dependencies: pip install 'droidgui[vision]'"
        ) from exc
    data = screenshot()
    im = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
    if im is None:
        raise DroidError("Failed to decode screenshot PNG")
    h, w = im.shape[:2]
    if not (0 <= x < w and 0 <= y < h):
        raise ValueError(f"Pixel ({x}, {y}) outside {w}x{h} display")
    b, g, r = im[y, x]
    return int(r), int(g), int(b)


def locate_all_on_screen(
    image: bytes | str | Path,
    *,
    threshold: float = 0.95,
    region: Bounds | None = None,
    scales: tuple[float, ...] = (1.0,),
    limit: int = 10,
) -> list[Match]:
    """Locate all occurrences of `image` template on the active device screen."""
    return locate(
        screenshot(),
        image,
        threshold=threshold,
        region=region,
        scales=scales,
        limit=limit,
    )


def locate_on_screen(
    image: bytes | str | Path,
    *,
    threshold: float = 0.95,
    region: Bounds | None = None,
    scales: tuple[float, ...] = (1.0,),
) -> Match | None:
    """Locate the best match for `image` on the active device screen, or None."""
    matches = locate_all_on_screen(
        image, threshold=threshold, region=region, scales=scales, limit=1
    )
    return matches[0] if matches else None


def launch_app(package_name: str) -> None:
    """Launch an installed Android app by package name."""
    get_device().launch_app(package_name)


def open_url(url: str) -> None:
    """Open an HTTP(S) URL on the active device."""
    get_device().open_url(url)


def press_back() -> None:
    """Press the Android Back navigation button."""
    get_device().back()


def press_home() -> None:
    """Press the Android Home button."""
    get_device().home()


def get_ui_hierarchy() -> list[Node]:
    """Dump and parse the current UI hierarchy into Node objects."""
    return get_device().nodes()


def find_element(**query: Any) -> Element:
    """Find the first element matching the selector query."""
    return get_device().find(**query)


def wait_until(
    condition: Callable[[Device], T],
    timeout: float = 10,
    interval: float = 0.3,
) -> T:
    """Poll `condition(device)` until it returns a truthy value or times out."""
    return get_device().wait_until(condition, timeout=timeout, interval=interval)


def wait_for_screen_change(before: bytes, timeout: float = 10) -> bool:
    """Wait until the device screenshot differs from `before`."""
    return get_device().wait_for_change(before, timeout=timeout)


def sleep(seconds: float) -> None:
    """Pause execution for `seconds` seconds."""
    if seconds < 0:
        raise ValueError("seconds must be non-negative")
    time.sleep(seconds)


__all__ = [
    "FAILSAFE",
    "DiagnosticReport",
    "connect",
    "disconnect",
    "get_device",
    "devices",
    "diagnose",
    "position",
    "move_to",
    "tap",
    "double_click",
    "long_press",
    "swipe",
    "drag",
    "scroll",
    "press",
    "key_down",
    "key_up",
    "hotkey",
    "typewrite",
    "screenshot",
    "screen_size",
    "pixel",
    "locate_on_screen",
    "locate_all_on_screen",
    "launch_app",
    "open_url",
    "press_back",
    "press_home",
    "get_ui_hierarchy",
    "find_element",
    "wait_until",
    "wait_for_screen_change",
    "sleep",
]
