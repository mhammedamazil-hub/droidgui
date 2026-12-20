import os
import pytest
import droidgui as dg


@pytest.mark.hardware
def test_android_read_only():
    serial = os.getenv("DROIDGUI_TEST_SERIAL")
    if not serial:
        pytest.skip("Set DROIDGUI_TEST_SERIAL explicitly")
    d = dg.connect(serial)
    assert min(d.size()) > 0
    assert d.nodes()
    d.disconnect()
