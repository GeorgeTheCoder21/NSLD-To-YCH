# NSLD → YCH Converter

Converts Next SEKAI level data (`.nsld`, gzip-compressed or plain JSON) into Yume chart files (`.ych`).

Two versions with the same conversion logic:

- **`nsld_to_ych.html`**: open in a browser, drop in files, download the results. Runs entirely locally; nothing is uploaded.
  https://georgethecoder21.github.io/NSLD-To-YCH/
- **`nsld_to_ych.py`**: command-line version. Needs only Python 3, no extra packages.

## NOTE:

- **Only convert charts you made yourself.** Do **NOT** use this tool to convert someone else's chart in order to re-upload it as your own, or to share it without the creator's permission.
- **Do not use this tool to convert official charts from Project Sekai.**
- **Only divisions up to 16 are supported.** Finer divisions may not convert accurately.
- **The editor does not support any features of Dynamic Stages.** Anything relying on them will cause the conversion to break.
- **This project was coded with MILD help from Claude due to my lack of knowledge of Python.** If you don't like that, don't use this tool. No one is forcing you.

## Usage

### Web page

1. Open `nsld_to_ych.html` in a modern browser (it uses the built-in gzip decompression, so use a recent Chrome, Edge, Firefox or Safari).
2. Drop one or more `.nsld` files onto the page.
3. Optionally fill in title, artist, designer, audio file name and audio offset, or load an existing `.ych` as a template to copy its audio settings.
4. Click **Download** on each result (or **Download all**).

### Command line

```
python nsld_to_ych.py song.nsld [more files...] [options]
```

| Option | Meaning |
| --- | --- |
| `-o, --outdir DIR` | Where to write the `.ych` files (default: current folder) |
| `--title`, `--artist`, `--designer` | Chart info (title defaults to the file name) |
| `--audio FILE` | Audio file name to store in the chart |
| `--audio-offset N` | Audio offset to store in the chart |
| `--template FILE.ych` | Copy audio settings and defaults from an existing chart |
| `--no-timescales` | Don't convert time scale (speed) changes |
| `--mirror` | Mirror lanes left ↔ right |

Example:

```
python nsld_to_ych.py song.nsld --template mychart.ych --designer "Your Name" -o out/
```

## What gets converted

- Tap, flick, trace and trace-flick notes (normal and critical)
- Holds, including flick and trace ends, and holds that start or end with no note
- Hold and guide easing (linear / ease in / ease out)
- Visible slide ticks that sit on a hold's path
- Guides (yellow guides become critical, other colors become normal)
- Tempo changes and time scale changes

## Known limitations

- Positions are rounded to whole lanes.
- Slide ticks that sit beside a hold rather than on its path are not converted.
- Guide fade/transparency is not converted.
- The `.ych` format isn't publicly documented. This converter was built by studying sample charts, so a few details are best guesses (for example, which source easing value means "in" versus "out"). If something loads wrong, please open an issue with a small sample.
- The audio offset in the level data is not applied automatically; set it yourself with the audio offset field/option if the music is out of sync.

## License

MIT. See `LICENSE`.
