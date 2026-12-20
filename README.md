# DroidGUI 0.1.0

Control the default Android display from Python over authorized ADB. No root, AI service, server app or third-party Python dependency for the core. Pre-release quality: tested with a simulated device, not on Android hardware. MIT licensed.

## Install

Use Python 3.10+ in a virtual environment. Install Android SDK Platform Tools from https://developer.android.com/tools/releases/platform-tools and add adb to PATH. From the project root run:

```sh
python -m pip install dist/droidgui-0.1.0-py3-none-any.whl
```

Alternatively run `python -m pip install .` in the extracted source or `python -m pip install '.[vision]'` there for optional OpenCV and NumPy. Not published to PyPI. Enable Developer options and USB debugging on your test device. Unlock, connect with a data cable and approve your computer's fingerprint. Check `adb devices -l` before continuing. Only automate devices you own or have permission to use.

## Quickstart

```python
import droidgui as dg

print(dg.devices())
device = dg.connect()  # or dg.connect('SERIAL')
print(device.size(), device.orientation())
device.screenshot('screen.png')
device.disconnect()
```

See examples/observe.py, examples/settings.py, API.md, SECURITY.md, DECISIONS.md and HARDWARE.md in the source archive. Observe before acting. A command returning normally does not prove the intended effect. Use explicit waits on expected UI state.

## Troubleshooting

- No device: check data cable, host USB permissions, Platform Tools and `adb devices`. For unauthorized, unlock and approve the debugging prompt. For offline, reconnect and create a new session. Pass serial explicitly if more than one transport appears.
- UI dump failed: unlock, wait for animations to settle, try a larger command timeout. Canvas, games, WebViews and protected windows may expose little or no information. Try screenshot templates when allowed. Do not treat an incomplete tree as proof of absence.
- Unexpected tap: confirm orientation and coordinates on a fresh screenshot. OEM restrictions may block shell input. Never replay an uncertain action without checking its effect.
- To diagnose commands: `logging.getLogger('droidgui').setLevel(logging.DEBUG)` with a configured handler. Messages identify operation and serial, not text arguments.

## Develop

```sh
python -m pip install '.[test,vision]' build
python -m pytest -m 'not hardware'
python -m build
```

Tests use an executable Python fixture on POSIX. Hardware tests are separate. The optional documentation website in the development workspace is not required by the Python package.
