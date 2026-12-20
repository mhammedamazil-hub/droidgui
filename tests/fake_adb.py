#!/usr/bin/env python3
import os, sys, time, json, shlex, pathlib

root = pathlib.Path(os.environ["DG_FIXTURE"])
args = sys.argv[1:]
with (root / "calls").open("a") as stream:
    print(json.dumps(args), file=stream)
if (root / "stall").exists():
    time.sleep(3)
if args == ["devices"]:
    print("List of devices attached\n" + (root / "devices").read_text())
    sys.exit()
if args[0] in ("disconnect", "connect"):
    sys.exit()
assert args[0] == "-s"
if (root / "offline").exists():
    sys.exit("error: device offline")
if args[2:] == ["exec-out", "screencap", "-p"]:
    sys.stdout.buffer.write((root / "screen").read_bytes())
    sys.exit()
assert args[2] == "shell" and len(args) == 4
words = shlex.split(args[3])
if "uiautomator dump" in args[3]:
    print((root / "xml").read_text())
elif words[:2] == ["settings", "get"]:
    print((root / "ime").read_text())
elif words[:2] == ["am", "broadcast"]:
    print("Broadcast completed: result=0")
elif words[:2] == ["am", "start"]:
    print("Error: unable to resolve Intent")
elif words[0] not in ("input", "monkey"):
    sys.exit("unsupported")
