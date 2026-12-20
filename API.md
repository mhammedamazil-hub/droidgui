# Public API · 0.1.0

## Device management

`dg.devices(adb='adb', timeout=15)` returns a list of DeviceInfo(serial, state). `dg.connect(serial=None, adb='adb', timeout=15)` selects exactly one authorized device; with no serial, any ambiguity raises SelectionError. Timeouts are per subprocess in seconds. Use keyword arguments for adb and timeout.

For Android 11+ wireless debugging on a trusted network, pair manually using `adb pair HOST:PAIR_PORT` and enter the pairing code at the prompt. Use the separate connection port in `dg.connect_network('HOST:PORT')` (IPv4 or hostname). For already connected or mDNS targets use `dg.connect(serial)`. `device.disconnect()` closes the local session; only connect_network sessions also issue adb disconnect, which affects other clients using that address. USB debugging remains enabled.

## Screen observation

`device.screenshot(path=None)` returns PNG bytes and optionally saves them. `size()` returns (width,height) from a fresh screenshot. `orientation()` returns portrait, landscape or square, not rotation degrees. `hierarchy()` returns raw UI Automator XML bytes. `nodes()` or `dg.parse(xml)` returns depth-first Node objects with raw attrs and optional bounds (left, top, right, bottom), exclusive right and bottom.

## Touch and keys

`tap(x,y)`, `double_tap(x,y)`, `long_press(x,y,duration=1)`, `swipe(x,y,x2,y2,duration=.35)`, `drag(x,y,x2,y2,duration=.8)` validate integer screenshot pixels, origin top left. Durations in seconds. `scroll(direction='down', region=None)` performs a vertical swipe in bounds. Use a scrollable node's bounds for nested lists. `back()`, `home()`, `app_switch()`, `press('ENTER')` send Android key names. `launch_app(package)` issues a single launcher event via monkey. `open_url(url)` requests HTTP(S) VIEW; a chooser may appear.

## Text input

Focus a field before `type_text(text)`. Printable ASCII only by default; Android key mapping and target filters may drop or alter characters. Spaces and literal %s are encoded separately. Use press for ENTER or TAB. `type_text(text, ime=True)` requires a separately reviewed, installed and selected com.android.adbkeyboard/.AdbIME supporting ADB_INPUT_B64. It checks the selected IME, then sends package-scoped base64 UTF-8. This can transport Malayalam, Hindi, Arabic and other scripts; rendering and insertion are unverified. No APK bundled. See SECURITY.md.

## Selectors

`find_all(**query)` returns all matches in tree order, `find(**query)` the first or NotFound, `exists(**query)` a boolean. Exact AND filters: text, resource_id (full package:id/name), description, class_name, package, bounds (tuple), scrollable, clickable and enabled (last three booleans). Example: `device.find(text='Wi-Fi', enabled=True).click()`. Element.attrs and Element.bounds are snapshots. `refresh()` updates and returns the element; `click()` refreshes then taps its center. Recycled rows with identical labels and positions cannot be distinguished. `scroll_to(max_scrolls=5, region=None, **query)` searches while scrolling down and returns the first match or raises NotFound.

## Image matching

`from droidgui.vision import locate` then `hits = locate(device.screenshot(), 'icon.png', threshold=.95, region=None, scales=(.9, 1., 1.1), limit=10)`. Template accepts encoded bytes or path. Region uses screenshot bounds. Scales multiply template dimensions, not coordinates. Match.bounds, Match.center and Match.confidence refer to original display pixels and similarity (1 minus normalized color RMSE), not probability. Review before `device.tap(*hits[0].center)`. Nearby peaks are suppressed; alpha is ignored. Themes, animation, rotation and small uniform templates can mislead. Calibrate thresholds on negative examples.

## Verification

`wait_for(timeout=10, **query)` returns an Element. `wait_gone(timeout=10, **query)` and `wait_for_change(before, timeout=10)` return True on success; before is PNG bytes. Byte changes include clocks, animations and encoding changes. `wait_until(condition, timeout=10, interval=.3)` calls condition(device) until truthy, returning that result. Use observation-only predicates; NotFound and ObservationError are retried. Timeout is a polling budget, not cancellation of in-flight commands. An empty or malformed hierarchy is not a successful disappearance.

## Exceptions

Catch `droidgui.errors.DroidError` or its subclasses: AdbError (including Unauthorized, Disconnected, CommandTimeout), SelectionError, InvalidCoordinate, InvalidSelector, NotFound, StaleElement, UnsupportedText, ObservationError, WaitTimeout. Invalid options may raise ValueError; file and optional import errors propagate. A timeout can leave an action completed. Re-observe before deciding whether to retry.
