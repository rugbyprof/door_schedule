#!/usr/bin/env python3
"""
===============================================================================
 door_schedule.py -- faculty door schedule generator
===============================================================================

 Turns one small YAML file per semester into a printable 10in x 8in (landscape)
 door schedule: MWF grid on the left, TTh grid on the right, classes as coloured
 blocks, office hours as gold hatched blocks, online classes in a banner, and an
 office-hours card with an automatic hours-per-week total.

 See README.md for the full guide with examples and troubleshooting.

-------------------------------------------------------------------------------
 SETUP (once)
-------------------------------------------------------------------------------
   python3 -m venv .doorvenv && source .doorvenv/bin/activate
   pip install -r requirements.txt       # PyYAML + CairoSVG
   brew install cairo                    # macOS only; CairoSVG needs it

 PyYAML is required. CairoSVG is only needed for PDF and PNG output. Without
 it, --format svg still works. Python 3.8+.

-------------------------------------------------------------------------------
 USAGE
-------------------------------------------------------------------------------
   python3 door_schedule.py spring2027.yaml              # .svg + .pdf + .png
   python3 door_schedule.py spring2027.yaml -o door.pdf  # one file; format from extension
   python3 door_schedule.py spring2027.yaml -o out/door  # base name -> all three formats
   python3 door_schedule.py spring2027.yaml --format svg
   python3 door_schedule.py spring2027.yaml --theme navy --start 7:30am --end 6pm
   python3 door_schedule.py spring2027.yaml --color accent=#0066CC --color head=#222222

   -o, --output PATH     output file, or a base name with no extension.
                         Default: next to the YAML, same base name.
   --format FMT          svg | pdf | png | all. Default: -o's extension, else all.
   --theme NAME          msu | navy. Beats theme: in the YAML. Default msu.
   --color KEY=VALUE     override one theme colour; repeatable. Beats colors: in
                         the YAML. For the course palette: courses=#AAA,#BBB,...
   --start / --end TIME  first / last grid row. Beats grid: in the YAML.
                         Default 8am / 5pm.

 Warnings (unknown keys, bad colours, classes outside the grid) go to stderr;
 the page is still written. An unreadable time stops the run with a ValueError
 that quotes the bad value.

-------------------------------------------------------------------------------
 YAML KEYS  (only name, term and courses are really needed)
-------------------------------------------------------------------------------
   name, term          used in the default title: "<name>'s <term> Schedule
                       and Office Hours" (just an apostrophe if name ends in s)
   office, email,      joined with dots into the subtitle line
   phone
   theme               msu | navy
   colors              per-key colour overrides (see COLOURS below)
   courses             list of classes, each with:
                         num, title, room      (all text, all optional)
                         days, time            e.g. TR, 12:30pm-1:50pm
                         start, end            instead of time
                         online: true          -> ONLINE banner (so does no days)
                         color: "#RRGGBB"      this class only
   office_hours        list of {days, time} (or start/end), optional badge: TBD
   office_hours_room   shown on the office-hours card (default: office)
   grid                {start: 8am, end: 5pm, step: 30}; step = minutes per row
   title, subtitle     replace the generated title / subtitle
   online_note         second line of the ONLINE banner
   footer              small line at the bottom of the page

-------------------------------------------------------------------------------
 HOW DAYS AND TIMES ARE READ
-------------------------------------------------------------------------------
   Days   MWF  MW  TR  TTh  T/Th  Tue/Thu  "Mon, Wed"  Thursday ... -> M T W R F
          Weekdays only; other letters are ignored with a warning.
   Times  12:30pm-1:50pm   1230-1350   1:00-3:00pm   2 to 3pm   11:00-12:20
          * 3-4 bare digits are 24-hour: 0800, 1530. So "100-215" means 1:00am!
          * A bare h:mm from 12:00 to 7:59 is pm; 8:00 to 11:59 is am.
          * "1:00-3:00pm": the start borrows the end's am/pm if that makes sense.
   YAML   Times need no quotes (the loader keeps 12:30 and 0800 as text).
          Quote titles that contain ": " and every hex colour ("#840028"),
          because YAML treats an unquoted # as the start of a comment.

-------------------------------------------------------------------------------
 COLOURS
-------------------------------------------------------------------------------
 Layering: the theme dict in THEMES, then YAML colors:, then --color flags.
 Each layer replaces only the keys it names.

   head        top stripe, MWF/TTh pills, day header bars
   accent      short bar under the subtitle
   title       title text
   head_muted  "Time" label in the header bars
   ink         main text: hour labels, class titles
   muted       subtitle, half-hour labels, am/pm, class times, online note
   line        grid lines           zebra   shading of on-the-hour rows
   frame       border of each grid  footer  footer text
   courses     palette (list) for classes with no color:, used in order, repeats
   online      default colour of the ONLINE banner
   oh_stroke   dashed border of office-hour blocks and card
   oh_text     office-hour text
   oh_bg       office-hour hatch background
   oh_hatch    office-hour hatch stripes
   badge       pill behind an office-hour badge (e.g. TBD)

 courses, online and per-class color: must be hex (#RGB or #RRGGBB), because
 lighter/darker shades are computed from them: block fill = 86% tint, class
 number = 25% shade. Every other key takes any SVG colour (navy, rgb(...), ...).
 To add a theme, copy one of the THEMES entries under a new name; --theme
 picks it up automatically.

-------------------------------------------------------------------------------
 LAYOUT NOTES
-------------------------------------------------------------------------------
 * 1 SVG unit = 0.01 in (viewBox 1000 x 800). PNG is rendered 2000 px wide.
 * Row height = min(34, 551 / number_of_rows), so longer days mean thinner rows.
 * Class block text: number + room + time always; title gets 2 lines on tall
   blocks (75-80 min at the default grid), 1 on medium, none on 50-minute
   blocks; long titles are cut with an ellipsis.
 * Office hours are drawn under classes. Overlaps are not detected.
 * The ONLINE banner takes the first online class's colour. Several online
   classes share one line, so keep titles short.
 * Fonts: Inter if installed, else Helvetica Neue / Arial.

-------------------------------------------------------------------------------
 CODE MAP
-------------------------------------------------------------------------------
   THEMES                      colour themes (dicts keyed as in COLOURS)
   PARSING   parse_days, parse_time, parse_range, _Loader (YAML w/o sexagesimal)
             hex6, apply_colors, parse_color_args, load -> plain dict for render
   DRAWING   render(d) -> SVG string; layout constants W, H, GROUPS, GRID_*
   CLI       main(): argparse, writes SVG, converts to PDF/PNG with cairosvg
===============================================================================
"""

import argparse
import itertools
import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape

try:
    import yaml
except ImportError:
    sys.exit("PyYAML is missing:  pip install pyyaml")

# ---------------------------------------------------------------- THEMES
THEMES = {
    # MSU Texas palette (msutexas.edu web graphic standards)
    "msu": {
        "head": "#840028",
        "accent": "#EAAC00",
        "title": "#840028",
        "head_muted": "#F3C9D3",
        "ink": "#333333",
        "muted": "#737373",
        "line": "#E2DDDE",
        "zebra": "#FAF6F4",
        "frame": "#CBBFC2",
        "footer": "#9CA3AF",
        "courses": ["#840028", "#B4466A", "#4A4A4A", "#9C6B00", "#5E6B7A"],
        "online": "#737373",
        "oh_stroke": "#EAAC00",
        "oh_text": "#7A5600",
        "oh_bg": "#FFF7E0",
        "oh_hatch": "#F7DC8F",
        "badge": "#840028",
    },
    # the original v1 look
    "navy": {
        "head": "#2F3B52",
        "accent": "#D2691E",
        "title": "#2F3B52",
        "head_muted": "#C9D2E3",
        "ink": "#1F2430",
        "muted": "#6B7280",
        "line": "#D9DEE7",
        "zebra": "#F6F8FB",
        "frame": "#B8C0CE",
        "footer": "#9AA3B2",
        "courses": ["#2F6FB3", "#1E8A6E", "#D2691E", "#B03A5B", "#6B5B95"],
        "online": "#7C5CBF",
        "oh_stroke": "#D9A520",
        "oh_text": "#8A6100",
        "oh_bg": "#FFF8E6",
        "oh_hatch": "#F2D58A",
        "badge": "#D9A520",
    },
}

# ---------------------------------------------------------------- PARSING
DAY_WORDS = [  # longest first, so THURSDAY beats THU beats TH
    ("WEDNESDAY", "W"),
    ("THURSDAY", "R"),
    ("TUESDAY", "T"),
    ("MONDAY", "M"),
    ("FRIDAY", "F"),
    ("THURS", "R"),
    ("TUES", "T"),
    ("THU", "R"),
    ("TUE", "T"),
    ("MON", "M"),
    ("WED", "W"),
    ("FRI", "F"),
    ("TH", "R"),
    ("TU", "T"),
]


def parse_days(raw):
    """'TR', 'TTh', 'T/Th', 'Tue/Thu', 'MWF', 'M W' -> 'TR' / 'MWF' etc."""
    if not raw:
        return ""
    s = re.sub(r"[^A-Z]", "", str(raw).upper())
    for word, code in DAY_WORDS:
        s = s.replace(word, code)
    out = ""
    for ch in s:
        if ch not in "MTWRF":
            print(f"warning: ignoring day '{ch}' in {raw!r}", file=sys.stderr)
        elif ch not in out:
            out += ch
    return "".join(d for d in "MTWRF" if d in out)


TIME_RE = re.compile(r"^\s*(\d{1,2})(?::?(\d{2}))?\s*([ap])?\.?m?\.?\s*$", re.I)


def _parse_one(tok):
    """Return (minutes, suffix). Suffix is '24h', 'a', 'p' or None."""
    tok = str(tok).strip()
    if re.fullmatch(r"\d{3,4}", tok):  # military: 800, 0800, 1530
        return int(tok[:-2]) * 60 + int(tok[-2:]), "24h"
    m = TIME_RE.match(tok)
    if not m:
        raise ValueError(f"can't read time {tok!r}")
    h, mm = int(m.group(1)), int(m.group(2) or 0)
    ap = (m.group(3) or "").lower() or None
    return h * 60 + mm, ap


def _apply(mins, ap):
    h, mm = divmod(mins, 60)
    if ap == "p" and h < 12:
        h += 12
    if ap == "a" and h == 12:
        h = 0
    return h * 60 + mm


def parse_time(tok, default_ap=None):
    """Accepts 1230, 0800, 12:30pm, 8am, '1:00 pm'. Bare 12:00-7:59 reads as pm, 8:00-11:59 as am."""
    mins, ap = _parse_one(tok)
    if ap == "24h":
        return mins
    if ap is None:
        if default_ap:
            ap = default_ap
        else:
            ap = "p" if 1 <= mins // 60 <= 7 or mins // 60 == 12 else "a"
    return _apply(mins, ap)


def parse_range(item):
    """Item has 'time: 12:30pm-1:50pm' (or 1230-1350), or separate start/end keys."""
    if "time" in item:
        parts = re.split(r"\s*(?:-|\u2013|\u2014|\bto\b)\s*", str(item["time"]).strip())
        if len(parts) != 2:
            raise ValueError(f"can't read time range {item['time']!r}")
        a, b = parts
    else:
        a, b = item["start"], item["end"]
    _, end_ap = _parse_one(b)
    end = parse_time(b)
    # '1:00-3:00pm': start borrows the end's suffix unless that puts it after the end
    start = parse_time(a, default_ap=end_ap if end_ap in ("a", "p") else None)
    if start >= end and end_ap == "p":
        start = parse_time(a, default_ap="a")
    if start >= end and end_ap is None and end < 12 * 60:  # bare '11:00-1:15'
        end += 12 * 60
    if start >= end:
        raise ValueError(f"start is not before end in {item}")
    return start, end


def fmt12(m):
    h, mm = divmod(m, 60)
    return f"{(h - 1) % 12 + 1}:{mm:02d}{'am' if h < 12 else 'pm'}"


def days_label(days):
    return {"TR": "TTh", "MTWRF": "M\u2013F"}.get(days, days)


class _Loader(yaml.SafeLoader):
    """SafeLoader without base-60/octal ints: 12:30 stays "12:30" (not 750), 0800 stays "0800"."""


_Loader.yaml_implicit_resolvers = {
    k: [(tag, rx) for tag, rx in v if tag != "tag:yaml.org,2002:int"]
    for k, v in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
_Loader.add_implicit_resolver(
    "tag:yaml.org,2002:int",
    re.compile(r"^(?:0|[-+]?[1-9][0-9]*)$"),
    list("-+0123456789"),
)


def hex6(val):
    """'#abc' or '#AABBCC' -> '#AABBCC'; anything else -> None.

    Course and online colours must be hex because the script derives lighter and
    darker shades from them (see tint/shade). Other theme keys take any SVG colour.
    """
    m = re.fullmatch(r"#([0-9A-Fa-f]{3}|[0-9A-Fa-f]{6})", str(val or "").strip())
    if not m:
        return None
    h = m.group(1)
    return "#" + (h if len(h) == 6 else "".join(c * 2 for c in h)).upper()


HEX_ONLY = ("courses", "online")  # theme keys that must be hex colours


def apply_colors(theme, overrides, source):
    """Return a copy of theme with overrides (a dict of key -> colour) laid on top."""
    theme = dict(theme)
    for key, val in (overrides or {}).items():
        if key not in theme:
            print(
                f"warning: {source}: unknown colour key {key!r} "
                f"(known: {', '.join(sorted(theme))})",
                file=sys.stderr,
            )
            continue
        if key == "courses":
            if isinstance(val, str):
                val = [v.strip() for v in val.split(",")]
            bad = [v for v in (val or []) if not hex6(v)]
            if bad:
                print(
                    f"warning: {source}: 'courses' colours must be hex like \"#840028\"; "
                    f"ignoring {bad}",
                    file=sys.stderr,
                )
            val = [hex6(v) for v in (val or []) if hex6(v)]
            if not val:
                print(
                    f"warning: {source}: 'courses' needs at least one colour", file=sys.stderr
                )
                continue
        elif not val:  # unquoted "#abc" in YAML parses as a comment -> None
            print(
                f"warning: {source}: {key!r} is empty (quote hex colours in YAML: \"#840028\")",
                file=sys.stderr,
            )
            continue
        elif key in HEX_ONLY and not hex6(val):
            print(
                f"warning: {source}: {key!r} must be a hex colour like \"#840028\", got {val!r}",
                file=sys.stderr,
            )
            continue
        else:
            val = hex6(val) if key in HEX_ONLY else str(val)
        theme[key] = val
    return theme


def parse_color_args(pairs):
    """['accent=#06C', 'courses=#a,#b'] -> {'accent': '#06C', 'courses': '#a,#b'}"""
    out = {}
    for p in pairs or []:
        key, sep, val = p.partition("=")
        if not sep or not key.strip() or not val.strip():
            sys.exit(f"--color expects key=value, got {p!r}")
        out[key.strip()] = val.strip()
    return out


def load(path, args):
    cfg = yaml.load(Path(path).read_text(encoding="utf-8"), Loader=_Loader) or {}
    theme_name = args.theme or cfg.get("theme", "msu")
    if theme_name not in THEMES:
        sys.exit(f"unknown theme {theme_name!r}; choose from {', '.join(sorted(THEMES))}")
    theme = THEMES[theme_name]
    theme = apply_colors(theme, cfg.get("colors"), "YAML colors")
    theme = apply_colors(theme, parse_color_args(args.color), "--color")
    name, term = cfg.get("name", "Instructor"), cfg.get("term", "")
    poss = "\u2019" if name.endswith("s") else "\u2019s"
    title = cfg.get("title") or f"{name}{poss} {term} Schedule and Office Hours"
    bits = []
    if cfg.get("office"):
        bits.append(f"Office: {cfg['office']}")
    for k in ("email", "phone"):
        if cfg.get(k):
            bits.append(str(cfg[k]))
    subtitle = cfg.get("subtitle") or "   \u00b7   ".join(bits)

    courses, online, palette = [], [], itertools.cycle(theme["courses"])
    for c in cfg.get("courses", []):
        days = parse_days(c.get("days"))
        entry = {
            "num": str(c.get("num", "")),
            "title": str(c.get("title", "")),
            "room": str(c.get("room", "") or ""),
        }
        color = None
        if "color" in c:
            color = hex6(c.get("color"))
            if not color:
                print(
                    f"warning: {entry['num']}: color must be hex like \"#840028\" "
                    f"(quoted in YAML), got {c.get('color')!r}; using the theme colour",
                    file=sys.stderr,
                )
        if c.get("online") or not days:  # online: true, or no days => internet course
            entry["color"] = color or theme["online"]
            online.append(entry)
            continue
        entry["color"] = color or next(palette)
        entry["days"] = days
        entry["start"], entry["end"] = parse_range(c)
        courses.append(entry)

    oh = []
    for s in cfg.get("office_hours", []):
        a, b = parse_range(s)
        oh.append(
            {
                "days": parse_days(s.get("days")),
                "start": a,
                "end": b,
                "badge": s.get("badge"),
            }
        )

    g = cfg.get("grid", {}) or {}
    start = parse_time(args.start or g.get("start", "8am"))
    end = parse_time(args.end or g.get("end", "5pm"))
    for c in courses + oh:
        if c["start"] < start or c["end"] > end + 30:
            label = c.get("num", "office hours")
            print(
                f"warning: {label} falls outside the {fmt12(start)}-{fmt12(end)} grid",
                file=sys.stderr,
            )
    return {
        "title": title,
        "subtitle": subtitle,
        "theme": theme,
        "courses": courses,
        "online": online,
        "office_hours": oh,
        "oh_room": cfg.get("office_hours_room", cfg.get("office", "")),
        "online_note": cfg.get(
            "online_note",
            "Internet course \u2014 no scheduled meeting time. "
            "Contact me by email or through the course site.",
        ),
        "footer": cfg.get(
            "footer",
            "Schedule subject to change  \u00b7  "
            "Office hours also available by appointment",
        ),
        "start": start,
        "end": end,
        "step": int(g.get("step", 30)),
    }


# ---------------------------------------------------------------- DRAWING
W, H = 1000, 800
MX, TIME_W, DAY_W, GAP = 30, 60, 158, 30
GRID_TOP, HEAD_H, GRID_AREA = 112, 28, 551
FONT = "Inter, 'Helvetica Neue', Arial, sans-serif"
GROUPS = [
    {
        "label": "MWF",
        "days": [("M", "Monday"), ("W", "Wednesday"), ("F", "Friday")],
        "x": MX,
    },
    {
        "label": "TTh",
        "days": [("T", "Tuesday"), ("R", "Thursday")],
        "x": MX + TIME_W + 3 * DAY_W + GAP,
    },
]


def tint(c, amt):
    r, g, b = (int(c[i : i + 2], 16) for i in (1, 3, 5))
    return "#%02X%02X%02X" % tuple(round(v + (255 - v) * amt) for v in (r, g, b))


def shade(c, amt):
    r, g, b = (int(c[i : i + 2], 16) for i in (1, 3, 5))
    return "#%02X%02X%02X" % tuple(round(v * (1 - amt)) for v in (r, g, b))


def wrap(text, max_chars):
    lines, cur = [], ""
    for w in text.split():
        if cur and len(cur) + 1 + len(w) > max_chars:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    return lines + ([cur] if cur else [])


def t(x, y, s, size=11, weight=400, fill="#000", anchor="start", extra=""):
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{weight}" '
        f'fill="{fill}" text-anchor="{anchor}" {extra}>{escape(s)}</text>'
    )


def render(d):
    th = d["theme"]
    ink, muted = th["ink"], th["muted"]
    t0, t1, step = d["start"], d["end"], d["step"]
    n_rows = (t1 - t0) // step + 1  # start ... end inclusive
    row_h = min(34.0, GRID_AREA / n_rows)
    rows_top = GRID_TOP + HEAD_H
    grid_bot = rows_top + n_rows * row_h

    def ty(m):
        return rows_top + (m - t0) / step * row_h

    day_x = {}
    for g in GROUPS:
        for i, (dy, _) in enumerate(g["days"]):
            day_x[dy] = g["x"] + TIME_W + i * DAY_W

    o = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="10in" height="8in" '
        f'viewBox="0 0 {W} {H}" font-family="{FONT}">',
        '<defs><pattern id="hatch" width="8" height="8" patternUnits="userSpaceOnUse" '
        f'patternTransform="rotate(45)"><rect width="8" height="8" fill="{th["oh_bg"]}"/>'
        f'<line x1="0" y1="0" x2="0" y2="8" stroke="{th["oh_hatch"]}" stroke-width="3"/></pattern>'
        '<filter id="sh" x="-5%" y="-5%" width="110%" height="120%">'
        '<feDropShadow dx="0" dy="1" stdDeviation="1.2" flood-opacity="0.18"/></filter></defs>',
        f'<rect width="{W}" height="{H}" fill="#FFFFFF"/>',
        f'<rect x="0" y="0" width="{W}" height="8" fill="{th["head"]}"/>',
        t(
            W / 2,
            52,
            d["title"],
            29,
            800,
            th["title"],
            "middle",
            'font-family="\'Inter Display\', Inter, sans-serif" letter-spacing="-0.3"',
        ),
        t(W / 2, 78, d["subtitle"], 12, 500, muted, "middle"),
        f'<rect x="{W / 2 - 60}" y="88" width="120" height="3" rx="1.5" fill="{th["accent"]}"/>',
    ]

    for g in GROUPS:
        gx, gw = g["x"], TIME_W + len(g["days"]) * DAY_W
        o.append(
            f'<rect x="{gx}" y="{GRID_TOP - 14}" width="36" height="13" rx="6.5" fill="{th["head"]}"/>'
        )
        o.append(
            t(
                gx + 18,
                GRID_TOP - 4.5,
                g["label"],
                9,
                700,
                "#FFFFFF",
                "middle",
                'letter-spacing="0.6"',
            )
        )
        for r in range(n_rows):
            if (t0 + r * step) % 60 == 0:
                o.append(
                    f'<rect x="{gx}" y="{rows_top + r * row_h:.1f}" width="{gw}" '
                    f'height="{row_h:.1f}" fill="{th["zebra"]}"/>'
                )
        for r in range(n_rows + 1):
            y = rows_top + r * row_h
            on_hour = (t0 + r * step) % 60 == 0
            dash = "" if on_hour else ' stroke-dasharray="3 3"'
            o.append(
                f'<line x1="{gx}" y1="{y:.1f}" x2="{gx + gw}" y2="{y:.1f}" stroke="{th["line"]}" '
                f'stroke-width="{0.9 if on_hour else 0.5}"{dash}/>'
            )
        o.append(
            f'<rect x="{gx}" y="{GRID_TOP}" width="{gw}" height="{HEAD_H}" rx="5" fill="{th["head"]}"/>'
        )
        o.append(
            t(
                gx + TIME_W / 2,
                GRID_TOP + 18.5,
                "Time",
                11,
                600,
                th["head_muted"],
                "middle",
            )
        )
        for i, (_, name) in enumerate(g["days"]):
            cx = gx + TIME_W + i * DAY_W
            o.append(
                t(
                    cx + DAY_W / 2,
                    GRID_TOP + 18.5,
                    name,
                    12.5,
                    700,
                    "#FFFFFF",
                    "middle",
                    'letter-spacing="0.3"',
                )
            )
            o.append(
                f'<line x1="{cx}" y1="{rows_top}" x2="{cx}" y2="{grid_bot:.1f}" '
                f'stroke="{th["line"]}" stroke-width="0.9"/>'
            )
        o.append(
            f'<rect x="{gx}" y="{rows_top}" width="{gw}" height="{grid_bot - rows_top:.1f}" '
            f'fill="none" stroke="{th["frame"]}" stroke-width="1"/>'
        )
        for r in range(n_rows):
            m = t0 + r * step
            h12 = (m // 60 - 1) % 12 + 1
            ly = rows_top + r * row_h + row_h / 2 + 4
            if m % 60 == 0:
                o.append(
                    t(
                        gx + TIME_W - 6,
                        ly,
                        "am" if m < 720 else "pm",
                        8,
                        600,
                        muted,
                        "end",
                    )
                )
                o.append(t(gx + TIME_W - 19, ly, f"{h12}:00", 11.5, 700, ink, "end"))
            else:
                o.append(
                    t(
                        gx + TIME_W - 19,
                        ly,
                        f"{h12}:{m % 60:02d}",
                        9.5,
                        400,
                        muted,
                        "end",
                    )
                )

    # office hours (drawn under courses)
    for s in d["office_hours"]:
        y0, y1 = ty(s["start"]), ty(s["end"])
        for dy in s["days"]:
            x = day_x[dy] + 4
            o.append(
                f'<rect x="{x}" y="{y0 + 2:.1f}" width="{DAY_W - 8}" height="{y1 - y0 - 4:.1f}" rx="6" '
                f'fill="url(#hatch)" stroke="{th["oh_stroke"]}" stroke-width="1.2" stroke-dasharray="5 3"/>'
            )
            o.append(t(x + 10, y0 + 19, "Office Hours", 12, 700, th["oh_text"]))
            if s.get("badge"):
                b = str(s["badge"]).upper()
                bw = 7 + 6 * len(b)
                o.append(
                    f'<rect x="{x + DAY_W - 16 - bw}" y="{y0 + 8:.1f}" width="{bw}" height="14" '
                    f'rx="7" fill="{th["badge"]}"/>'
                )
                o.append(
                    t(
                        x + DAY_W - 16 - bw / 2,
                        y0 + 18.5,
                        b,
                        8,
                        800,
                        "#FFFFFF",
                        "middle",
                        'letter-spacing="0.4"',
                    )
                )
            if y1 - y0 >= 40:
                o.append(
                    t(
                        x + 10,
                        y0 + 36,
                        f"{fmt12(s['start'])}\u2013{fmt12(s['end'])}",
                        10,
                        500,
                        th["oh_text"],
                    )
                )

    # courses
    for c in d["courses"]:
        y0, y1 = ty(c["start"]), ty(c["end"])
        col, bg, dark = c["color"], tint(c["color"], 0.86), shade(c["color"], 0.25)
        for dy in c["days"]:
            x, w, h, y = day_x[dy] + 4, DAY_W - 8, y1 - y0 - 3, y0 + 1.5
            o.append(
                f'<g filter="url(#sh)"><rect x="{x}" y="{y:.1f}" width="{w}" height="{h:.1f}" '
                f'rx="6" fill="{bg}"/></g>'
            )
            o.append(
                f'<rect x="{x}" y="{y:.1f}" width="6" height="{h:.1f}" rx="3" fill="{col}"/>'
            )
            o.append(t(x + 13, y + 16, c["num"], 13.5, 800, dark))
            max_lines = 2 if h >= 66 else (1 if h >= 48 else 0)
            lines = wrap(c["title"], 22)
            if len(lines) > max_lines > 0:
                lines = lines[:max_lines]
                lines[-1] = lines[-1].rstrip(" &:,") + "\u2026"
            for i, ln in enumerate(lines[:max_lines]):
                o.append(t(x + 13, y + 30 + i * 12, ln, 10.5, 500, ink))
            py = y + h - 19
            if c["room"]:
                pw = 14 + 6.2 * len(c["room"])
                o.append(
                    f'<rect x="{x + 12}" y="{py:.1f}" width="{pw:.0f}" height="14" rx="7" fill="{col}"/>'
                )
                o.append(
                    t(
                        x + 12 + pw / 2,
                        py + 10.2,
                        c["room"],
                        9,
                        700,
                        "#FFFFFF",
                        "middle",
                    )
                )
            o.append(
                t(
                    x + w - 8,
                    py + 10.2,
                    f"{fmt12(c['start'])}\u2013{fmt12(c['end'])}",
                    9,
                    500,
                    muted,
                    "end",
                )
            )

    # bottom cards: online course(s) left, office-hours summary right
    cy, ch = grid_bot + 14, 52
    if d["online"]:
        x, lw = GROUPS[0]["x"], TIME_W + 3 * DAY_W
        col = d["online"][0]["color"]
        o.append(
            f'<rect x="{x}" y="{cy:.1f}" width="{lw}" height="{ch}" rx="8" fill="{tint(col, 0.88)}" '
            f'stroke="{tint(col, 0.55)}"/>'
        )
        o.append(
            f'<rect x="{x}" y="{cy:.1f}" width="6" height="{ch}" rx="3" fill="{col}"/>'
        )
        o.append(
            f'<rect x="{x + 16}" y="{cy + 12:.1f}" width="58" height="16" rx="8" fill="{col}"/>'
        )
        o.append(
            t(
                x + 45,
                cy + 23.5,
                "ONLINE",
                9.5,
                800,
                "#FFFFFF",
                "middle",
                'letter-spacing="0.8"',
            )
        )
        names = "   \u00b7   ".join(f"{c['num']}  {c['title']}" for c in d["online"])
        o.append(
            t(
                x + 84,
                cy + 25,
                names,
                14 if len(d["online"]) == 1 else 11.5,
                800,
                shade(col, 0.3),
            )
        )
        o.append(t(x + 16, cy + 43, d["online_note"], 10.5, 500, muted))
    if d["office_hours"]:
        x, rw = GROUPS[1]["x"], TIME_W + 2 * DAY_W
        total = (
            sum((s["end"] - s["start"]) * len(s["days"]) for s in d["office_hours"])
            / 60
        )
        hrs = f"{total:g} hr{'' if total == 1 else 's'}/week"
        when = "  +  ".join(
            f"{days_label(s['days'])} {fmt12(s['start'])}\u2013{fmt12(s['end'])}"
            for s in d["office_hours"]
        )
        if d["oh_room"]:
            when += f"  \u00b7  {d['oh_room']}"
        o.append(
            f'<rect x="{x}" y="{cy:.1f}" width="{rw}" height="{ch}" rx="8" fill="url(#hatch)" '
            f'stroke="{th["oh_stroke"]}" stroke-dasharray="5 3"/>'
        )
        o.append(
            t(x + 14, cy + 22, f"Office Hours \u00b7 {hrs}", 14, 800, th["oh_text"])
        )
        o.append(
            t(x + 14, cy + 40, when, 10.5 if len(when) < 62 else 9, 500, th["oh_text"])
        )

    o.append(t(W / 2, H - 12, d["footer"], 9, 500, th["footer"], "middle"))
    o.append("</svg>")
    return "\n".join(o)


# ---------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Make a 10x8in faculty door schedule from a YAML file."
    )
    ap.add_argument("config", help="semester YAML file, e.g. spring2027.yaml")
    ap.add_argument(
        "-o", "--output", help="output file (extension picks the format) or base name"
    )
    ap.add_argument(
        "--format",
        choices=["svg", "pdf", "png", "all"],
        help="default: from -o's extension, else all three",
    )
    ap.add_argument(
        "--theme", choices=sorted(THEMES), help="colour theme (default msu)"
    )
    ap.add_argument(
        "--color",
        action="append",
        metavar="KEY=VALUE",
        help="override one theme colour, repeatable; beats the YAML colors: block. "
        "e.g. --color accent=#0066CC --color courses=#840028,#2F6FB3",
    )
    ap.add_argument("--start", help="first grid row, e.g. 8am or 0800")
    ap.add_argument("--end", help="last grid row, e.g. 5pm or 1700")
    args = ap.parse_args(argv)

    data = load(args.config, args)
    svg = render(data)

    out = Path(args.output) if args.output else Path(args.config).with_suffix("")
    has_ext = out.suffix.lower() in (".svg", ".pdf", ".png")
    fmt = args.format or (out.suffix[1:].lower() if has_ext else "all")
    base = out.with_suffix("") if has_ext else out
    fmts = ["svg", "pdf", "png"] if fmt == "all" else [fmt]

    if "svg" in fmts:
        base.with_suffix(".svg").write_text(svg, encoding="utf-8")
        print("wrote", base.with_suffix(".svg"))
    raster = [f for f in fmts if f != "svg"]
    if raster:
        try:
            import cairosvg
        except ImportError:
            sys.exit(
                "PDF/PNG need cairosvg:  pip install cairosvg  (or use --format svg)"
            )
        for f in raster:
            dst = str(base.with_suffix("." + f))
            if f == "pdf":
                cairosvg.svg2pdf(bytestring=svg.encode(), write_to=dst)
            else:
                cairosvg.svg2png(
                    bytestring=svg.encode(), write_to=dst, output_width=2000
                )
            print("wrote", dst)


if __name__ == "__main__":
    main()
