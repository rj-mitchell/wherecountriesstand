"""Write data_static/lives_pages.txt again from a checkout of Where Lives Stand (decision 55): the ISO-3 codes of
every place in its src/data/countries.json that is not a dependency, the places it writes a page for.

    python3 scripts/lives_pages.py ../wherelivesstand
"""

import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data_static" / "lives_pages.txt"


def main(lives: str) -> None:
    places = json.loads((Path(lives) / "src" / "data" / "countries.json").read_text(encoding="utf-8"))
    codes = sorted(code for code, c in places.items() if not c.get("isDependency"))
    head = [line for line in OUT.read_text(encoding="utf-8").splitlines() if line.startswith("#")]
    OUT.write_text("\n".join(head + codes) + "\n", encoding="utf-8")
    print(f"{len(codes)} places written to {OUT}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "../wherelivesstand")
