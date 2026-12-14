# Design rules for the floor and staff screens

These rules come from who uses the screens and where. Change them only on purpose.

## Who and where

A worker from Myanmar, Nepal, Bangladesh or Malaysia, who may read little, stands
in a freezer room, chiller or dispatch bay under strip lights, holds a phone in one
hand and may wear gloves. They have a few seconds per step.

So the screens are **light** (bright ground, near-black ink), **huge** (nothing a
thumb must hit is under 64 px), and the main action sits **at the bottom**, where
the thumb already is.

## Principles

1. **Pictures and colour carry the meaning; words are captions.** Product photos,
   one fixed icon per action, one fixed colour per kind of action.
2. **One job per screen.** One big button. No menus, no forms with many fields.
3. **Scan instead of type.** QR codes on racks; plus and minus instead of keyboards.
4. **Say it out loud.** Each step can play a short recorded line in the worker's
   language (`public/floor/voice/`). No AI needed.
5. **Mistakes are safe.** Wrong PIN shakes and explains; wrong rack says so in red.

## Colours (fixed meanings)

| Token | Hex | Means |
| --- | --- | --- |
| `--take-in` | #1d6b3f | Goods coming in (green) |
| `--move` | #1c56ad | Move or find (blue) |
| `--produce` | #a8510f | Use in production (orange) |
| `--problem` | #a4221b | Something is wrong (red) |
| `--plate` | #f2c230 | Rack label plate, the yellow of real warehouse labels |
| `--ground` / `--surface` | #e9edf0 / #f7f9fa | Background and cards (one cool grey family) |
| `--ink` / `--ink-2` | #14212b / #3d4c58 | Text (never pure black or white) |

Storage badges: Frozen #1c56ad, Chilled #157480, Dry #6b5a2e.

## Type, shape, motion

- One family: Noto Sans (Latin, Myanmar, Bengali, Devanagari self-hosted in
  `public/floor/fonts/`; Chinese uses the phone's own Noto Sans CJK).
  Base 18 px. Quantities 2.2 rem, tabular numerals. Myanmar, Bengali and
  Devanagari get line-height 1.75 because their marks stack.
- Radius: 16 px for tiles and photos, 12 px for buttons, keys and plates.
- Motion: 220 ms entrance, press feedback (scale 0.95 to 0.97), shake on a wrong
  PIN. All of it turns off with "reduce motion".
- Icons: Tabler Icons outline set, stroke 2, from `icons.svg`
  (rebuild with `scripts/build_icon_sprite.py`). No emoji.
- No em dashes in visible text.

## Signature element

The **rack plate**: rack codes (A-1, B-3) are always drawn as the yellow label
with a dark border that hangs on the real rack, so the screen matches what the
worker sees in front of them.

## Screens built (Phase 1)

Language, who are you (photo grid), PIN pad, home, find stock (rack plates +
QR scan), rack contents (photo, cartons + loose packets, storage badge).
Screenshots: `docs/screenshots/`.
