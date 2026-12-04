# Cake Topper Templates

Print-ready, personalised cake toppers. The source of truth for every design
lives here, with a full history of every change.

## How to make a topper for an order

Ask Claude: **"Make a heart topper for the name Sophie."**

Claude runs `tools/make_topper.py`, which:

1. Sizes the name to fill the heart. Short, tall names (Jo, Ed, Bob) sit a
   little lower, with their bar, so they stay big instead of shrinking.
2. Joins loose **i** / **j** dots to their letter with a small bridge, so
   nothing falls off the finished topper.
3. Checks the topper is **one solid piece** and measures its **weakest link**,
   the narrowest point where a piece could snap off.
4. Saves to `orders/<Name>/`:
   - `<Name>_Heart_Topper_FACE_DOWN.stl`: ready for Flashforge
   - `<Name>_preview.png`: what the customer sees (reads the right way round)
   - `report.txt`: size, checks, filament weight and cost

You download the STL from GitHub (open the file, then the download button) and
slice it.

### Printing rule: do not flip it
STLs print **public face DOWN** and are already mirrored. The lettering reads
backwards in the slicer's top view. That is correct. **Do not mirror or flip
in Flashforge.**

### What the status line means
| Status | Meaning | What to do |
|---|---|---|
| **OK** | Weakest link is at least as strong as the reference designs | Print and sell |
| **CAUTION** | Thinner than the reference designs, still above 1.2 mm | Test-print once before selling that name |
| **REFUSED** | Below 1.2 mm (very long names, e.g. Grandad, Christopher) | Offer a shorter form, or ask Claude for a wider design |
| **FAIL** | Not one solid piece | Never print. Tell Claude |

## Designs

| Design | Template | Reference STLs | Status |
|---|---|---|---|
| Heart + single name (Lobster font) | `templates/heart-single-name/` | Nana, Marge | **Not yet test-printed.** Design approved on screen |
| Jane & Jamie wedding topper | not yet added | not yet uploaded | Printed, no weak points |

### Before selling the heart design
- **Print Marge first.** It is the weaker of the two references (weakest link
  1.53 mm, in the lettering), and the OK/CAUTION threshold is set from it. If
  Marge prints clean, every name marked OK is at least that strong.
- **Check the small heart at the bottom.** On every heart topper it joins the
  outline through a neck about **1.7 mm** wide. Flex it gently after printing.
  If it feels weak, ask Claude to deepen that join. It is a one-number change.

## Folders
```
templates/   OpenSCAD templates (one folder per design)
reference/   Approved reference STLs. The template must reproduce these exactly
tools/       make_topper.py, the order generator and checker
fonts/       Lobster (SIL Open Font Licence: free for commercial use)
orders/      One folder per generated order
```

## Running it yourself (optional)
Needs [OpenSCAD](https://openscad.org), Python 3 and the Lobster font installed
from `fonts/`.
```
pip install -r tools/requirements.txt
python3 tools/make_topper.py "Sophie"
```
