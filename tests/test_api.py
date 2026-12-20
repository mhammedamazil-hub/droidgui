import json
import struct
import zlib
from pathlib import Path
import pytest
import droidgui as dg
from droidgui import diagnostics, errors as err

ADB = str(Path(__file__).with_name("fake_adb.py"))


def _png(w=100, h=200):
    def chunk(tag, data):
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    raw = b"".join(b"\0" + b"\0\0\0" * w for _ in range(h))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


@pytest.fixture
def session(tmp_path, monkeypatch):
    monkeypatch.setenv("DG_FIXTURE", str(tmp_path))
    (tmp_path / "devices").write_text("dev1\tdevice\n")
    (tmp_path / "screen").write_bytes(_png(100, 200))
    (tmp_path / "xml").write_text(
        '<hierarchy><node text="OK" resource-id="id/ok" bounds="[10,20][50,60]" enabled="true"/></hierarchy>'
    )
    (tmp_path / "ime").write_text("com.android.adbkeyboard/.AdbIME\n")
    dev = dg.connect(adb=ADB)
    yield dev, tmp_path
    dg.disconnect()


def _calls(root: Path) -> list[list[str]]:
    return [json.loads(line) for line in (root / "calls").read_text().splitlines()]


def test_diagnostics_termux_guidance(monkeypatch):
    monkeypatch.setenv("TERMUX_VERSION", "0.118.0")
    assert diagnostics.is_termux() is True
    msg = diagnostics.connection_guidance()
    assert "adb connect 127.0.0.1:<CONNECT_PORT>" in msg
    assert "adb pair" in msg
    report = dg.diagnose(adb=ADB)
    assert report.is_termux is True
    assert report.python_version


def test_disconnected_without_session():
    dg.disconnect()
    with pytest.raises(err.Disconnected):
        dg.tap(10, 10)
    with pytest.raises(err.Disconnected):
        dg.screen_size()


def test_api_gestures_and_position(session):
    _, root = session
    assert dg.screen_size() == (100, 200)
    dg.move_to(12, 34)
    assert dg.position() == (12, 34)
    dg.tap(10, 20)
    assert dg.position() == (10, 20)
    dg.double_click(15, 25)
    dg.long_press(20, 30, duration=0.5)
    dg.swipe(10, 20, 30, 40, duration=0.2)
    dg.drag(10, 20, 30, 40, duration=0.3)
    dg.scroll(2)
    dg.scroll(-1)
    dg.scroll(0)
    flat = " ".join(" ".join(c) for c in _calls(root))
    assert "input tap 10 20" in flat
    assert "input tap 15 25 && input tap 15 25" in flat
    assert "input swipe 10 20 30 40 200" in flat
    assert "input draganddrop 10 20 30 40 300" in flat


def test_api_keyboard_and_utilities(session):
    _, root = session
    dg.press("ENTER")
    dg.typewrite("hi")
    dg.hotkey("CTRL", "A")
    dg.press_back()
    dg.press_home()
    dg.sleep(0)
    with pytest.raises(NotImplementedError):
        dg.key_down("A")
    with pytest.raises(NotImplementedError):
        dg.key_up("A")
    with pytest.raises(ValueError):
        dg.sleep(-1)
    flat = " ".join(" ".join(c) for c in _calls(root))
    assert "KEYCODE_ENTER" in flat
    assert "input text hi" in flat
    assert "KEYCODE_CTRL_LEFT KEYCODE_A" in flat
    assert "KEYCODE_BACK" in flat
    assert "KEYCODE_HOME" in flat


def test_api_screenshot_and_backend_protocol(session):
    dev, _ = session
    assert isinstance(dev, dg.Backend)
    png = dg.screenshot()
    assert png.startswith(b"\x89PNG")
    assert len(dg.get_ui_hierarchy()) > 0
