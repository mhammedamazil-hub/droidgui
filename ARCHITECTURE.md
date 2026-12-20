# DroidGUI Architecture & Backend Decision

## 1. Backend Comparison

| Mechanism | Root | Setup Complexity | Runtime Deps | Screenshots | Touch & Keys | UI Tree | Termux | Desktop (Linux/Win/macOS) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **ADB over USB** | No | Low (enable USB debugging) | `adb` binary | Yes (`screencap`) | Yes (`input`) | Yes (`uiautomator dump`) | No (no USB host to self) | Yes |
| **ADB Wireless Debugging (Android 11+)** | No | Medium (one-time `adb pair` + `adb connect`) | `adb` binary | Yes | Yes | Yes | Yes (via `127.0.0.1:<connect_port>` or LAN IP) | Yes |
| **AccessibilityService Companion APK** | No | High (sideload APK + enable service) | APK + socket protocol | Android 11+ API | Gestures (limited key injection) | Yes (fast) | Yes | Yes (with forwarding) |
| **Local Companion Server (app_process / scrcpy-like)** | No | Medium–High (push jar over ADB) | Java/DEX payload | Fast | Yes | Separate | Via ADB | Yes |

## 2. Decision

DroidGUI keeps **ADB (USB + Wireless Debugging)** as the primary backend behind the `droidgui.backend.Backend` protocol:

- Requires zero root, zero companion APK installation, and zero third-party core Python dependencies.
- Provides unified screenshot, UI hierarchy, touch, swipe, key event, and app launch operations on Android.
- Cleanly separates the PyAutoGUI-style public API (`droidgui/api.py`) from the transport layer (`droidgui/adb.py`, `droidgui/device.py`), allowing an AccessibilityService or companion-server backend to be added later without breaking user code.

## 3. Termux / Wireless Debugging: Why `adb pair` Succeeds While `adb devices` Is Empty

On Android 11+, Wireless Debugging uses **two different ports**:

1. **Pairing port** (shown inside *Pair device with pairing code*): used once by `adb pair <ip>:<pairing_port>`. It trusts the client certificate and then closes. **Pairing does not establish an active connection.**
2. **Connect port** (shown on the main *Wireless debugging* screen under *IP address & Port*): used by `adb connect <ip>:<connect_port>`.

Until `adb connect` runs against the connect port, `adb devices` is legitimately empty and `dg.connect()` raises `Disconnected`.
In Termux on the same device (e.g. Samsung Galaxy Tab A9 with Python 3.13):

```sh
pkg install android-tools
adb pair 127.0.0.1:<PAIRING_PORT>    # one-time trust
adb connect 127.0.0.1:<CONNECT_PORT> # required active connection
adb devices                          # should now show "device"
```

Then in Python:

```python
import droidgui as dg

dg.connect()
print(dg.screen_size())
dg.tap(500, 300)
```
