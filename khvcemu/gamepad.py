"""Game controllers on PC: which phone key each button stands for (the same layout as the Android app).

The D-pad and the left stick move, A is Action, B is Back, X is Magic, Y is Status and items, the shoulder
buttons and triggers are the two softkeys, Start is the left softkey (Pause, Continue) and Back (View, Select,
Share or Minus, depending on the controller) asks to quit, like Esc. SDL's game controller layer names the buttons
by position, so an Xbox, PlayStation or Switch pad all work the same way: "A" is the bottom face button.

Pure bookkeeping, no pygame: the window (frontend.py) turns SDL's events into button and axis names and presses
what this returns.
"""
from __future__ import annotations

QUIT = "QUIT"          # not a phone key: the window's "Quit the game?" question

# SDL game controller button name (pygame.CONTROLLER_BUTTON_<name>) -> phone key (keys.AVK) or QUIT
BUTTONS = {
    "DPAD_UP": "UP", "DPAD_DOWN": "DOWN", "DPAD_LEFT": "LEFT", "DPAD_RIGHT": "RIGHT",
    "A": "SELECT", "B": "CLR", "X": "STAR", "Y": "0",
    "LEFTSHOULDER": "SOFT1", "RIGHTSHOULDER": "SOFT2",
    "START": "SOFT1", "BACK": QUIT,
}
# triggers press the softkeys too, like the shoulder buttons
TRIGGERS = {"TRIGGERLEFT": "SOFT1", "TRIGGERRIGHT": "SOFT2"}
STICK_ZONE = 0.5       # how far the stick must lean (of its full travel) before it counts as a direction
STICK_RELEASE = 0.35   # and how far back it must come before the direction lets go
TRIGGER_ZONE = 0.5     # how far a trigger must be pulled


class PadState:
    """What the controllers hold. A key can be held by several things at once (the D-pad and the stick, two
    controllers), so it goes down when the first one presses it and up when the last one lets go. Each call
    returns the changes as [(key, pressed)]."""

    def __init__(self):
        self.held: dict = {}            # key -> set of sources holding it; a source is (controller id, what)
        self.sticks: dict = {}          # controller id -> [x, y] of its left stick, -1..1

    def _set(self, source, key, on: bool) -> list:
        holders = self.held.setdefault(key, set())
        was = bool(holders)
        (holders.add if on else holders.discard)(source)
        now = bool(holders)
        return [(key, now)] if now != was else []

    def button(self, pad, name: str, pressed: bool) -> list:
        key = BUTTONS.get(name)
        if not key:
            return []
        if pressed and (pad, name) in self.held.get(key, ()):
            return [(key, True)]        # its release was missed: a new press is still a press (the window ignores a repeat)
        return self._set((pad, name), key, pressed)

    def forget(self):
        """Forget what is held, without any changes: the window has already let go of the keys (it went into the
        background, where SDL sends no controller events, so the releases would be lost)."""
        self.held.clear()
        self.sticks.clear()

    def axis(self, pad, name: str, value: float) -> list:
        """`value` from -1 to 1 (a trigger from 0 to 1)."""
        if name in TRIGGERS:
            return self._set((pad, name), TRIGGERS[name], value > TRIGGER_ZONE)
        if name not in ("LEFTX", "LEFTY"):
            return []
        xy = self.sticks.setdefault(pad, [0.0, 0.0])
        xy[0 if name == "LEFTX" else 1] = value
        x, y = xy
        out = []
        for key, lean in (("LEFT", -x), ("RIGHT", x), ("UP", -y), ("DOWN", y)):
            # a direction goes on past STICK_ZONE and off only below STICK_RELEASE, so a stick resting near the
            # edge does not flicker the key
            on = lean > (STICK_RELEASE if (pad, "stick") in self.held.get(key, ()) else STICK_ZONE)
            out += self._set((pad, "stick"), key, on)
        return out

    def unplug(self, pad) -> list:
        """A controller was unplugged: let go of everything it held."""
        self.sticks.pop(pad, None)
        out = []
        for key, holders in self.held.items():
            mine = {s for s in holders if s[0] == pad}
            if mine:
                holders -= mine
                if not holders:
                    out.append((key, False))
        for key in [k for k, holders in self.held.items() if not holders]:
            del self.held[key]
        return out


def axis_value(raw: int) -> float:
    """SDL's -32768..32767 as -1..1."""
    return max(-1.0, min(1.0, raw / 32767.0))
