# Door schedule generator

Makes a 10 in × 8 in (landscape) faculty door schedule from one YAML file per semester.
MWF on the left, TTh on the right, courses as colored blocks, online courses in a banner,
office hours as gold hatched blocks with an automatic hours-per-week total.

## Setup (once)

```bash
pip3 install pyyaml cairosvg      # cairosvg is only needed for PDF/PNG
# macOS: cairosvg needs the Cairo library ->  brew install cairo
```

## Run

```bash
python3 door_schedule.py spring2027.yaml                  # spring2027.svg + .pdf + .png
python3 door_schedule.py spring2027.yaml -o door.pdf      # just a PDF (format from extension)
python3 door_schedule.py spring2027.yaml --format svg     # just the SVG (no cairosvg needed)
python3 door_schedule.py spring2027.yaml --theme navy     # the original navy/orange look
python3 door_schedule.py spring2027.yaml --start 7:30am --end 6pm   # change the grid hours
```

| Flag | What it does | Default |
|---|---|---|
| `-o / --output` | Output file, or a base name with no extension | next to the YAML |
| `--format` | `svg`, `pdf`, `png` or `all` | from `-o`'s extension, else `all` |
| `--theme` | `msu` or `navy` | `msu` (or `theme:` in the YAML) |
| `--start / --end` | First and last grid rows | 8am / 5pm (or `grid:` in the YAML) |

## New semester

Copy `spring2027.yaml` to e.g. `fall2027.yaml`, change `term`, the courses and office hours, run it.

The parser is forgiving:

- **Days:** `MWF`, `MW`, `TR`, `TTh`, `T/Th`, `Tue/Thu`, `Mon, Wed` ...
- **Times:** `12:30pm-1:50pm`, `1230-1350`, `1:00-3:00pm`, `11:00-12:20`, `2 to 3pm`.
  A bare time from 12:00 to 7:59 is read as pm, and 8:00 to 11:59 as am.
- **Online courses:** `online: true`, or simply leave out `days`.
- **Office-hour slots** can carry `badge: TBD` (or any short word) while times are undecided.
- Optional keys: `title`, `subtitle`, `online_note`, `footer`, `office_hours_room`,
  `grid: {start, end, step}`, and a per-course `color: "#RRGGBB"`.

The script warns if a course or office hour falls outside the grid hours.
Text inside blocks is sized for 75–80 minute classes; 50-minute classes show number, room
and time (the title is dropped to fit), and long titles get an ellipsis.
