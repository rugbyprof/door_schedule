# Door schedule generator

`door_schedule.py` turns one small YAML file per semester into a printable faculty
door schedule. The page is 10 in × 8 in, landscape:

- **MWF** grid on the left, **TTh** grid on the right
- classes as colored blocks showing course number, title, room and time
- office hours as gold hatched blocks, with an optional badge such as `TBD`
- online classes in an **ONLINE** banner under the MWF grid
- an office-hours card under the TTh grid, with an automatic hours-per-week total

It writes SVG, and also PDF and PNG if CairoSVG is installed.

<!-- ![Example: spring2027.yaml rendered with the navy theme](navy_themed_sched.png) -->

<p align="center">
  <img src="navy_themed_sched.png" alt="Example: spring2027.yaml rendered with the navy theme]" width="600">
</p>

---

## Contents

- [Door schedule generator](#door-schedule-generator)
  - [Contents](#contents)
  - [Quick start](#quick-start)
  - [Setup](#setup)
  - [Writing the YAML file](#writing-the-yaml-file)
    - [A complete, annotated example](#a-complete-annotated-example)
    - [Top-level keys](#top-level-keys)
    - [Keys for each class (`courses:`)](#keys-for-each-class-courses)
    - [Keys for each office-hour slot (`office_hours:`)](#keys-for-each-office-hour-slot-office_hours)
    - [YAML quoting rules](#yaml-quoting-rules)
  - [How days and times are read](#how-days-and-times-are-read)
    - [Days](#days)
    - [Times](#times)
  - [Running the script](#running-the-script)
    - [Where the output goes](#where-the-output-goes)
    - [More examples](#more-examples)
  - [Colors and themes](#colors-and-themes)
    - [How colors are chosen](#how-colors-are-chosen)
    - [Color keys](#color-keys)
    - [The course palette](#the-course-palette)
    - [Setting palettes](#setting-palettes)
    - [The built-in themes](#the-built-in-themes)
    - [Adding your own theme](#adding-your-own-theme)
  - [Layout: what fits where](#layout-what-fits-where)
  - [Starting a new semester](#starting-a-new-semester)
  - [Warnings, errors and fixes](#warnings-errors-and-fixes)
  - [How the code is organized](#how-the-code-is-organized)

---

## Quick start

```bash
source .doorvenv/bin/activate            # if you use the project's venv
python3 door_schedule.py spring2027.yaml
# wrote spring2027.svg
# wrote spring2027.pdf
# wrote spring2027.png
```

Print the PDF at **100% / actual size** on letter paper in landscape. It leaves
half an inch of margin on the left and right, and a quarter inch top and bottom.

---

## Setup

You only do this once.

```bash
cd door_schedule
python3 -m venv .doorvenv
source .doorvenv/bin/activate
pip install -r requirements.txt          # PyYAML, CairoSVG and their dependencies
```

| Package                | Needed for  | Notes                                                                     |
| ---------------------- | ----------- | ------------------------------------------------------------------------- |
| PyYAML                 | everything  | The script stops with an install hint if it's missing.                    |
| CairoSVG               | PDF and PNG | SVG output works without it (`--format svg`).                             |
| Cairo (system library) | CairoSVG    | macOS: `brew install cairo`. Debian/Ubuntu: `sudo apt install libcairo2`. |

Python 3.8 or newer.

**Fonts.** The page asks for **Inter**, then Helvetica Neue, then Arial. Install
[Inter](https://rsms.me/inter/) to get the intended look. Without it, the PDF and
PNG use whichever of the fallbacks your system has.

---

## Writing the YAML file

### A complete, annotated example

```yaml
# ---- who and when ---------------------------------------------------------
term: Spring 2027
name: Dr. Griffin
office: BO 124F
email: someone@example.edu
phone: 940.555.0100

# ---- look -----------------------------------------------------------------
theme: navy                    # msu (default) | navy
colors:                        # optional: override individual theme colors
  accent: "#0066CC"            #   hex colors MUST be quoted (see below)
  courses: ["#840028", "#2F6FB3", "#1E8A6E"]

# ---- classes --------------------------------------------------------------
courses:
  - num: CMPS 1023
    title: The Digital Culture
    online: true               # goes in the ONLINE banner

  - num: CMPS 2143
    title: Object-Oriented Programming
    days: TR
    time: 1230-1350
    room: BO 103

  - num: CMPS 3013
    title: Adv Structures & Algorithms
    days: MW
    start: 3:30pm              # start/end instead of time: also works
    end: 4:50pm
    room: BO 313
    color: "#1E8A6E"           # this class only

  - num: CMPS 4443
    title: "TopPltFrmDev: MobileAppDev"   # quoted because of the ": "
    days: TTh
    time: 11:00am-12:20pm
    room: BO 103

# ---- office hours ---------------------------------------------------------
office_hours:
  - {days: MW,   time: 1:00pm-3:00pm}
  - {days: T/Th, time: 1400-1500, badge: TBD}

# ---- optional extras (defaults shown in comments) ------------------------
# office_hours_room: BO 124F   # default: office
# grid: {start: 8am, end: 5pm, step: 30}
# title: "Custom title"        # default: "<name>'s <term> Schedule and Office Hours"
# subtitle: "Custom subtitle"  # default: "Office: <office> · <email> · <phone>"
# online_note: "Internet course — no scheduled meeting time. Contact me by email or through the course site."
# footer: "Schedule subject to change · Office hours also available by appointment"
```

### Top-level keys

| Key                        | Required?   | What it does                                                                                               |
| -------------------------- | ----------- | ---------------------------------------------------------------------------------------------------------- |
| `name`                     | recommended | Used in the default title. Defaults to `Instructor`.                                                       |
| `term`                     | recommended | Used in the default title, e.g. `Spring 2027`.                                                             |
| `office`, `email`, `phone` | no          | Joined with ` · ` into the subtitle. `office` is also the default office-hours room.                       |
| `theme`                    | no          | `msu` (default) or `navy`. See [Colors and themes](#colors-and-themes).                                    |
| `colors`                   | no          | Overrides individual theme colors.                                                                         |
| `courses`                  | yes         | The list of classes (next table).                                                                          |
| `office_hours`             | no          | The list of office-hour slots (table after that).                                                          |
| `office_hours_room`        | no          | Room shown on the office-hours card. Defaults to `office`.                                                 |
| `grid`                     | no          | `start` and `end`: the first and last row labels (default 8am, 5pm). `step`: minutes per row (default 30). |
| `title`                    | no          | Replaces the generated title.                                                                              |
| `subtitle`                 | no          | Replaces the generated subtitle.                                                                           |
| `online_note`              | no          | The second line of the ONLINE banner.                                                                      |
| `footer`                   | no          | The small line at the bottom of the page.                                                                  |

The default title is `<name>'s <term> Schedule and Office Hours`. If the name ends
in "s" it gets just an apostrophe, so "Dr. Jones" becomes "Dr. Jones’ …".

### Keys for each class (`courses:`)

| Key            | What it does                                                                                                          |
| -------------- | --------------------------------------------------------------------------------------------------------------------- |
| `num`          | Course number, shown in bold, e.g. `CMPS 2143`.                                                                       |
| `title`        | Course title. It is shortened to fit; see [Layout](#layout-what-fits-where).                                          |
| `room`         | Shown in a colored pill at the bottom of the block.                                                                   |
| `days`         | Meeting days, e.g. `MWF`, `TR`, `TTh`.                                                                                |
| `time`         | A time range, e.g. `12:30pm-1:50pm`.                                                                                  |
| `start`, `end` | Use these instead of `time` if you prefer.                                                                            |
| `online`       | `true` puts the class in the ONLINE banner. A class with no `days` goes there too.                                    |
| `color`        | Hex color for this class only, e.g. `"#1E8A6E"`. Without it, the class takes the next color from the theme's palette. |

### Keys for each office-hour slot (`office_hours:`)

| Key                        | What it does                                                                                                       |
| -------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| `days`                     | Same formats as for classes.                                                                                       |
| `time`, or `start` + `end` | Same formats as for classes.                                                                                       |
| `badge`                    | A short word shown in a pill in the block's corner, e.g. `TBD` while times are undecided. It is shown in capitals. |

### YAML quoting rules

- **Quote every hex color:** `color: "#840028"`. In YAML an unquoted `#` starts a
  comment, so `color: #840028` means "no color". Inside `{ ... }` it is worse: the
  comment also hides the closing brace, and the file won't load.
- **Quote titles that contain `": "`**, such as `"TopPltFrmDev: MobileAppDev"`.
- **Times don't need quotes.** Plain YAML would turn `12:30` into 750 and `0800`
  into 800. The script's loader keeps them as you wrote them.

---

## How days and times are read

### Days

Day names are reduced to letters: **M** T **W** R F, where R is Thursday.

| You write                      | Becomes                                |
| ------------------------------ | -------------------------------------- |
| `MWF`                          | MWF                                    |
| `MW`, `Mon, Wed`               | MW                                     |
| `TR`, `TTh`, `T/Th`, `Tue/Thu` | TR                                     |
| `Thursday`                     | R                                      |
| `MTWRF`                        | every weekday, drawn across both grids |

Case, spaces, commas and slashes don't matter. Only weekdays are supported; any
other letter (for Saturday, say) is dropped with a warning.

### Times

| You write         | Read as           | Why                                                                     |
| ----------------- | ----------------- | ----------------------------------------------------------------------- |
| `12:30pm-1:50pm`  | 12:30pm–1:50pm    | explicit                                                                |
| `1230-1350`       | 12:30pm–1:50pm    | 3–4 bare digits are 24-hour time                                        |
| `0800-0850`       | 8:00am–8:50am     | 24-hour                                                                 |
| `1:00-3:00pm`     | 1:00pm–3:00pm     | the start borrows the end's "pm"                                        |
| `10:00am-12:00pm` | 10:00am–12:00pm   | explicit                                                                |
| `11:00-12:20`     | 11:00am–12:20pm   | bare times: 8:00–11:59 are am, 12:00–7:59 are pm                        |
| `11:00-1:15`      | 11:00am–1:15pm    | same rule                                                               |
| `9-10:15`         | 9:00am–10:15am    | hours without minutes are fine                                          |
| `2 to 3pm`        | 2:00pm–3:00pm     | `-`, `–`, `—` and `to` all work as separators                           |
| **`100-215`**     | **1:00am–2:15am** | ⚠ 3–4 bare digits are always 24-hour. Write `1:00-2:15` or `1300-1415`. |

In short:

- Writing `am`/`pm`, or using 24-hour digits, is never ambiguous.
- Bare `h:mm` times follow the school-day rule: 8:00–11:59 are morning, 12:00–7:59
  are afternoon. A class at 7:30am therefore needs the `am`.
- The script warns you if a class lands outside the grid. That warning usually
  means a time was misread.

---

## Running the script

```bash
python3 door_schedule.py SEMESTER.yaml [options]
```

| Option                | What it does                                                                            | Default                                   |
| --------------------- | --------------------------------------------------------------------------------------- | ----------------------------------------- |
| `-o`, `--output PATH` | An output file, where the extension picks the format, or a base name with no extension. | next to the YAML, with the same base name |
| `--format FMT`        | `svg`, `pdf`, `png` or `all`                                                            | from `-o`'s extension, else `all`         |
| `--theme NAME`        | `msu` or `navy`. Overrides `theme:` in the YAML.                                        | `msu`                                     |
| `--color KEY=VALUE`   | Overrides one theme color. Repeat it for more. Overrides `colors:` in the YAML.         | none                                      |
| `--start TIME`        | First grid row. Overrides `grid.start`.                                                 | `8am`                                     |
| `--end TIME`          | Last grid row. Overrides `grid.end`.                                                    | `5pm`                                     |
| `-h`, `--help`        | Lists the options.                                                                      |                                           |

### Where the output goes

| Command                            | Writes                                                                   |
| ---------------------------------- | ------------------------------------------------------------------------ |
| `door_schedule.py spring2027.yaml` | `spring2027.svg`, `.pdf` and `.png` next to the YAML                     |
| `… -o door.pdf`                    | only `door.pdf`                                                          |
| `… -o out/door`                    | `out/door.svg`, `.pdf` and `.png` (the `out/` folder must already exist) |
| `… --format svg`                   | only `spring2027.svg`; CairoSVG not needed                               |
| `… -o door.pdf --format png`       | `door.png`, because `--format` beats the extension                       |

Existing files are overwritten without asking. The PNG is 2000 × 1600 pixels,
which is 200 dpi at 10 × 8 in.

### More examples

```bash
# try a different theme without editing the YAML
python3 door_schedule.py spring2027.yaml --theme msu --format png

# an evening class: extend the grid
python3 door_schedule.py fall2027.yaml --start 8am --end 8pm

# preview a color change before saving it in the YAML
python3 door_schedule.py spring2027.yaml --color head=#1B3A57 --color accent=#E07A1F -o test.png
```

---

## Colors and themes

### How colors are chosen

Colors are applied in three layers. Each layer changes only the keys it names:

```
1. theme        THEMES["msu"] or THEMES["navy"]   (theme: in YAML, or --theme)
2. YAML         colors: { key: value, ... }
3. command line --color key=value  (repeatable)
```

So with `theme: navy`, `colors: {accent: "#0066CC"}` and `--color accent=#FF0000`,
you get the navy theme with a red accent.

### Color keys

| Key          | What it colors                                               | Format |
| ------------ | ------------------------------------------------------------ | ------ |
| `head`       | top stripe of the page, MWF/TTh pills, day header bars       | any    |
| `accent`     | short bar under the subtitle                                 | any    |
| `title`      | title text                                                   | any    |
| `head_muted` | the "Time" label in the header bars                          | any    |
| `ink`        | main text: on-the-hour labels, class titles                  | any    |
| `muted`      | subtitle, half-hour labels, am/pm, class times, online note  | any    |
| `line`       | grid lines                                                   | any    |
| `zebra`      | shading behind on-the-hour rows                              | any    |
| `frame`      | border around each grid                                      | any    |
| `footer`     | footer text                                                  | any    |
| `courses`    | **list**: the palette for classes without their own `color:` | hex    |
| `online`     | default color of the ONLINE banner                           | hex    |
| `oh_stroke`  | dashed border of office-hour blocks and the card             | any    |
| `oh_text`    | office-hour text                                             | any    |
| `oh_bg`      | background of the office-hour hatching                       | any    |
| `oh_hatch`   | stripes of the office-hour hatching                          | any    |
| `badge`      | pill behind an office-hour badge                             | any    |

- **"any"** means any SVG color: `"#2F3B52"`, `"#234"`, `navy`, `rgb(47,59,82)`.
- **"hex"** means `#RGB` or `#RRGGBB`. Class colors must be hex because the script
  works out lighter and darker shades from them:
  - the block's background is the color lightened 86%
  - the course number is the color darkened 25%
  - the side bar and room pill use the color itself

  The same applies to a class's own `color:`.

### The course palette

Classes without a `color:` take palette colors in order, top to bottom of your
`courses:` list. Online classes are skipped. If there are more classes than
colors, the palette starts over. To give a class a particular color, set
`color:` on it, or reorder the palette.

### Setting palettes

In the YAML, as a list:

```yaml
colors:
  courses: ["#840028", "#2F6FB3", "#1E8A6E", "#9C6B00"]
```

On the command line, comma-separated:

```bash
--color courses=#840028,#2F6FB3,#1E8A6E
```

In zsh and bash, `--color accent=#0066CC` works without quotes because the `#` is
not at the start of a word. Quoting it anyway, as `'accent=#0066CC'`, is harmless.

### The built-in themes

|                | `msu` (default)                       | `navy`                                 |
| -------------- | ------------------------------------- | -------------------------------------- |
| Header / title | MSU maroon `#840028`                  | slate `#2F3B52`                        |
| Accent         | MSU gold `#EAAC00`                    | orange `#D2691E`                       |
| Class palette  | maroon, rose, charcoal, bronze, slate | blue, green, orange, raspberry, violet |
| Online         | gray                                  | purple                                 |

### Adding your own theme

Themes that you switch between often belong in the script. Copy an entry in the
`THEMES` dictionary near the top of `door_schedule.py`, give it a new name and edit
the values:

```python
THEMES = {
    "msu":  {...},
    "navy": {...},
    "forest": {
        "head": "#1F3D2B",
        "accent": "#C9A227",
        ...                     # every key from the table above
    },
}
```

`--theme forest` and `theme: forest` then work straight away; the `--theme`
choices come from the dictionary. Include every key. A missing key stops the
script with a `KeyError` while drawing.

---

## Layout: what fits where

The page is drawn on a 1000 × 800 grid, where one unit is 0.01 in.

**Row height** is `min(34, 551 / number_of_rows)` units. The default 8am–5pm grid
at 30-minute steps has 19 rows of 0.29 in each. A longer day, or `step: 15`,
gives thinner rows and so less room inside each class block.

**Text inside a class block** depends on the block's height:

| Block height (default grid) | Shows                                      |
| --------------------------- | ------------------------------------------ |
| 75–80 min (TTh-style)       | number, up to 2 lines of title, room, time |
| roughly 55–70 min           | number, 1 line of title, room, time        |
| 50 min (MWF-style)          | number, room, time (no title)              |

Titles wrap at about 22 characters per line. A title too long for the space is cut
off with "…". Short titles like "Adv Structures & Algorithms" look best.

**Other things to know:**

- Office hours are drawn *under* classes. Overlapping entries aren't detected:
  two classes at the same time draw on top of each other.
- The **ONLINE banner** takes the first online class's color. Several online
  classes share one line in smaller text, so keep their titles short.
- The **office-hours card** adds up all slots, so MW 1–3 plus TTh 2–3 makes
  "6 hrs/week". It lists every slot, plus `office_hours_room`. Very long lists
  switch to smaller text.
- A class may end up to 30 minutes past the last row label without a warning,
  because the last row is drawn as a full row.

---

## Starting a new semester

1. Copy last semester's file: `cp spring2027.yaml fall2027.yaml`
2. Change `term`, the `courses` list and `office_hours`.
3. Run `python3 door_schedule.py fall2027.yaml --format png` and look at the PNG.
4. Fix anything that looks wrong: a misread time, a title cut off too early, a
   color you don't like.
5. Run again without `--format` to get all three files, then print the PDF at
   actual size.

If office hours aren't settled yet, add `badge: TBD` to those slots and print
anyway.

---

## Warnings, errors and fixes

Warnings start with `warning:` and are printed to the terminal. The page is still
written. Errors stop the run.

| Message                                                   | Meaning                                                                                                              | Fix                                                                                                          |
| --------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ |
| `warning: CMPS 2143 falls outside the 8:00am-5:00pm grid` | A class or office hour starts before the grid or ends well after it.                                                 | Usually a misread time (see the `100-215` trap). Otherwise widen the grid with `--start`/`--end` or `grid:`. |
| `warning: ignoring day 'S' in 'MWS'`                      | A letter that isn't a weekday.                                                                                       | Use only M T W R F (or day names).                                                                           |
| `warning: YAML colors: unknown colour key 'acent'`        | A typo in a color key. The message lists the valid keys.                                                             | Fix the spelling.                                                                                            |
| `warning: … is empty (quote hex colours in YAML …)`       | `key: #abc` without quotes became an empty value.                                                                    | Write `key: "#abc"`.                                                                                         |
| `warning: … must be a hex colour …`                       | `courses`, `online` or a class's `color:` isn't `#RGB`/`#RRGGBB`.                                                    | Use a hex value. Named colors only work for the other keys.                                                  |
| `ValueError: can't read time '…'`                         | A time the parser doesn't understand.                                                                                | Use one of the formats in the time table.                                                                    |
| `ValueError: start is not before end in …`                | The range runs backwards once am/pm is worked out.                                                                   | Add `am`/`pm` explicitly.                                                                                    |
| `unknown theme 'maroon'; choose from msu, navy`           | `theme:` names a theme that doesn't exist.                                                                           | Fix the name, or [add the theme](#adding-your-own-theme).                                                    |
| `PDF/PNG need cairosvg …`                                 | CairoSVG isn't installed.                                                                                            | `pip install -r requirements.txt`, or use `--format svg`.                                                    |
| `OSError: no library called "cairo…" was found`           | CairoSVG is installed but the Cairo library isn't.                                                                   | macOS: `brew install cairo`.                                                                                 |
| `yaml.parser.ParserError` or `yaml.scanner.ScannerError`  | The YAML itself is malformed: often an unquoted `#` inside `{ … }`, an unquoted `: ` in a title, or bad indentation. | Check the line it names. Quote colors and titles.                                                            |

---

## How the code is organized

Everything is in one file, `door_schedule.py`, in four sections. The comment block
at the top of the file is a condensed version of this README.

| Section     | Contents                                                                                                                                                                                                                                          |
| ----------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **THEMES**  | The `THEMES` dictionary: one dict of color keys per theme.                                                                                                                                                                                        |
| **PARSING** | `parse_days`, `parse_time`, `parse_range`. `_Loader`, a YAML SafeLoader that keeps `12:30` and `0800` as text. `hex6`, `apply_colors` and `parse_color_args` for color overrides. `load()`, which turns the YAML and options into one plain dict. |
| **DRAWING** | `render(d)` builds the SVG as a string: header, two grids, office-hour blocks, class blocks, bottom cards, footer. Layout constants (`W`, `H`, `GROUPS`, `GRID_TOP`, …) sit just above it. `tint`/`shade` lighten and darken hex colors.          |
| **CLI**     | `main()` parses arguments, calls `load()` and `render()`, writes the SVG, and converts it to PDF/PNG with CairoSVG.                                                                                                                               |

The data flow is `YAML → load() → dict → render() → SVG string → (cairosvg) → PDF/PNG`.
To change the look, edit `render()`. To accept new YAML keys, read them in `load()`
and add them to the dict it returns.
