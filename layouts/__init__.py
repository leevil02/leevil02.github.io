"""Landing page designs. Each function returns the page body; its CSS is <name>.css here."""


def board(name, intro, links, items):
    """Circuit board: one trace from the name to each project."""
    n, row, pitch, width = len(items), 56, 9, 300
    lines = ""
    for i in range(n):
        y0, y1 = n * row / 2 + (i - (n - 1) / 2) * pitch, row * (i + 0.5)
        lines += (f'<path d="M0 {y0:g}H60L{60 + abs(y1 - y0):g} {y1:g}H{width - 12}"/>'
                  f'<circle cx="{width - 12}" cy="{y1:g}" r="8"/>')
    pads = "".join(f'<li><a href="{p["href"]}">{p["name"]}</a></li>' for p in items)
    cards = "".join(f"""<article>
<a href="{p["href"]}"><div class="cover">{p["cover"]}</div><h2>{p["name"]}</h2></a>
<p>{p["summary"]}</p></article>""" for p in items)
    return f"""<header>
<div class="who"><h1>{name}</h1><p>{intro}</p>{links}</div>
<nav aria-label="Projects"><svg class="traces" viewBox="0 0 {width} {n * row}" width="{width}" height="{n * row}" aria-hidden="true">{lines}</svg><ul>{pads}</ul></nav>
</header>
<main>{cards}</main>"""


def chart(name, intro, links, items):
    """Flight plan: projects are waypoints on one route down the page."""
    legs = ""
    for i, p in enumerate(items):
        x = 40 if i % 2 else 60
        end = f"M50 0L{x} 50" + ("" if i == len(items) - 1 else "L50 100")
        legs += f"""<article class="{'left' if i % 2 else 'right'}">
<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path d="{end}"/></svg><i aria-hidden="true"></i>
<a class="cover" href="{p["href"]}" tabindex="-1" aria-hidden="true">{p["cover"]}</a>
<div class="text"><h2><a href="{p["href"]}">{p["name"]}</a></h2><p>{p["summary"]}</p><p class="tools">{p["tools"]}</p></div>
</article>"""
    return f"""<header><h1>{name}</h1><p>{intro}</p>{links}</header>
<main>{legs}</main>"""


def index(name, intro, links, items):
    """Big list of names; the one you point at plays beside it."""
    rows = "".join(f"""<li{' class="on"' if i == 0 else ''}><a href="{p["href"]}"><h2>{p["name"]}</h2>
<span class="cover">{p["cover"]}</span><span class="about">{p["summary"]}</span></a></li>""" for i, p in enumerate(items))
    return f"""<header><h1>{name}</h1><div><p>{intro}</p>{links}</div></header>
<main><ul>{rows}</ul></main>
<script>
const rows = [...document.querySelectorAll("main li")];
const show = row => rows.forEach(r => r.classList.toggle("on", r === row));
rows.forEach(r => {{ r.addEventListener("mouseenter", () => show(r)); r.addEventListener("focusin", () => show(r)); }});
</script>"""


def quad(name, intro, links, items):
    """Four motors around a hub: projects fill the screen, the name sits in the middle."""
    cells = "".join(f"""<a class="cell" href="{p["href"]}"><div class="cover">{p["cover"]}</div>
<div class="label"><h2>{p["name"]}</h2><p>{p["summary"]}</p></div></a>""" for p in items)
    return f"""<main><header><div><h1>{name}</h1><p>{intro}</p>{links}</div></header>{cells}</main>"""


LAYOUTS = {"board": board, "chart": chart, "index": index, "quad": quad}
TITLES = {"board": "Circuit board", "chart": "Flight plan", "index": "Big list", "quad": "Quad"}


def chooser(names):
    tabs = "".join(f'<button data-n="{n}">{TITLES[n]}</button>' for n in names)
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Compare landing pages</title>
<style>
body {{ margin: 0; height: 100vh; display: flex; flex-direction: column; font: 1rem system-ui, sans-serif; background: #d7dade; }}
nav {{ display: flex; flex-wrap: wrap; gap: .5rem; padding: .6rem 1rem; align-items: center; }}
button {{ font: inherit; padding: .5rem 1rem; border: 1px solid #777; border-radius: 6px; background: #fff; color: #111; cursor: pointer; }}
button[aria-pressed=true] {{ background: #111; color: #fff; }}
#phone {{ margin-left: auto; }}
iframe {{ flex: 1; border: 0; width: 100%; background: #fff; margin: 0 auto; }}
.phone iframe {{ max-width: 390px; }}
</style></head><body>
<nav>{tabs}<button id="phone" aria-pressed="false">Phone width</button></nav>
<iframe title="Landing page preview"></iframe>
<script>
const frame = document.querySelector("iframe"), tabs = [...document.querySelectorAll("[data-n]")];
const show = n => {{ frame.src = n + "/index.html"; location.hash = n; tabs.forEach(t => t.setAttribute("aria-pressed", t.dataset.n === n)); }};
tabs.forEach(t => t.onclick = () => show(t.dataset.n));
document.querySelector("#phone").onclick = e => e.target.setAttribute("aria-pressed", document.body.classList.toggle("phone"));
show(tabs.some(t => t.dataset.n === location.hash.slice(1)) ? location.hash.slice(1) : tabs[0].dataset.n);
</script></body></html>"""
