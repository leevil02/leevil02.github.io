"""Build the site: python build.py   (then open docs/index.html)
Compare all landing page designs: python build.py --preview

Every folder in projects/ holding a .tex file or a README.md becomes a page.
Folders starting with "_" are skipped. See README.md.
"""
import filecmp
import html
import os
import re
import shutil
import subprocess
import sys
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import layouts

try:
    from PIL import Image, ImageOps
except ImportError:
    Image = None

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "docs"
OUT = ROOT / ".cache" / "site"  # built here first, then synced to SITE
PREVIEW = ROOT / "preview"
MARKER = ".generated-by-build"
PHOTOS = {".jpg", ".jpeg", ".png", ".webp"}
IMAGES = PHOTOS | {".gif", ".svg", ".avif"}
VIDEOS = {".mp4", ".webm", ".mov", ".m4v"}
MEDIA = IMAGES | VIDEOS
MAX_PHOTO = 1800  # px, longest side

VERBATIM = re.compile(
    r"(\\begin\{(lstlisting|verbatim|minted|Verbatim)\}.*?\\end\{\2\})", re.S)
PANDOC_TEMPLATE = "\n<!--SPLIT-->\n".join(
    ["$pagetitle$", "$date$", "$abstract$", "$toc$", "$body$"])


def esc(s):
    return html.escape(str(s), quote=True)


def strip_tags(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()


def find_pandoc():
    found = shutil.which("pandoc")
    if found:
        return found
    for base in ("LOCALAPPDATA", "ProgramFiles"):
        exe = Path(os.environ.get(base, "")) / "Pandoc" / "pandoc.exe"
        if exe.is_file():
            return str(exe)
    sys.exit("Pandoc is not installed. Get it from https://pandoc.org/installing.html")


class Project:
    def __init__(self, folder, pandoc):
        self.dir, self.pandoc = folder, pandoc
        self.slug = re.sub(r"[^a-z0-9]+", "-", folder.name.lower()).strip("-")
        self.out = OUT / "projects" / self.slug
        self.warnings, self.copied, self.in_report = [], {}, []
        self.web_only = 0
        conf = folder / "project.toml"
        self.conf = tomllib.loads(conf.read_text("utf-8-sig")) if conf.exists() else {}

    def warn(self, msg):
        self.warnings.append(msg)

    # ---------- media ----------
    def find(self, name):
        """Find a file the way LaTeX would: extension and folder are optional."""
        name = name.strip().strip('"')
        exts = ["", ".svg", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf"]
        for ext in exts:
            p = self.dir / (name + ext)
            if p.is_file():
                return p
        base = Path(name).name
        for ext in exts:
            hits = sorted(p for p in self.dir.rglob("*")
                          if p.is_file() and p.name == base + ext)
            if hits:
                return hits[0]
        return None

    def publish(self, src):
        """Copy a media file to the site; return its file name there."""
        if src in self.copied:
            return self.copied[src]
        ext = src.suffix.lower()
        stem = re.sub(r"[^A-Za-z0-9_-]+", "-", src.stem).strip("-") or "file"
        name, n = stem + ext, 2
        while name.lower() in {v.lower() for v in self.copied.values()}:
            name, n = f"{stem}-{n}{ext}", n + 1
        self.out.mkdir(parents=True, exist_ok=True)
        dst = self.out / name
        if ext in PHOTOS and Image:
            self.save_photo(src, dst)
        else:
            if ext in PHOTOS:
                self.warn(f"{src.name}: Pillow is missing, so any GPS location in the photo is kept")
            shutil.copyfile(src, dst)
        if ext == ".mov":
            self.warn(f"{src.name}: .mov often fails outside Safari, convert it to .mp4")
        if dst.stat().st_size > 50_000_000:
            self.warn(f"{src.name}: over 50 MB, too heavy for a web page")
        self.copied[src] = name
        return name

    @staticmethod
    def save_photo(src, dst):
        """Shrink, and re-save without EXIF (phone photos contain GPS location)."""
        with Image.open(src) as im:
            if getattr(im, "is_animated", False):
                shutil.copyfile(src, dst)
                return
            fmt, icc = im.format, im.info.get("icc_profile")
            im = ImageOps.exif_transpose(im)
            im.thumbnail((MAX_PHOTO, MAX_PHOTO))
            im.info.clear()
            if fmt == "JPEG" and im.mode not in ("RGB", "L", "CMYK"):
                im = im.convert("RGB")
            extra = {} if fmt == "PNG" else {"quality": 86}
            if icc:
                extra["icc_profile"] = icc
            im.save(dst, fmt, optimize=True, **extra)

    def web_version(self, src):
        """Browsers cannot show PDF figures inline: use a png/svg twin or render one."""
        if src.suffix.lower() != ".pdf":
            return src
        for ext in (".svg", ".png", ".jpg"):
            if src.with_suffix(ext).is_file():
                return src.with_suffix(ext)
        try:
            import fitz  # PyMuPDF
        except ImportError:
            self.warn(f"{src.name}: PDF figure left out. Run 'pip install pymupdf', "
                      f"or put {src.stem}.png next to it")
            return None
        cache = ROOT / ".cache" / self.slug
        cache.mkdir(parents=True, exist_ok=True)
        png = cache / (src.stem + ".png")
        with fitz.open(src) as doc:
            doc[0].get_pixmap(dpi=200).save(png)
        return png

    # ---------- LaTeX ----------
    def read_tex(self, path, depth=0):
        text = path.read_text("utf-8-sig", errors="replace")

        def include(m):
            p = self.dir / m[1].strip()
            p = p if p.suffix == ".tex" else Path(str(p) + ".tex")
            if not p.is_file():
                self.warn(f"\\input file not found: {m[1]}")
                return ""
            return self.read_tex(p, depth + 1)
        if depth > 10:
            sys.exit(f"{path}: \\input files include each other in a loop")
        parts = VERBATIM.split(text)  # prose, code, env name, prose, ...
        for i in range(0, len(parts), 3):
            t = re.sub(r"^[ \t]*%.*\n", "", parts[i], flags=re.M)
            parts[i] = re.sub(r"\\(?:input|include)\{([^}]+)\}", include, t)
        return "".join(p for i, p in enumerate(parts) if i % 3 != 2)

    def prepare(self, tex):
        # \webmedia is empty in the PDF; on the site it becomes a normal figure.
        tex = re.sub(r"\\(?:re)?(?:new|provide)command\*?\{?\\webmedia\}?\[2\]\{[^{}]*\}", "", tex)
        labels, count = {}, 0

        def graphic(m):
            src = self.find(m[2])
            if src is None:
                self.warn(f"file not found: {m[2]}")
                return ""
            src = self.web_version(src)
            if src is None:
                return r"\emph{[figure missing]}"
            self.in_report.append(src)
            return rf"\includegraphics{m[1] or ''}{{{self.publish(src)}}}"

        def number(body):
            """Number one equation row, like LaTeX does."""
            nonlocal count
            if re.search(r"\\(nonumber|notag)\b", body):
                return re.sub(r"\\(nonumber|notag)\b", "", body)
            count += 1
            for lab in re.findall(r"\\label\{([^}]+)\}", body):
                labels[lab] = count
            body = re.sub(r"\\label\{[^}]+\}", "", body).rstrip()
            return body + rf" \qquad \text{{({count})}} "

        def equation(m):
            env, body = m[1], m[2]
            if env == "equation":
                return rf"\begin{{equation*}}{number(body)}\end{{equation*}}"
            rows, depth, cur = [], 0, ""
            for tok in re.split(r"(\\begin\{|\\end\{|\\\\)", body):
                depth += (tok == r"\begin{") - (tok == r"\end{")
                if tok == r"\\" and depth == 0:
                    rows.append(cur)
                    cur = ""
                else:
                    cur += tok
            rows.append(cur)
            done = [number(r) for r in rows if r.strip()]
            return rf"\begin{{{env}*}}" + r"\\".join(done) + rf"\end{{{env}*}}"

        def webmedia(m):
            self.web_only += 1
            return (rf"\begin{{figure}}\includegraphics{{{m[1]}}}\caption{{{m[2]}}}"
                    rf"\label{{webmedia-{self.web_only}}}\end{{figure}}")

        parts = VERBATIM.split(tex)
        code = parts[1::3]
        prose = parts[0::3]
        for i, t in enumerate(prose):
            t = re.sub(r"\\webmedia\s*\{([^{}]+)\}\s*\{((?:[^{}]|\{[^{}]*\})*)\}", webmedia, t)
            t = re.sub(r"\\includegraphics\*?\s*(\[[^\]]*\])?\s*\{([^}]+)\}", graphic, t)
            prose[i] = re.sub(r"\\begin\{(equation|align|gather)\}(.*?)\\end\{\1\}",
                              equation, t, flags=re.S)

        def ref(m):
            if m[2] not in labels:
                return m[0]
            return f"({labels[m[2]]})" if m[1] == "eqref" else str(labels[m[2]])
        prose = [re.sub(r"\\(eqref|ref|autoref|cref)\{([^}]+)\}", ref, t) for t in prose]
        out = prose[0]
        for c, p in zip(code, prose[1:]):
            out += c + p
        return out

    # ---------- Markdown ----------
    def prepare_md(self, text):
        """Split a README into title, lead paragraph and the rest; publish its files."""
        text = text.replace("\r", "")
        m = re.search(r"^# (.+)$", text, re.M)
        self.md_title = m[1].strip() if m else self.dir.name
        text = text[m.end():] if m else text
        blocks = re.split(r"\n\s*\n", text.strip())
        lead = next((i for i, b in enumerate(blocks) if re.match(r"[A-Za-z0-9*_\"]", b)), None)
        self.md_lead = blocks.pop(lead) if lead is not None else ""

        def link(m):
            if re.match(r"[a-z]+:|#|/", m[3]):
                return m[0]
            src = self.dir / m[3]
            if not src.is_file():
                self.warn(f"file not found: {m[3]}")
                return m[2]
            if m[1]:
                self.in_report.append(src)
            return f"{m[1]}[{m[2]}]({self.publish(src)})"
        return re.sub(r"(!?)\[([^\]]*)\]\(([^)\s]+)\)", link, "\n\n".join(blocks))

    def run_pandoc(self, source, *args):
        r = subprocess.run([self.pandoc, "-t", "html5", "--math-method=mathml", "--wrap=none", *args],
                           input=source, capture_output=True, text=True, encoding="utf-8", cwd=self.dir)
        if r.returncode:
            sys.exit(f"{self.dir}: Pandoc could not read this file\n{r.stderr}")
        for line in r.stderr.splitlines():
            if line.strip():
                self.warn(line.strip())
        return r.stdout

    def load(self):
        texs = sorted(self.dir.glob("*.tex"))
        self.markdown = not texs
        template = OUT / f".{self.slug}.tpl"
        template.write_text(PANDOC_TEMPLATE, "utf-8")
        toc = ["--toc", "--toc-depth=2", "--template", str(template)]
        if self.markdown:
            main = self.dir / "README.md"
            md = self.prepare_md(main.read_text("utf-8-sig"))
            result = self.run_pandoc(md, "-f", "gfm+implicit_figures", *toc,
                                     "-M", f"pagetitle={self.md_title}")
        else:
            main = next((t for t in texs if t.name in ("report.tex", "main.tex")), None) \
                or next((t for t in texs if r"\documentclass" in t.read_text("utf-8", "replace")), texs[0])
            result = self.run_pandoc(self.prepare(self.read_tex(main)), "-f", "latex",
                                     "--citeproc", "--number-sections", *toc)
        template.unlink()
        title, date, abstract, toc, body = result.split("<!--SPLIT-->")
        self.title = strip_tags(self.conf.get("title") or title) or self.dir.name
        self.date = str(self.conf.get("date") or strip_tags(date))
        self.name = self.conf.get("name") or self.title
        self.abstract = self.run_pandoc(self.md_lead, "-f", "gfm") if self.markdown else abstract.strip()
        self.toc, self.body = toc.strip(), self.polish(body)
        first = re.split(r"(?<=[.!?])\s", strip_tags(self.abstract))[0]
        self.summary = self.conf.get("summary") or first

        folder = self.dir / "media"
        loose = sorted(p for p in folder.rglob("*") if p.is_file() and p.name[0] != ".") if folder.is_dir() else []
        for p in loose:
            if p.suffix.lower() not in MEDIA | {".pdf"}:
                self.warn(f"{p.name}: browsers cannot show this file type, skipped")
        loose = [p for p in loose if p.suffix.lower() in MEDIA]
        self.cover = None
        if self.conf.get("cover"):
            self.cover = self.find(self.conf["cover"])
            if not self.cover:
                self.warn(f"cover not found: {self.conf['cover']}")
        # A file named cover.* is for the landing page only.
        own = [p for p in sorted(self.dir.glob("cover.*")) if p.suffix.lower() in MEDIA]
        own.sort(key=lambda p: p.suffix.lower() not in VIDEOS)
        self.cover = self.cover or next(iter(own + self.in_report + loose), None)
        self.cover_only = self.cover in own
        self.poster = None
        if self.cover:
            self.publish(self.cover)
            still = self.cover.with_suffix(".jpg")
            if self.cover.suffix.lower() in VIDEOS and still.is_file():
                self.poster = self.publish(still)
        self.gallery = [p for p in loose if p not in self.in_report and p != self.cover]
        for p in self.gallery:
            self.publish(p)
        pdfs = sorted(self.dir.glob("*.pdf")) if self.markdown else [main.with_suffix(".pdf")]
        self.pdf = self.publish(pdfs[0]) if pdfs and pdfs[0].is_file() else None
        return self

    def polish(self, body):
        # The page title is the h1, so report sections start at h2.
        if not self.markdown:
            body = re.sub(r"<(/?)h([1-5])(?=[ >])", lambda m: f"<{m[1]}h{int(m[2]) + 1}", body)
        body = re.sub(r"<video ", '<video playsinline preload="metadata" ', body)
        body = re.sub(r"<img ", '<img loading="lazy" ', body)
        body = re.sub(r"(<table.*?</table>)", r'<div class="scroll">\1</div>', body, flags=re.S)
        if 'id="refs"' in body and not re.search(r"<h2[^>]*>[^\n]*(References|Bibliography)", body):
            body = body.replace('<div id="refs"', '<h2 id="references">References</h2>\n<div id="refs"')

        # Number figures and tables like the PDF does. Web-only media gets no number.
        numbers, nfig, ntab, depth, out = {}, 0, 0, 0, []
        numbered, wrapper = False, None
        for tok in re.split(r"(<figure[^>]*>|</figure>|<figcaption[^>]*>|<div id=[^>]*>|<table[^>]*>|<caption[^>]*>)", body):
            ident = re.search(r'id="([^"]*)"', tok) if tok.startswith("<") else None
            if tok.startswith("<div id="):
                wrapper = ident[1]
            elif tok.startswith("<table"):
                wrapper = ident[1] if ident else wrapper
            elif tok.startswith("<caption"):
                ntab += 1
                if wrapper:
                    numbers[wrapper] = str(ntab)
                wrapper = None
                tok += f"<b>Table {ntab}.</b> "
            elif re.match(r"<figure[ >]", tok):
                depth += 1
                if depth == 1:
                    numbered = not self.markdown and not (ident and ident[1].startswith("webmedia-"))
                    nfig += numbered
                    letter = 0
                    if ident and numbered:
                        numbers[ident[1]] = str(nfig)
                else:
                    letter += 1
                    if ident:
                        numbers[ident[1]] = f"{nfig}{chr(96 + letter)}"
            elif tok == "</figure>":
                depth -= 1
            elif tok.startswith("<figcaption"):
                if depth == 1 and numbered:
                    tok += f"<b>Figure {nfig}.</b> "
                elif depth > 1:
                    tok += f"<b>({chr(96 + letter)})</b> "
            out.append(tok)
        body = "".join(out)
        body = re.sub(r'(<a href="#[^"]*"[^>]*data-reference="([^"]*)"[^>]*>)([^<]*)(</a>)',
                      lambda m: m[1] + numbers.get(m[2], m[3]) + m[4], body)
        for name in re.findall(r'data-reference="[^"]*"[^>]*>\[([^\]<]*)\]</a>', body):
            self.warn(f"\\ref{{{name}}} was not resolved")

        def alt(m):
            cap = re.search(r"<figcaption[^>]*>(.*?)</figcaption>", m[0], re.S)
            text = strip_tags(re.sub(r"<annotation.*?</annotation>", "", cap[1])) if cap else ""
            return re.sub(r"<img (?![^>]*alt=)", lambda _: f'<img alt="{esc(text)}" ', m[0])
        body = re.sub(r"<figure[^>]*>(?:(?!<figure).)*?</figure>", alt, body, flags=re.S)
        return re.sub(r"<figcaption[^>]*>\s*</figcaption>", "", body)


# ---------- pages ----------
def media_tag(src, alt, loop=False, poster=None, focus=None):
    style = f' style="object-position:{esc(focus)}"' if focus else ""
    if Path(src).suffix.lower() in VIDEOS:
        mode = "autoplay muted loop" if loop else "controls"
        still = f' poster="{esc(poster)}"' if poster else ""
        return (f'<video src="{esc(src)}"{still}{style} {mode} playsinline preload="metadata" '
                f'aria-label="{esc(alt)}"></video>')
    return f'<img src="{esc(src)}"{style} alt="{esc(alt)}">'


def page(title, description, root, body, cls):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="stylesheet" href="{root}style.css">
</head>
<body class="{cls}">
{body}
<script>
if (matchMedia("(prefers-reduced-motion: reduce)").matches)
  document.querySelectorAll("video[autoplay]").forEach(v => {{ v.autoplay = false; v.pause(); v.controls = true; }});
</script>
</body>
</html>
"""


def landing(site, projects, layout):
    items = []
    for p in projects:
        base = f"projects/{p.slug}/"
        cover = media_tag(base + p.copied[p.cover], "", True, p.poster and base + p.poster,
                          p.conf.get("focus")) if p.cover else ""
        items.append({"name": esc(p.name), "summary": esc(p.summary), "tools": esc(p.conf.get("tools", "")),
                      "href": base + "index.html", "cover": cover})
    links = "".join(f'<a href="{esc(l["url"])}">{esc(l["label"])}</a>' for l in site.get("links", []))
    links = f'<p class="links">{links}</p>' if links else ""
    body = layouts.LAYOUTS[layout](esc(site["name"]), esc(site["intro"]), links, items)
    return page(site["name"], site["intro"], "", body, f"home {layout}")


def project_page(site, p):
    hero = ""
    if p.cover and p.cover not in p.in_report and not p.cover_only:
        hero = f'<div class="hero">{media_tag(p.copied[p.cover], p.title, loop=True)}</div>'
    facts = [f"<time>{esc(p.date)}</time>"] if p.date else []
    if p.conf.get("tools"):
        facts.append(f'<span>{esc(p.conf["tools"])}</span>')
    if p.pdf:
        facts.append(f'<a href="{p.pdf}">Read the PDF</a>')
    for l in p.conf.get("links", []):
        facts.append(f'<a href="{esc(l["url"])}">{esc(l["label"])}</a>')
    gallery = ""
    if p.gallery:
        figs = ""
        for g in p.gallery:
            cap = re.sub(r"[-_]+", " ", re.sub(r"^\d+[-_ ]+", "", g.stem)).strip()
            cap = cap[:1].upper() + cap[1:]
            figs += f"<figure>{media_tag(p.copied[g], cap)}<figcaption>{esc(cap)}</figcaption></figure>"
        gallery = f'<section class="gallery"><h2>More photos and video</h2><div>{figs}</div></section>'
    toc = f'<nav class="toc" aria-label="Contents">{p.toc}</nav>' if p.toc.count("<li>") > 2 else ""
    abstract = f'<div class="abstract">{p.abstract}</div>' if p.abstract else ""
    body = f"""<header class="bar"><a href="../../index.html">{esc(site["name"])}</a><a href="../../index.html">All projects</a></header>
<main>
<div class="head"><h1>{esc(p.title)}</h1>{abstract}<p class="facts">{"".join(facts)}</p></div>
{hero}
<div class="report">{toc}<article>{p.body}</article></div>
{gallery}
</main>"""
    return page(f"{p.title}, {site['name']}", p.summary, "../../", body, "project")


def sync(target):
    """Make target match the finished build, touching only files that changed."""
    if target.exists() and any(target.iterdir()) and not (target / MARKER).exists():
        sys.exit(f"{target} was not made by this script, so I won't overwrite it. Move it away first.")
    target.mkdir(parents=True, exist_ok=True)
    (target / MARKER).touch()
    new = {p.relative_to(OUT) for p in OUT.rglob("*") if p.is_file()} | {Path(MARKER)}
    try:
        for rel in new - {Path(MARKER)}:
            dst = target / rel
            if not dst.is_file() or not filecmp.cmp(OUT / rel, dst, shallow=False):
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(OUT / rel, dst)
        for old in sorted(target.rglob("*"), reverse=True):
            if old.is_file() and old.relative_to(target) not in new:
                old.unlink()
            elif old.is_dir() and not any(old.iterdir()):
                old.rmdir()
    except PermissionError as e:
        sys.exit(f"{e.filename} is open in another program. Close the page showing it and build again.")


def write_site(site, projects, layout):
    for p in projects:
        p.out.mkdir(parents=True, exist_ok=True)
        (p.out / "index.html").write_text(project_page(site, p), "utf-8")
    (OUT / "index.html").write_text(landing(site, projects, layout), "utf-8")
    css = [(ROOT / "style.css").read_text("utf-8"), (ROOT / "layouts" / f"{layout}.css").read_text("utf-8")]
    (OUT / "style.css").write_text("\n".join(css), "utf-8")


def main():
    site = tomllib.loads((ROOT / "site.toml").read_text("utf-8-sig"))
    layout = site.get("layout", "board")
    if layout not in layouts.LAYOUTS:
        sys.exit(f'site.toml: layout must be one of {", ".join(layouts.LAYOUTS)}')
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / ".nojekyll").touch()
    pandoc = find_pandoc()
    folders = [d for d in sorted((ROOT / "projects").iterdir()) if d.is_dir() and d.name[0] not in "_."
               and (any(d.glob("*.tex")) or (d / "README.md").is_file())]
    with ThreadPoolExecutor(4) as pool:
        projects = list(pool.map(lambda d: Project(d, pandoc).load(), folders))
    projects.sort(key=lambda p: (p.conf.get("order", 999), p.name.lower()))
    for p in projects:
        print(f"{p.name}: {len(p.copied)} files")
        for w in p.warnings:
            print(f"  ! {w}")
    write_site(site, projects, layout)
    sync(SITE)
    print(f"Built {len(projects)} projects with the '{layout}' layout. Open {SITE / 'index.html'}")
    if "--preview" in sys.argv:
        for name in layouts.LAYOUTS:
            write_site(site, projects, name)
            sync(PREVIEW / name)
        (PREVIEW / "index.html").write_text(layouts.chooser(layouts.LAYOUTS), "utf-8")
        print(f"Compare the layouts: {PREVIEW / 'index.html'}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
