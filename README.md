# Project site

    python build.py

Then open `docs/index.html`. Needs Python 3.11+, [Pandoc](https://pandoc.org) and Pillow (`pip install pillow`).

## Add a project

1. Copy `projects/_template` and rename it, for example `projects/gripper`.
2. Replace `report.tex` with your report. Keep its figures and `.bib` file in the same folder.
3. Put photos, GIFs and videos in its `media` folder.
4. Run `python build.py`. Lines starting with `!` tell you about anything that needs fixing.

The title, date and abstract come from the report. Folders starting with `_` are skipped.
Your name, intro and landing page design are in `site.toml`.

### From a GitHub README

A folder with a `README.md` and no `.tex` file works too. The heading becomes the title and the
first paragraph the introduction. Save its images and videos in `media` and point to them with
`![Caption](media/file.mp4)`. The current projects were copied from GitHub on 29 December 2026,
without their "Running the code" sections; later changes on GitHub don't appear here by themselves.

## Landing page design

    python build.py --preview

Open `preview/index.html` to compare the designs, then set `layout` in `site.toml` to
`board`, `chart`, `index` or `quad`. Each design's colours and fonts are in `layouts/<name>.css`.

## Photos, GIFs and video

- **Anywhere in the report:** add `\newcommand{\webmedia}[2]{}` to the preamble, then
  `\webmedia{media/test.mp4}{Caption}` where you want it. It shows on the site and is invisible in the PDF.
- **At the end of the page:** any file in `media` that the report doesn't use appears in a gallery.
  `01-first-test.jpg` gets the caption "First test"; the number sets the order.
- **Cover:** a file named `cover.webm`, `cover.mp4` or `cover.jpg` next to the report is used on the landing page only.
  Keep cover videos short and under about 1 MB, with a `cover.jpg` to show while they load.
  Without one, the first image or video in the report is used. `cover` in `project.toml` overrides both.

Use MP4 (H.264) for video. Prefer it to GIF, which is much larger. Photos are shrunk and their
location data removed; video files are copied unchanged, including any location data.

## PDF

Put the compiled `report.pdf` next to `report.tex` (or any PDF next to a `README.md`) and the page links to it.
Browsers can't show PDF figures inline: run `pip install pymupdf` once, or keep a `.png` next to each one.

## Publish

`docs` is the finished site. On GitHub Pages, choose "Deploy from a branch" and the `/docs` folder.
It also works on any host that serves plain files. Don't edit `docs` by hand: each build recreates it.
