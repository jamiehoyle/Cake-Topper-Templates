# Notes for Claude

Owner sells personalised cake toppers (Etsy, pre-launch). Non-technical: do the
git work for them, explain in plain English, and give exact click paths in the
GitHub website when they must act.

## Making an order
- Install deps if missing: `apt-get install -y openscad`, `pip install -r tools/requirements.txt`,
  and install `fonts/Lobster-Regular.ttf` into `~/.fonts` then `fc-cache -f`.
- `python3 tools/make_topper.py "<Name>"` writes `orders/<Name>/`. Look at the preview
  PNG before reporting back. Report the Status line honestly (OK / CAUTION / REFUSED / FAIL).
- Never hand over a part that is not one solid piece.

## Invariants: check after ANY template change
- Rendering NAME="Nana" and NAME="Marge" with default parameters must reproduce
  `reference/heart-single-name/*.stl` exactly (same volume and bounds). If a deliberate
  design change breaks this, regenerate the references and say so in the commit.
- STLs are mirrored for public-face-down printing. Never add a second mirror. Tell the
  owner not to flip in the slicer.
- Stake position must not depend on the name position (STAKE_TOP is fixed on purpose).

## Status of designs
- Heart single-name: Nana and Marge approved on screen, NOT test-printed yet.
  Known narrowest frame point: small bottom heart joins rim through a ~1.7 mm neck.
- Jane & Jamie wedding topper: printed fine, no weak points. STL not in repo yet.

## Owner's numbers
- Filament cost: GBP 14/kg.
- Printer: Flashforge AD5X. Quality preset: 0.12 mm layers, 0.20 first layer, 4 walls,
  6 top/6 bottom, 30% gyroid. Production preset: 0.16 mm layers, 0.20 first layer, 4 walls,
  5/5 top/bottom, 20% gyroid. Arachne on, supports off, ironing off.
