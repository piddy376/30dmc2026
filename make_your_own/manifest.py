"""Build the manifest the static picker page reads."""
import json
from datetime import datetime, timezone
from pathlib import Path

from make_your_own.states import STATES

VARS = ("rain", "snow")


def build(dir: Path, run: datetime, isos: list[str]) -> dict:
    """Manifest of finished renders in `dir`; raises FileNotFoundError if any json/mp4/png is missing."""
    dir = Path(dir)
    states = []
    for iso in isos:
        entry = {"iso": iso, "name": STATES[iso].name, "group": STATES[iso].group}
        for var in VARS:
            stem = f"{iso}_{var}"
            for ext in ("json", "mp4", "png"):
                if not (dir / f"{stem}.{ext}").is_file():
                    raise FileNotFoundError(dir / f"{stem}.{ext}")
            meta = json.loads((dir / f"{stem}.json").read_text())
            entry[var] = {"mp4": meta["mp4"], "poster": meta["poster"], "has_precip": meta["has_precip"]}
        states.append(entry)
    states.sort(key=lambda s: s["name"])
    return {"run": f"{run:%Y-%m-%dT%H:%MZ}",
            "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "states": states}
