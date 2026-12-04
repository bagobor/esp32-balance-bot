#!/usr/bin/env python3
"""Builds the project's web site, the one GitHub Pages serves, into _site/.

    pip install markdown-it-py
    python3 tools/site.py                # writes _site/
    python3 tools/site.py --out DIR

What goes in:

    index.html            the front page, from site/index.html
    docs/*.html           every guide, rendered from its Markdown file
    hardware/BOM.html     the parts list, hardware/cad/index.html the CAD notes
    hardware/pcb/         the circuit board: its page and the files to order it
    docs/img/             the pictures
    hardware/stl/         the printable parts
    simulator/, remote/   the two pages, as they are
    assembly3d/           the assembly and soldering guides in 3D, as they are

The site keeps the repository's layout, so a link from one guide to another
only changes its ending.  A link to a file that is not part of the site (a
source file, a folder) goes to the repository on GitHub.  The build fails on
a link or an anchor that leads nowhere.
"""
import argparse
import hashlib
import html
import os
import posixpath
import re
import shutil
import sys
from pathlib import Path

from markdown_it import MarkdownIt

REPO = Path(__file__).resolve().parents[1]
GITHUB = "https://github.com/" + os.environ.get("GITHUB_REPOSITORY", "bagobor/esp32-balance-bot")
BRANCH = "main"

# (Markdown file, page it becomes, name in the menu, what is in it) in reading order
GUIDES = [
    ("hardware/BOM.md", "hardware/BOM.html", "Parts list",
     "what to buy and what to print, with the electronics listed for each way to build the board"),
    ("docs/wiring.md", "docs/wiring.html", "Wiring",
     "power and signal diagrams, driver settings, and method A: the perfboard hole by hole"),
    ("hardware/pcb/README.md", "hardware/pcb/index.html", "Circuit board",
     "method B: the board as files to order, instead of wiring a perfboard"),
    ("docs/assembly.md", "docs/assembly.html", "Assembly", "seven illustrated steps, for either board"),
    ("docs/firmware.md", "docs/firmware.html", "Firmware",
     "flashing, first start, what the lights say, safety behaviour"),
    ("docs/tuning.md", "docs/tuning.html", "Tuning", "how the controller works and which number to change when"),
    ("docs/simulator.md", "docs/simulator.html", "Simulator guide",
     "what the simulator models and how to run it on your own computer"),
    ("docs/protocol.md", "docs/protocol.html", "Remote protocol",
     "drive the robot from your own code over a WebSocket"),
    ("hardware/cad/README.md", "hardware/cad/index.html", "CAD source",
     "change a dimension and rebuild the printed parts"),
]
# copied as they are: (in the repository, in the site)
COPIES = [
    ("docs/img", "docs/img"),
    ("hardware/stl", "hardware/stl"),
    ("hardware/pcb/gerbers", "hardware/pcb/gerbers"),
    ("hardware/pcb/assembly", "hardware/pcb/assembly"),
    ("hardware/pcb/balance-bot-pcb-rev7.zip", "hardware/pcb/balance-bot-pcb-rev7.zip"),
    ("simulator", "simulator"),
    ("assembly3d", "assembly3d"),
    ("remote/index.html", "remote/index.html"),
    ("site/site.css", "site.css"),
    ("site/favicon.svg", "favicon.svg"),
]
PAGE_OF = {source: page for source, page, _, _ in GUIDES}


def slug(text, taken):
    """A heading's anchor, made the way GitHub makes it."""
    base = re.sub(r"[^\w\- ]", "", text.strip().lower()).replace(" ", "-")
    name, n = base, 0
    while name in taken:
        n += 1
        name = f"{base}-{n}"
    taken.add(name)
    return name


def relative(target, page):
    """Link to the site file `target` as written in the site file `page`."""
    return posixpath.relpath(target, posixpath.dirname(page) or ".")


def in_site(path):
    """Where a repository path lives in the site, or None."""
    if path in PAGE_OF:
        return PAGE_OF[path]
    for source, dest in COPIES:
        if path == source or path.startswith(source + "/"):
            target = dest + path[len(source):]
            if (REPO / path).is_dir():                       # a folder only has an address with an index page
                return target + "/" if (REPO / path / "index.html").is_file() else None
            return target[:-len("index.html")] if target.endswith("/index.html") else target
    return None


def render(source, page):
    """One Markdown file as (title, body HTML, [(level, text, anchor)])."""
    md = MarkdownIt("commonmark").enable("table")

    def link(href):
        if re.match(r"^([a-z][a-z0-9+.-]*:|//|#)", href, re.I):
            return href
        path, _, anchor = href.partition("#")
        target = posixpath.normpath(posixpath.join(posixpath.dirname(source), path))
        if not (REPO / target).exists():
            raise SystemExit(f"{source}: the link {href} leads nowhere")
        there = in_site(target)
        if there is None:
            kind = "tree" if (REPO / target).is_dir() else "blob"
            return f"{GITHUB}/{kind}/{BRANCH}/{target}" + (f"#{anchor}" if anchor else "")
        return relative(there, page) + ("/" if there.endswith("/") else "") + (f"#{anchor}" if anchor else "")

    tokens = md.parse((REPO / source).read_text(encoding="utf-8"))
    headings, taken = [], set()
    for i, token in enumerate(tokens):
        if token.type == "heading_open":
            text = "".join(c.content for c in tokens[i + 1].children if c.type in ("text", "code_inline"))
            token.attrSet("id", slug(text, taken))
            headings.append((int(token.tag[1]), text, token.attrGet("id")))
        for child in token.children or ():
            if child.type == "link_open":
                child.attrSet("href", link(child.attrGet("href")))
            elif child.type == "image":
                child.attrSet("src", link(child.attrGet("src")))
                child.attrSet("loading", "lazy")
    body = md.renderer.render(tokens, md.options, {})
    # a picture on a line of its own opens at full size; a table scrolls sideways on a narrow screen
    body = re.sub(r'<p>(<img src="([^"]+)"[^>]*>)</p>', r'<p class="figure"><a href="\2">\1</a></p>', body)
    body = body.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")
    if not headings or headings[0][0] != 1:
        raise SystemExit(f"{source}: the first heading must be the page's title")
    return headings[0][1], body, headings


def fill(template, values):
    out = re.sub(r"\{\{(\w+)\}\}", lambda m: values[m.group(1)], template)
    return out


def chrome(root):
    """The header and the footer every page shares.  `root` leads to the front page."""
    lights = "".join(f'<i class="l{n}"></i>' for n in range(5))
    header = f"""<header class="top">
  <a class="brand" href="{root or './'}"><span class="strip" aria-hidden="true">{lights}</span>ESP32 balance bot</a>
  <nav aria-label="Site">
    <a href="{root}simulator/">Simulator</a>
    <a href="{root}remote/">Remote</a>
    <a href="{root}#guides">Guides</a>
    <a href="{GITHUB}">GitHub</a>
  </nav>
</header>"""
    footer = f"""<footer class="foot">
  <p>ESP32 balance bot is open hardware and software under the
  <a href="{GITHUB}/blob/{BRANCH}/LICENSE">MIT licence</a>.
  Everything on this site is built from <a href="{GITHUB}">the repository</a>.</p>
</footer>"""
    return header, footer


def guide_menu(page, headings):
    rows = []
    for _, there, name, _ in GUIDES:
        here = there == page
        row = f'<a href="{relative(there, page)}"' + (' aria-current="page"' if here else "") + f">{name}</a>"
        if here:
            parts = "".join(f'<li><a href="#{anchor}">{html.escape(text)}</a></li>'
                            for level, text, anchor in headings if level == 2)
            row += f"<ol>{parts}</ol>" if parts else ""
        rows.append(f"<li>{row}</li>")
    return "<ul>" + "".join(rows) + "</ul>"


def versioned(out):
    """Give every picture a page links to its content's hash, so that a browser
    fetches it again when it changes instead of showing the copy it keeps."""
    pictures = re.compile(r'((?:href|src)=")([^":#?]+\.(?:png|jpe?g|svg|webp|gif))"', re.I)
    for page in sorted(out.rglob("*.html")):
        name = page.relative_to(out).as_posix()
        if name.startswith(("simulator/", "remote/")):
            continue

        def stamp(m):
            file = out / posixpath.normpath(posixpath.join(posixpath.dirname(name), m[2]))
            if not file.is_file():
                return m[0]                                 # check_links reports it
            return f'{m[1]}{m[2]}?v={hashlib.sha1(file.read_bytes()).hexdigest()[:10]}"'

        page.write_text(pictures.sub(stamp, page.read_text(encoding="utf-8")), encoding="utf-8")


def check_links(out, anchors):
    """Every relative link and picture in the built pages must lead somewhere."""
    wrong = []
    for page in sorted(out.rglob("*.html")):
        name = page.relative_to(out).as_posix()
        if name.startswith(("simulator/", "remote/")):
            continue
        for href in re.findall(r'(?:href|src)="([^"]*)"', page.read_text(encoding="utf-8")):
            if re.match(r"^([a-z][a-z0-9+.-]*:|//)", href, re.I):
                continue
            path, _, anchor = href.partition("#")
            path = path.partition("?")[0]
            target = posixpath.normpath(posixpath.join(posixpath.dirname(name), path)) if path else name
            if target == ".":
                target = "index.html"
            if (out / target).is_dir():
                target = posixpath.join(target, "index.html")
            if not (out / target).is_file():
                wrong.append(f"{name}: {href} is not in the site")
            elif anchor and target in anchors and anchor not in anchors[target]:
                wrong.append(f"{name}: {href} has no such heading")
    return wrong


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=REPO / "_site", help="where to write the site (default: _site/)")
    out = ap.parse_args().out
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    for source, dest in COPIES:
        target = out / dest
        target.parent.mkdir(parents=True, exist_ok=True)
        if (REPO / source).is_dir():
            shutil.copytree(REPO / source, target, ignore=shutil.ignore_patterns(".*"))
        else:
            shutil.copyfile(REPO / source, target)

    template = (REPO / "site/page.html").read_text(encoding="utf-8")
    anchors = {}
    for n, (source, page, name, _) in enumerate(GUIDES):
        title, body, headings = render(source, page)
        anchors[page] = {anchor for _, _, anchor in headings}
        root = relative("index.html", page)[:-len("index.html")]
        header, footer = chrome(root)
        before = GUIDES[n - 1] if n else None
        after = GUIDES[n + 1] if n + 1 < len(GUIDES) else None
        pager = "".join(
            f'<a class="{cls}" href="{relative(g[1], page)}"><span>{word}</span>{g[2]}</a>'
            for g, cls, word in ((before, "prev", "Before this"), (after, "next", "Next")) if g)
        (out / page).parent.mkdir(parents=True, exist_ok=True)
        (out / page).write_text(fill(template, {
            "title": html.escape(title), "root": root, "header": header, "footer": footer,
            "menu": guide_menu(page, headings), "content": body, "pager": pager,
            "source": f"{GITHUB}/blob/{BRANCH}/{source}",
        }), encoding="utf-8")

    header, footer = chrome("")
    guides = "".join(f'<li><a href="{page}">{name}</a><span>{what}</span></li>' for _, page, name, what in GUIDES)
    parts = "".join(
        f'<li><a href="hardware/stl/{f.name}" download>{f.name}</a><span>{f.stat().st_size / 1000:.0f} kB</span></li>'
        for f in sorted((REPO / "hardware/stl").glob("*.stl")))
    anchors["index.html"] = set(re.findall(r'id="([^"]+)"', (REPO / "site/index.html").read_text(encoding="utf-8")))
    (out / "index.html").write_text(fill((REPO / "site/index.html").read_text(encoding="utf-8"), {
        "header": header, "footer": footer, "guides": guides, "parts": parts, "github": GITHUB, "branch": BRANCH,
    }), encoding="utf-8")
    (out / ".nojekyll").write_text("")
    versioned(out)

    wrong = check_links(out, anchors)
    if wrong:
        sys.exit("Links that lead nowhere:\n  " + "\n  ".join(wrong))
    size = sum(f.stat().st_size for f in out.rglob("*") if f.is_file())
    print(f"{len(GUIDES)} guides, {sum(1 for f in out.rglob('*') if f.is_file())} files, "
          f"{size / 1e6:.1f} MB in {out}")


if __name__ == "__main__":
    main()
