"""Failures reported by DroidGUI."""


class DroidError(Exception):
    pass


class AdbError(DroidError):
    pass


class Unauthorized(AdbError):
    pass


class Disconnected(AdbError):
    pass


class CommandTimeout(AdbError):
    pass


class SelectionError(DroidError):
    pass


class ObservationError(DroidError):
    pass


class InvalidSelector(DroidError):
    pass


class InvalidCoordinate(DroidError):
    pass


class NotFound(DroidError):
    pass


class StaleElement(DroidError):
    pass


class WaitTimeout(DroidError):
    pass


class UnsupportedText(DroidError):
    pass
