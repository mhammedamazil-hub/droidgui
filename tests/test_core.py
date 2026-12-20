import json, shlex, struct, zlib, base64
from pathlib import Path
import pytest
import droidgui as dg
from droidgui import errors as err

ADB = str(Path(__file__).with_name("fake_adb.py"))
XML = """<hierarchy rotation="0"><node class="FrameLayout" scrollable="true" bounds="[0,0][100,200]">
<node text="Wi-Fi" resource-id="settings:id/network" content-desc="Network" class="TextView" bounds="[10,10][80,30]"/>
<node text="Wi-Fi" bounds="[5,40][95,60]"/></node></hierarchy>"""


def png(color=0):
    def chunk(name, data):
        return (
            struct.pack(">I", len(data))
            + name
            + data
            + struct.pack(">I", zlib.crc32(name + data))
        )

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 100, 200, 8, 0, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress((b"\0" + bytes([color]) * 100) * 200))
        + chunk(b"IEND", b"")
    )


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setenv("DG_FIXTURE", str(tmp_path))
    (tmp_path / "devices").write_text("USB\tdevice")
    (tmp_path / "screen").write_bytes(png())
    (tmp_path / "xml").write_text(XML)
    return tmp_path


@pytest.fixture
def d(root):
    return dg.connect(adb=ADB)


def calls(root):
    return [json.loads(x) for x in (root / "calls").read_text().splitlines()]


def shell(root):
    return [shlex.split(a[3]) for a in calls(root) if a[2:3] == ["shell"]]


def test_selection(root):
    (root / "devices").write_text("A\tunauthorized\nB\tdevice\nC\toffline")
    assert len(dg.devices(adb=ADB)) == 3
    with pytest.raises(err.SelectionError):
        dg.connect(adb=ADB)
    with pytest.raises(err.Unauthorized):
        dg.connect("A", adb=ADB)
    with pytest.raises(err.Disconnected):
        dg.connect("C", adb=ADB)
    dg.connect("B", adb=ADB).home()
    assert calls(root)[-1] == ["-s", "B", "shell", "input keyevent KEYCODE_HOME"]


def test_network(root):
    addr = "192.168.1.4:32541"
    (root / "devices").write_text(addr + "\tdevice")
    d = dg.connect_network(addr, adb=ADB)
    d.disconnect()
    assert calls(root)[-1] == ["disconnect", addr]
    with pytest.raises(err.Disconnected):
        d.home()
    with pytest.raises(ValueError):
        dg.connect_network("-a:55", adb=ADB)


def test_disconnect(root, d):
    (root / "offline").touch()
    with pytest.raises(err.Disconnected):
        d.back()
    assert len(calls(root)) == 2
    (root / "offline").unlink()
    dg.connect(adb=ADB).back()


def test_timeout(root):
    (root / "stall").touch()
    with pytest.raises(err.CommandTimeout):
        dg.devices(adb=ADB, timeout=0.1)
    with pytest.raises(err.AdbError):
        dg.devices(adb="/missing-adb")


def test_observe(root, d):
    assert d.screenshot(root / "out") == (root / "out").read_bytes() == png()
    assert d.size() == (100, 200) and d.orientation() == "portrait"
    with pytest.raises(err.WaitTimeout):
        d.wait_for_change(png(), timeout=0)
    (root / "screen").write_bytes(png(2))
    assert d.wait_for_change(png())
    (root / "screen").write_bytes(b"bad")
    with pytest.raises(err.ObservationError):
        d.size()


def test_gestures(root, d):
    with pytest.raises(err.InvalidCoordinate):
        d.tap(100, 1)
    d.long_press(10, 20, 2)
    d.drag(5, 7, 20, 30)
    d.double_tap(1, 2)
    d.scroll()
    d.app_switch()
    assert [" ".join(x) for x in shell(root)] == [
        "input swipe 10 20 10 20 2000",
        "input draganddrop 5 7 20 30 800",
        "input tap 1 2 && input tap 1 2",
        "input swipe 50 150 50 50 350",
        "input keyevent KEYCODE_APP_SWITCH",
    ]


def test_selectors(root, d):
    assert len(d.find_all(text="Wi-Fi")) == 2
    e = d.find(
        resource_id="settings:id/network",
        description="Network",
        class_name="TextView",
        bounds=(10, 10, 80, 30),
    )
    assert e.attrs["text"] == "Wi-Fi"
    with pytest.raises(err.InvalidSelector):
        d.find(name="x")
    with pytest.raises(err.InvalidSelector):
        d.exists()
    assert d.find(scrollable=True).bounds == (0, 0, 100, 200)
    with pytest.raises(err.NotFound):
        d.scroll_to(text="Other", max_scrolls=1)
    assert ["input", "swipe", "50", "150", "50", "50", "350"] in shell(root)


def test_refresh(root, d):
    e = d.find(text="Wi-Fi")
    (root / "xml").write_text(XML.replace("[10,10]", "[20,20]"))
    e.click()
    assert shell(root)[-1] == ["input", "tap", "50", "25"]
    (root / "xml").write_text(XML.replace("Wi-Fi", "Mobile"))
    with pytest.raises(err.StaleElement):
        e.click()
    assert d.wait_gone(text="Wi-Fi")
    assert d.wait_for(text="Mobile")


def test_retry(root, d):
    def condition(device):
        try:
            return device.exists(text="Wi-Fi")
        finally:
            (root / "xml").write_text(XML)

    (root / "xml").write_text("<broken")
    assert d.wait_until(condition, interval=0.01)
    (root / "xml").write_text("<hierarchy/>")
    with pytest.raises(err.WaitTimeout):
        d.wait_gone(text="X", timeout=0)


def test_input(root, d):
    value = "Hi ' & $(abc);!"
    d.type_text(value)
    assert shell(root)[-1] == ["input", "text", value.replace(" ", "%s")]
    d.type_text("%s")
    assert [c[-1] for c in shell(root)[-2:]] == ["%", "s"]
    text = "മലയാളം हिन्दी عربي"
    with pytest.raises(err.UnsupportedText):
        d.type_text(text)
    (root / "ime").write_text("other")
    with pytest.raises(err.UnsupportedText):
        d.type_text(text, ime=True)
    (root / "ime").write_text("com.android.adbkeyboard/.AdbIME")
    d.type_text(text, ime=True)
    assert base64.b64decode(shell(root)[-1][-1]).decode() == text
    d.launch_app("com.android.settings")
    with pytest.raises(err.AdbError):
        d.open_url("https://example.org?a=1&b=2")


def test_identical_rows(root, d):
    row = '<node text="Buy" bounds="[0,0][80,10]"/>'
    other = row.replace("[0,0][80,10]", "[0,20][80,30]")
    (root / "xml").write_text("<hierarchy>" + row + other + "</hierarchy>")
    first = d.find(text="Buy")
    (root / "xml").write_text("<hierarchy>" + other + "</hierarchy>")
    with pytest.raises(err.StaleElement):
        first.click()
    assert not any(cmd[0] == "input" for cmd in shell(root))
