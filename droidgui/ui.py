from __future__ import annotations
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING
from xml.etree import ElementTree as ET
from .errors import InvalidSelector, ObservationError, StaleElement

if TYPE_CHECKING:
    from .device import Device

Bounds = tuple[int, int, int, int]
KEYS = {
    "text": "text",
    "resource_id": "resource-id",
    "description": "content-desc",
    "class_name": "class",
    "package": "package",
    "scrollable": "scrollable",
    "clickable": "clickable",
    "enabled": "enabled",
    "bounds": "bounds",
}


def validate(query: dict) -> None:
    if not query:
        raise InvalidSelector("Specify at least one selector")
    for k, v in query.items():
        if k == "bounds":
            if (
                isinstance(v, tuple)
                and len(v) == 4
                and all(type(x) is int for x in v)
                and v[0] < v[2]
                and v[1] < v[3]
            ):
                continue
        elif k in ("scrollable", "clickable", "enabled"):
            if isinstance(v, bool):
                continue
        elif k in KEYS and isinstance(v, str):
            continue
        raise InvalidSelector(f"Unknown or malformed selector: {k}")


@dataclass
class Node:
    attrs: dict[str, str]
    bounds: Bounds | None

    def identity(self) -> tuple[str | None, ...]:
        return tuple(
            self.attrs.get(k)
            for k in ("package", "class", "resource-id", "text", "content-desc")
        )

    def matches(self, query: dict) -> bool:
        return all(
            self.bounds == v
            if k == "bounds"
            else self.attrs.get(KEYS[k])
            == (str(v).lower() if isinstance(v, bool) else v)
            for k, v in query.items()
        )


def parse(xml: bytes | str) -> list[Node]:
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as e:
        raise ObservationError("Invalid UI XML; wait for the screen to settle") from e
    nodes = []
    if root.tag == "hierarchy":
        for el in root.iter("node"):
            match = re.fullmatch(
                r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", el.get("bounds", "")
            )
            bounds = None
            if match:
                l, t, r, b = map(int, match.groups())
                if r > l and b > t:
                    bounds = (l, t, r, b)
            nodes.append(Node(el.attrib, bounds))
    if not nodes:
        raise ObservationError("Empty UI tree; try screenshot matching")
    return nodes


@dataclass
class Element:
    device: Device
    query: dict
    node: Node
    duplicate: bool = False

    @property
    def bounds(self) -> Bounds | None:
        return self.node.bounds

    @property
    def attrs(self) -> dict[str, str]:
        return self.node.attrs

    def refresh(self) -> Element:
        candidates = [
            e
            for e in self.device.find_all(**self.query)
            if e.node.identity() == self.node.identity()
        ]
        if self.duplicate or len(candidates) > 1:
            candidates = [e for e in candidates if e.bounds == self.bounds]
        if len(candidates) != 1:
            raise StaleElement(
                "Target changed or ambiguous; refine selector and find again"
            )
        self.node = candidates[0].node
        return self

    def click(self) -> None:
        box = self.refresh().bounds
        if not box or self.attrs.get("enabled") == "false":
            raise StaleElement("No usable bounds or element disabled")
        l, t, r, b = box
        self.device.tap((l + r) // 2, (t + b) // 2)
