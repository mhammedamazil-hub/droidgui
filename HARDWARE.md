# Physical validation — NOT RUN

1. Install Platform Tools and the source with `python -m pip install '.[test,vision]'`. Use an unlocked disposable device with debugging authorized. Open Settings, check `adb devices -l` and record manufacturer, Android build, locale, orientation and adb version.
2. Run `DROIDGUI_TEST_SERIAL=SERIAL python -m pytest -m hardware -v`. This checks actual capture dimensions and a nonempty UI dump. No gestures are issued.
3. Run examples/observe.py then examples/settings.py with only that device connected. Compare screenshot and bounds in both rotations. Check the package wait and verify the foreground screen manually.
4. On a disposable test app with counters and a text field verify tap count, double tap timing, long press, drag, scroll, key events and text by reading resulting state. Test Arabic, Hindi and Malayalam only after SECURITY.md review. Compare actual field contents, not broadcast results.
5. Crop a non-sensitive icon and check location and negatives in different densities. Unplug during observation, confirm Disconnected and reconnect. Repeat on paired wireless debugging. Record failures by version before claiming compatibility. Delete captures and revoke debugging.
