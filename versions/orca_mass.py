"""Read explicit filament mass from an OrcaSlicer G-code footer."""

import math
import re

_NUMBER = r"[0-9]+(?:\.[0-9]+)?"
_SINGLE = re.compile(_NUMBER)
_PER_FILAMENT = re.compile(rf"{_NUMBER}(?:[ \t]*,[ \t]*{_NUMBER})*")
_MASS_LINE = re.compile(
    r"^[ \t]*;[ \t]*(?P<label>total filament used|filament used)\s*\[g\]"
    r"[ \t]*=[ \t]*(?P<value>[^;\r\n]*?)[ \t]*(?:;[^\r\n]*)?\r?$",
    re.IGNORECASE | re.MULTILINE,
)


def read_filament_mass_g(gcode: str) -> float | None:
    """Return a positive explicit mass, never a volume or a guessed density."""
    values = {"total filament used": [], "filament used": []}
    for match in _MASS_LINE.finditer(gcode):
        values[match["label"].lower()].append(match["value"].strip())

    # Prefer the explicitly labelled total; otherwise sum per-filament grams.
    for label, pattern in (("total filament used", _SINGLE), ("filament used", _PER_FILAMENT)):
        readings = values[label]
        if not readings:
            continue
        if any(not pattern.fullmatch(value) for value in readings):
            return None
        numbers = {sum(float(part.strip()) for part in value.split(",")) for value in readings}
        if len(numbers) != 1:
            return None
        mass = numbers.pop()
        return mass if math.isfinite(mass) and mass > 0 else None
    return None
