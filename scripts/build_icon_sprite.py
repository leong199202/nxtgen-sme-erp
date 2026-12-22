"""Rebuild apps/sme_core/sme_core/public/floor/icons.svg from Tabler Icons (MIT).

    npm pack @tabler/icons && tar xzf tabler-icons-*.tgz
    python scripts/build_icon_sprite.py package/icons/outline

To add an icon, add its Tabler name to NAMES and use it in app.js as icon("name").
"""

import re
import sys
from pathlib import Path

NAMES = [
    "language",
    "user",
    "backspace",
    "check",
    "x",
    "map-pin",
    "search",
    "qrcode",
    "scan",
    "camera",
    "arrow-left",
    "logout",
    "package",
    "snowflake",
    "temperature",
    "volume",
    "refresh",
    "alert-triangle",
    "wifi-off",
    "building-warehouse",
    "stack-2",
    "lock",
    "home",
    "photo",
    "box",
    "circle-check",
    # Machines and maintenance (sme_equipment)
    "tool",
    "book",
    "mail",
    "calendar-due",
    "plus",
    "clock",
    "history",
    "settings",
]
OUT = (
    Path(__file__).resolve().parent.parent
    / "apps/sme_core/sme_core/public/floor/icons.svg"
)


def main(src: str) -> None:
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg">',
        "<!-- Tabler Icons (MIT, github.com/tabler/tabler-icons), outline set. Rebuild with scripts/build_icon_sprite.py -->",
    ]
    for name in NAMES:
        svg = (Path(src) / f"{name}.svg").read_text()
        inner = re.search(r"<svg[^>]*>(.*)</svg>", svg, re.S).group(1)
        inner = re.sub(
            r'<path stroke="none" d="M0 0h24v24H0z" fill="none"\s*/>', "", inner
        ).strip()
        parts.append(
            f'<symbol id="i-{name}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round">{inner}</symbol>'
        )
    parts.append("</svg>")
    OUT.write_text("\n".join(parts))
    print(f"Wrote {OUT} with {len(NAMES)} icons")


if __name__ == "__main__":
    main(sys.argv[1])
