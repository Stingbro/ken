#!/usr/bin/env python3
"""wiki.py: find your way round a link-based wiki without a search index.

One file, standard library only, no server and no model. It reads the folder
it is pointed at and answers the lookups a person or an agent makes all day,
so nobody has to grep 5,000 files or read a long page top to bottom.

    python wiki.py map [folder]            the tree: each folder, its landing page, what it holds
    python wiki.py open <page>[#heading]   one page's outline, or one section of it
    python wiki.py links <page> [--back]   what a page links to, or what links to it
    python wiki.py walk <page>             the pages one or two links away, each with its summary
    python wiki.py find <words>            pages by name, heading and text, ranked by how binding they are
    python wiki.py rows <page> <words>     the rows of a page's tables that hold the words
    python wiki.py ruling <id or words>    entries of the decisions log, never the whole file
    python wiki.py tickets [filters]       tickets by status, priority, type, tag, system, date
    python wiki.py ticket <id>             one ticket: its fields, where its work is, what it links
    python wiki.py reading <id>            the pages a ticket's kickoff must read, found by walking links
    python wiki.py next-id                 the next free ticket id
    python wiki.py board [--out file]      every ticket as one HTML page to filter and sort
    python wiki.py check                   the wiki's shape: missing landing pages, long pages, broken links

The order to use them in: map and open first (walk down from the landing
page), then walk and links, then find. A text search comes after the walk.

It finds the wiki by walking up from the current folder to the first one that
holds wiki.json or START-HERE.md, or takes --root, or WIKI_ROOT. wiki.json is
optional; without it the defaults below apply.
"""
import argparse
import collections
import datetime
import html
import json
import io
import os
import re
import subprocess
import sys

VERSION = "0.1"

DEFAULTS = {
    # folder of tickets, and the shape of a ticket's file name
    "tickets": "tickets",
    "ticket_id": r"^[A-Z][A-Z0-9]*-\d+$",
    "closed": ["done", "cancelled", "canceled", "closed", "wontfix", "duplicate"],
    # the decisions log; the first that exists is used
    "decisions": ["Decisions/DECISIONS.md", "decisions/DECISIONS.md", "DECISIONS.md"],
    # the words page checked when a search comes back empty
    "vocabulary": ["Reference/Vocabulary.md"],
    # where the work-kind pages live (reading); the first that exists is used
    "kinds": ["Reference/Tags", "Reference/Kinds", "Rules/Kinds"],
    # the feature status page (reading)
    "feature_status": ["Current/Feature-Status.md", "Current/Feature Status.md"],
    # where system pages live (reading: the ticket's system: field)
    "systems": ["Design/Systems"],
    # top folder -> (rank, label). Lower ranks are listed first by find.
    "tiers": {
        "rules": [1, "binding"], "decisions": [1, "binding"],
        "current": [2, "current"], "design": [3, "design"],
        "reference": [4, "reference"], "tickets": [5, "ticket"],
        "research": [6, "evidence"], "templates": [8, "template"],
        "archive": [9, "archive"],
    },
    "skip": [".git", ".obsidian", ".ken", ".wright", ".github", "node_modules", "__pycache__", "_tools"],
    # check: a page longer than this is listed as long
    "long_page": 400,
    # check: a folder with more pages than this and no subfolders is listed as crowded
    "crowded_folder": 40,
}

NUM_PREFIX = re.compile(r"^\d{2,4}[ ._-]+")
LANDING_STEMS = {"index", "readme", "_about", "home", "board", "start-here"}


# ---------------------------------------------------------------- basics

def out(*parts):
    print(*parts)


def die(msg, code=2):
    print(msg, file=sys.stderr)
    sys.exit(code)


def unnumber(name):
    """`010 Blocking` -> `Blocking`: a number prefix orders a file, it is not part of its name."""
    return NUM_PREFIX.sub("", name)


def norm(name):
    return re.sub(r"\s+", " ", unnumber(name.strip())).lower()


def read_text(path, limit=None):
    try:
        with open(path, "rb") as fh:
            raw = fh.read(limit) if limit else fh.read()
    except OSError:
        return ""
    return raw.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")


def scalar(v):
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1].replace('\\"', '"')
    if v.startswith('"') or v.startswith("'"):
        # a quoted value followed by a comment: "done"  # merged
        m = re.match(r"""^(["'])(.*?)\1\s*(#.*)?$""", v)
        if m:
            return m.group(2)
    v = re.sub(r"\s+#.*$", "", v)  # a trailing YAML comment
    return v.strip()


def inline_list(v):
    inner = v.strip()[1:]
    inner = inner[: inner.rfind("]")] if "]" in inner else inner
    items = re.findall(r'"[^"]*"|\'[^\']*\'|[^,]+', inner)
    return [scalar(i) for i in items if i.strip()]


def frontmatter(text):
    """({key: str | list}, body). A small YAML reader: scalars, [inline, lists] and - block lists."""
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end < 0:
        return {}, text
    fm, key = {}, None
    for line in text[4:end].split("\n"):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if m and not line[0].isspace():
            key, v = m.group(1), m.group(2).strip()
            if v.startswith("#"):  # an empty field with only its comment left
                v = ""
            if v.startswith("["):
                fm[key] = inline_list(v)
            else:
                fm[key] = scalar(v)
        elif key and re.match(r"^\s*-\s+", line):
            if not isinstance(fm.get(key), list):
                fm[key] = []
            fm[key].append(scalar(re.sub(r"^\s*-\s+", "", line)))
    rest = text[end + 4:]
    nl = rest.find("\n")
    return fm, (rest[nl + 1:] if nl >= 0 else "")


def as_list(v):
    if v is None or v == "":
        return []
    if isinstance(v, list):
        return [str(x) for x in v if str(x).strip()]
    return [x.strip() for x in str(v).split(",") if x.strip()]


FENCE = re.compile(r"^(```|~~~)")


def blank_code(text):
    """The text with fenced blocks and inline code blanked, line count kept, so links in samples do not count."""
    lines, inside = [], False
    for line in text.split("\n"):
        if FENCE.match(line.strip()):
            inside = not inside
            lines.append("")
        elif inside:
            lines.append("")
        else:
            lines.append(re.sub(r"`[^`\n]*`", lambda m: " " * len(m.group(0)), line))
    return "\n".join(lines)


WIKILINK = re.compile(r"(!?)\[\[([^\]\|#\n]*)(?:#([^\]\|\n]*))?(?:\\?\|[^\]\n]*)?\]\]")
MDLINK = re.compile(r"(!?)\[[^\]\n]*\]\(<?([^)>#\n]+?\.md)(?:#([^)>\n]*))?>?\)")


BACKSLASH = chr(92)


def raw_links(text):
    """[(target, heading, line)] for every [[wikilink]] and [text](page.md) outside code. Embeds of images are left out."""
    found = []
    for n, line in enumerate(blank_code(text).split("\n"), 1):
        for m in WIKILINK.finditer(line):
            target = m.group(2).strip().rstrip(BACKSLASH).strip()  # [[Page\|Name]] inside a table cell
            if m.group(1) and re.search(r"\.(png|jpe?g|gif|svg|webp|mp4|pdf)$", target, re.I):
                continue
            if target:
                found.append((target, (m.group(3) or "").strip().rstrip(BACKSLASH).strip(), n))
        for m in MDLINK.finditer(line):
            target = m.group(2).strip()
            if not re.match(r"^[a-z]+://", target):
                found.append((target.replace("%20", " "), (m.group(3) or "").strip(), n))
    return found


def headings(text):
    """[(level, title, line)] outside code fences, 1-based lines of the text given."""
    found, inside = [], False
    for n, line in enumerate(text.split("\n"), 1):
        if FENCE.match(line.strip()):
            inside = not inside
            continue
        if not inside:
            m = re.match(r"^(#{1,6})\s+(.*?)\s*#*\s*$", line)
            if m:
                found.append((len(m.group(1)), m.group(2), n))
    return found


def plain(s):
    s = re.sub(r"\[\[(?:[^\]|]*\\?\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    return re.sub(r"[`*_]", "", s).strip()


def link_target(s):
    """The page a [[link]] names, or '' when the value is plain words."""
    m = re.match(r"\s*\[\[([^\]|#]+)", s or "")
    return m.group(1).strip().rstrip(BACKSLASH).strip() if m else ""


def system_name(s):
    """A system field as plain words: [[000 Claims|Claims]], [[Claims]] and Claims all read Claims."""
    name = plain(s or "")
    return re.sub(r"^\d+[ ._-]+", "", name).strip() or name


def section(text, want):
    """(lines, first line number) of the section whose heading matches `want`, or (None, 0)."""
    heads = headings(text)
    key = plain(want).lower()
    pick = [h for h in heads if plain(h[1]).lower() == key] or \
           [h for h in heads if plain(h[1]).lower().startswith(key)] or \
           [h for h in heads if key in plain(h[1]).lower()]
    if not pick:
        return None, 0
    level, _, start = pick[0]
    lines = text.split("\n")
    end = len(lines)
    for lv, _, n in heads:
        if n > start and lv <= level:
            end = n - 1
            break
    return lines[start - 1:end], start


# ---------------------------------------------------------------- the wiki

class Wiki:
    def __init__(self, root):
        self.root = os.path.abspath(root)
        self.cfg = dict(DEFAULTS)
        cfg_path = os.path.join(self.root, "wiki.json")
        if os.path.isfile(cfg_path):
            try:
                user = json.loads(read_text(cfg_path))
            except ValueError as e:
                die(f"wiki.json does not parse: {e}")
            for k, v in user.items():
                if k == "tiers" and isinstance(v, dict):
                    tiers = dict(DEFAULTS["tiers"])
                    tiers.update({kk.lower(): vv for kk, vv in v.items()})
                    self.cfg["tiers"] = tiers
                else:
                    self.cfg[k] = v
        self._pages = None
        self._meta = {}
        self._text = {}
        self._names = None

    # -- files
    def first(self, key):
        """The first path of a config list that exists, else the first entry."""
        v = self.cfg.get(key)
        options = v if isinstance(v, list) else [v]
        for o in options:
            if o and os.path.exists(os.path.join(self.root, o)):
                return o.replace("\\", "/").rstrip("/")
        return (options[0] or "").replace("\\", "/").rstrip("/") if options else ""

    @property
    def pages(self):
        if self._pages is None:
            skip = set(self.cfg["skip"])
            found = []
            for d, dirs, files in os.walk(self.root):
                dirs[:] = sorted(x for x in dirs if x not in skip)
                rel = os.path.relpath(d, self.root).replace(os.sep, "/")
                for f in sorted(files):
                    if f.lower().endswith(".md"):
                        found.append(f if rel == "." else rel + "/" + f)
            self._pages = found
        return self._pages

    def has(self, path):
        return os.path.isfile(os.path.join(self.root, path))

    def text(self, path):
        if path not in self._text:
            self._text[path] = read_text(os.path.join(self.root, path))
        return self._text[path]

    def meta(self, path):
        """A page's frontmatter, from its first 8 KB (or the whole file when the block runs longer)."""
        if path not in self._meta:
            head = self._text.get(path) or read_text(os.path.join(self.root, path), 8192)
            if head.startswith("---") and head.find("\n---", 3) < 0:
                head = self.text(path)
            self._meta[path] = frontmatter(head)[0]
        return self._meta[path]

    def body(self, path):
        return frontmatter(self.text(path))[1]

    def body_offset(self, path):
        """How many lines the frontmatter takes, so a body line can be given as a file line."""
        text = self.text(path)
        return text.count("\n") - frontmatter(text)[1].count("\n")

    # -- what a page is
    def title(self, path):
        t = self.meta(path).get("title")
        if isinstance(t, str) and t.strip():
            return t.strip()
        return unnumber(os.path.basename(path)[:-3])

    def summary(self, path, width=110):
        m = self.meta(path)
        for key in ("summary", "description"):
            if isinstance(m.get(key), str) and m[key].strip():
                return clip(m[key].strip(), width)
        body = frontmatter(read_text(os.path.join(self.root, path), 6000))[1] if path not in self._text else self.body(path)
        inside = False
        for line in body.split("\n"):
            s = line.strip()
            if FENCE.match(s):
                inside = not inside
                continue
            if inside or not s or s[0] in "#|>-*<![" or s.startswith("---") or re.match(r"^\d+\.", s):
                continue
            s = plain(s)
            if len(s) > 20:
                return clip(s, width)
        return ""

    def tier(self, path):
        """(rank, label). Superseded and archived pages come last whatever folder they sit in."""
        m = self.meta(path)
        parts = [norm(p) for p in path.split("/")]
        status = str(m.get("status", "")).lower()
        if status in ("superseded", "retired", "archived", "deprecated") or m.get("superseded_by"):
            return 9, "superseded"
        if any(p in ("archive", "archived", "_archive") for p in parts[:-1]):
            return 9, "archive"
        if len(parts) == 1:
            return 0, "entry"
        t = self.cfg["tiers"].get(parts[0])
        return (int(t[0]), str(t[1])) if t else (5, "other")

    def is_ticket(self, path):
        folder = self.first("tickets")
        return path.startswith(folder + "/") and bool(re.match(self.cfg["ticket_id"], os.path.basename(path)[:-3]))

    def is_landing(self, path):
        stem = os.path.basename(path)[:-3]
        folder = os.path.basename(os.path.dirname(path))
        return norm(stem) in LANDING_STEMS or (folder and norm(stem) == norm(folder)) or bool(re.match(r"^0+[ ._-]", stem))

    def landing(self, folder):
        """The landing page of a folder ("" for the root), or None."""
        prefix = folder + "/" if folder else ""
        here = [p for p in self.pages if p.startswith(prefix) and "/" not in p[len(prefix):]]
        if not folder:
            for want in ("start-here", "readme", "index", "home"):
                for p in here:
                    if norm(p[:-3]) == want:
                        return p
            return None
        cands = [p for p in here if self.is_landing(p)]
        order = lambda p: (0 if re.match(r"^0+[ ._-]", os.path.basename(p)) else 1 if norm(os.path.basename(p)[:-3]) == norm(os.path.basename(folder)) else 2, p)
        return sorted(cands, key=order)[0] if cands else None

    # -- names and links
    @property
    def names(self):
        """{normalised name -> [paths]} from every page's file name and aliases."""
        if self._names is None:
            idx, stems = collections.defaultdict(list), collections.defaultdict(list)
            for p in self.pages:
                stem = norm(os.path.basename(p)[:-3])
                keys = {stem}
                stems[stem].append(p)
                for a in as_list(self.meta(p).get("aliases")):
                    keys.add(norm(a))
                for k in keys:
                    if k:
                        idx[k].append(p)
            self._names, self._stems = idx, stems
        return self._names

    def resolve(self, target, source=None):
        """('ok', path) | ('ambiguous', [paths]) | ('missing', []). It never guesses between two pages."""
        t = target.strip().replace("\\", "/")
        if t.lower().endswith(".md"):
            t = t[:-3]
        if not t:
            return "missing", []
        low = {p.lower(): p for p in self.pages}
        if "/" in t or t.startswith("."):
            tries = [t.lstrip("/")]
            if source:
                tries.insert(0, os.path.normpath(os.path.join(os.path.dirname(source), t)).replace(os.sep, "/"))
            for cand in tries:
                hit = low.get(cand.lower() + ".md")
                if hit:
                    return "ok", hit
            tail = "/" + t.lstrip("./").lower() + ".md"
            hits = [p for l, p in low.items() if ("/" + l).endswith(tail)]
            if not hits:
                # the same path with number prefixes left off each part
                want = "/".join(norm(x) for x in t.lstrip("./").split("/"))
                hits = [p for p in self.pages if ("/" + "/".join(norm(x) for x in p[:-3].split("/"))).endswith("/" + want)]
            if len(hits) == 1:
                return "ok", hits[0]
            return ("ambiguous", sorted(hits)) if hits else ("missing", [])
        hits = list(self.names.get(norm(t), []))
        if len(hits) > 1:
            real = [p for p in hits if self.tier(p)[1] != "template"]
            hits = real or hits
        if len(hits) > 1:
            # a page's own file name beats another page's alias for the same words
            own = [p for p in hits if p in self._stems.get(norm(t), [])]
            if len(own) == 1:
                hits = own
        if len(hits) > 1 and source:
            near = [p for p in hits if os.path.dirname(p) == os.path.dirname(source)]
            if len(near) == 1:
                hits = near
        if len(hits) == 1:
            return "ok", hits[0]
        return ("ambiguous", sorted(hits)) if hits else ("missing", [])

    def links(self, path, text=None):
        """[(status, path or candidates, target, heading, line)] for each link in a page's body."""
        body = self.body(path) if text is None else text
        offset = self.body_offset(path) if text is None else 0
        result = []
        for target, head, line in raw_links(body):
            status, hit = self.resolve(target, path)
            result.append((status, hit, target, head, line + offset))
        return result

    def need(self, name):
        """Resolve a name given on the command line, or stop with what it could mean."""
        name = name.split("#")[0]
        status, hit = self.resolve(name)
        if status == "ok":
            return hit
        if status == "ambiguous":
            die(f"'{name}' names {len(hit)} pages. Give the path:\n  " + "\n  ".join(hit))
        loose = sorted(p for k, ps in self.names.items() if norm(name) in k for p in ps)[:12]
        die(f"no page named '{name}'." + ("\nNames that hold it:\n  " + "\n  ".join(dict.fromkeys(loose)) if loose else ""))


def clip(s, width):
    s = re.sub(r"\s+", " ", s)
    return s if len(s) <= width else s[: width - 1].rstrip() + "…"


def find_root(arg):
    if arg:
        return arg
    if os.environ.get("WIKI_ROOT"):
        return os.environ["WIKI_ROOT"]
    d = os.path.abspath(os.getcwd())
    while True:
        if os.path.isfile(os.path.join(d, "wiki.json")) or os.path.isfile(os.path.join(d, "START-HERE.md")):
            return d
        up = os.path.dirname(d)
        if up == d:
            break
        d = up
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if os.path.isfile(os.path.join(here, "START-HERE.md")) or os.path.isfile(os.path.join(here, "wiki.json")):
        return here
    die("no wiki found: run inside one (a folder holding START-HERE.md or wiki.json), or pass --root")


# ---------------------------------------------------------------- map / open / links / walk

def cmd_map(w, a):
    base = (a.folder or "").replace("\\", "/").strip("/")
    if base and not os.path.isdir(os.path.join(w.root, base)):
        hits = sorted({os.path.dirname(p) for p in w.pages if norm(os.path.basename(os.path.dirname(p))) == norm(base)})
        if len(hits) != 1:
            die(f"no folder '{base}'" + (": " + ", ".join(hits) if hits else ""))
        base = hits[0]
    below = collections.Counter()
    direct = collections.defaultdict(list)
    for p in w.pages:
        d = os.path.dirname(p)
        direct[d].append(p)
        parts = d.split("/") if d else []
        for i in range(len(parts) + 1):
            below["/".join(parts[:i])] += 1
    folders = sorted(k for k in below if k == base or k.startswith(base + "/") or not base)
    depth0 = base.count("/") + 1 if base else 0
    out(f"{base or '.'}/  {below[base]} pages")
    land = w.landing(base)
    out(f"  landing: {land} · {w.summary(land)}" if land else "  landing: NONE")
    for f in folders:
        if f == base:
            continue
        depth = f.count("/") + 1 - depth0
        if depth > a.depth:
            continue
        land = w.landing(f)
        note = f"{os.path.basename(land)} · {w.summary(land, 90)}" if land else "NO LANDING PAGE"
        out(f"{'  ' * depth}{os.path.basename(f)}/  {below[f]} pages · {note}")
    here = [p for p in direct.get(base, []) if p != w.landing(base)]
    if here and (a.pages or base):
        shown = here[: a.n]
        out(f"\npages in {base or '.'}/ ({len(here)}):")
        for p in shown:
            out(f"  {os.path.basename(p)[:-3]} · {w.summary(p, 90)}")
        if len(here) > len(shown):
            out(f"  … {len(here) - len(shown)} more (-n {len(here)} lists them all)")
    return 0


def page_header(w, path):
    m = w.meta(path)
    bits = [w.tier(path)[1]]
    for key in ("status", "updated"):
        if isinstance(m.get(key), str) and m[key]:
            bits.append(f"{key} {m[key]}")
    n = w.text(path).count("\n") + 1
    out(f"{path}\n  {w.title(path)} · {' · '.join(bits)} · {n} lines")


def cmd_open(w, a):
    name, _, want = a.page.partition("#")
    path = w.need(name)
    text = w.text(path)
    page_header(w, path)
    if want:
        lines, start = section(text, want)
        if lines is None:
            out(f"  no section '{want}'. Its sections:")
            for lv, t, n in headings(text):
                out(f"  L{n:<5}{'  ' * (lv - 1)}{t}")
            return 1
        out(f"  section '{plain(lines[0].lstrip('# '))}' · lines {start} to {start + len(lines) - 1}\n")
        out("\n".join(lines).rstrip())
        return 0
    lines = text.split("\n")
    if a.full or len(lines) <= a.short:
        out("")
        out(text.rstrip())
        return 0
    heads = headings(text)
    out("\noutline (open one with page#heading):")
    for i, (lv, t, n) in enumerate(heads):
        nxt = next((h[2] for h in heads[i + 1:] if h[0] <= lv), len(lines) + 1)
        out(f"  L{n:<5}{'  ' * (lv - 1)}{clip(plain(t), 80)}  ({nxt - n} lines)")
    body = w.body(path).split("\n")
    lede = []
    for line in body:
        if line.startswith("#") and lede:
            break
        if line.strip() and not line.startswith("#"):
            lede.append(line)
        if len(lede) >= 8:
            break
    if lede:
        out("\nopens with:")
        for line in lede:
            out("  " + clip(line, 200))
    return 0


def cmd_links(w, a):
    path = w.need(a.page)
    page_header(w, path)
    if a.back:
        keys = {norm(os.path.basename(path)[:-3])} | {norm(x) for x in as_list(w.meta(path).get("aliases"))}
        keys |= {os.path.basename(path)[:-3].lower(), path[:-3].lower()}
        keys = {k for k in keys if k}
        hits = []
        for p in w.pages:
            if p == path:
                continue
            low = w.text(p).lower()
            if not any(k in low for k in keys):
                continue
            lines = [ln for st, hit, _, _, ln in w.links(p) if st == "ok" and hit == path]
            if lines:
                hits.append((w.tier(p), p, lines))
        tickets = [h for h in hits if w.is_ticket(h[1])]
        pages = [h for h in hits if not w.is_ticket(h[1])]
        out(f"\nlinked from {len(pages)} pages and {len(tickets)} tickets:")
        for (rank, label), p, lines in sorted(pages):
            out(f"  [{label}] {p}:{lines[0]} · {w.title(p)}")
        if tickets:
            ids = sorted((os.path.basename(p)[:-3] for _, p, _ in tickets), key=id_key)
            shown = ids if a.tickets else ids[-15:]
            out(f"  tickets{'' if a.tickets else ' (newest 15, --tickets for all)'}: " + ", ".join(shown))
        return 0
    seen, rows, bad = {}, [], []
    for status, hit, target, head, line in w.links(path):
        if status == "ok":
            if hit not in seen:
                seen[hit] = line
                rows.append((hit, head, line))
        else:
            bad.append((status, target, hit, line))
    pages = [r for r in rows if not w.is_ticket(r[0])]
    tickets = [r for r in rows if w.is_ticket(r[0])]
    out(f"\nlinks to {len(pages)} pages and {len(tickets)} tickets:")
    for hit, head, line in pages:
        out(f"  L{line:<5}[{w.tier(hit)[1]}] {hit}{'#' + head if head else ''} · {w.summary(hit, 80)}")
    if tickets:
        out("  tickets: " + ", ".join(os.path.basename(t[0])[:-3] for t in tickets[:40]) + (" …" if len(tickets) > 40 else ""))
    for status, target, hit, line in bad:
        out(f"  L{line:<5}{status.upper()} [[{target}]]" + (": " + ", ".join(hit[:4]) if hit else ""))
    return 0


def cmd_walk(w, a):
    start = w.need(a.page)
    seen = {start}
    out(f"{start} · {w.title(start)} · {w.summary(start, 90)}")
    frontier, shown = [(start, 0)], 0
    while frontier:
        path, depth = frontier.pop(0)
        if depth >= a.depth:
            continue
        for status, hit, _, _, _ in w.links(path):
            if status != "ok" or hit in seen:
                continue
            if w.is_ticket(hit) and not a.tickets:
                continue
            seen.add(hit)
            shown += 1
            if shown > a.n:
                out(f"… stopped at {a.n} pages (-n raises it)")
                return 0
            out(f"{'  ' * (depth + 1)}[{w.tier(hit)[1]}] {hit} · {w.summary(hit, 80)}")
            frontier.append((hit, depth + 1))
    return 0


# ---------------------------------------------------------------- find / rows / ruling

def cmd_find(w, a):
    words = [x.lower() for x in a.words]
    scope = (a.inside or "").replace("\\", "/").strip("/")
    results = collections.defaultdict(list)
    for p in w.pages:
        if scope and not p.lower().startswith(scope.lower() + "/"):
            continue
        ticket = w.is_ticket(p)
        if ticket and a.no_tickets:
            continue
        text = w.text(p)
        low = text.lower()
        if not all(x in low for x in words):
            continue
        m = w.meta(p)
        names = " ".join([os.path.basename(p)[:-3], w.title(p)] + as_list(m.get("aliases"))).lower()
        score, where = 0, None
        if all(x in names for x in words):
            score += 100
        score += 15 * sum(1 for x in words if x in names)
        best_head = None
        for lv, t, n in headings(text):
            if all(x in t.lower() for x in words):
                best_head = (n, t)
                score += 30
                break
        hits = [(n, line) for n, line in enumerate(text.split("\n"), 1) if all(x in line.lower() for x in words)]
        score += min(len(hits), 10) * 3
        if best_head:
            where = f"L{best_head[0]} {clip(plain(best_head[1]), 90)}"
        elif hits:
            where = f"L{hits[0][0]} {clip(plain(hits[0][1]), 110)}"
        else:
            where = "the words are on different lines"
            score += 1
        results[w.tier(p)].append((-score, p, where, len(hits)))
    total = sum(len(v) for v in results.values())
    if not total:
        out(f"0 pages hold: {' '.join(a.words)}")
        vocab = w.first("vocabulary")
        if vocab and w.has(vocab):
            rows = [l for l in w.text(vocab).split("\n") if l.startswith("|") and any(x in l.lower() for x in words)]
            if rows:
                out(f"{vocab} has the word under another name:")
                for r in rows[:6]:
                    out("  " + clip(r, 200))
        out("An empty search proves nothing: try the other word, walk from the landing page (map, open), then read the code.")
        return 1
    out(f"{total} pages hold: {' '.join(a.words)}" + (f" (in {scope}/)" if scope else ""))
    for tier in sorted(results):
        rows = sorted(results[tier])
        out(f"\n[{tier[1]}] {len(rows)}")
        for neg, p, where, n in rows[: a.n]:
            out(f"  {p} · {clip(w.title(p), 60)}\n      {where}" + (f"  (+{n - 1} more lines)" if n > 1 else ""))
        if len(rows) > a.n:
            out(f"  … {len(rows) - a.n} more in this tier (-n raises it, --in <folder> narrows it)")
    return 0


def cmd_rows(w, a):
    path = w.need(a.page)
    words = [x.lower() for x in a.words]
    lines = w.text(path).split("\n")
    header, shown = None, 0
    for n, line in enumerate(lines, 1):
        if not line.startswith("|"):
            header = None
            continue
        if header is None:
            header = (n, line)
            printed = False
            continue
        if re.match(r"^\|[\s:|-]+\|?\s*$", line):
            continue
        if all(x in line.lower() for x in words):
            if not printed:
                out(f"{path}:{header[0]}\n  {clip(header[1], 300)}")
                printed = True
            out(f"  L{n} {clip(line, a.width)}")
            shown += 1
    if not shown:
        out(f"no table row of {path} holds: {' '.join(a.words)}")
        return 1
    return 0


ENTRY = re.compile(r"^(?:#{1,4}\s+|\*\*)([A-Z]{1,6}-\d+)\b")


def decision_entries(w):
    """[(id, first line number, [lines])] of the decisions log, split at each entry head."""
    path = w.first("decisions")
    if not path or not w.has(path):
        die("no decisions log found (wiki.json: decisions)")
    entries, cur = [], None
    for n, line in enumerate(w.text(path).split("\n"), 1):
        m = ENTRY.match(line)
        if m:
            cur = (m.group(1), n, [line])
            entries.append(cur)
        elif cur and re.match(r"^#{1,2}\s", line) and not ENTRY.match(line):
            cur = None
        elif cur:
            cur[2].append(line)
    return path, entries


def cmd_ruling(w, a):
    path, entries = decision_entries(w)
    query = " ".join(a.query)
    by_id = {e[0].upper(): e for e in entries}
    if re.match(r"^[A-Za-z]{1,6}-\d+$", query):
        e = by_id.get(query.upper())
        if not e:
            die(f"{path} has no {query.upper()} (it holds {len(entries)} entries)", 1)
        out(f"{path}:{e[1]}")
        out("\n".join(e[2]).rstrip())
        later = [o[0] for o in entries if o is not e and re.search(r"\b" + re.escape(e[0]) + r"\b", "\n".join(o[2]))]
        if later:
            out(f"\nnamed by: {', '.join(later[:20])}" + (" …" if len(later) > 20 else ""))
        return 0
    words = [x.lower() for x in a.query]
    hits = []
    for e in entries:
        text = "\n".join(e[2])
        low = text.lower()
        if all(x in low for x in words):
            head = e[2][0].lower()
            hits.append((-(sum(3 for x in words if x in head) + sum(low.count(x) for x in words)), e))
    if not hits:
        out(f"no entry of {path} holds: {query} ({len(entries)} entries read)")
        return 1
    out(f"{len(hits)} of {len(entries)} entries in {path} hold: {query}")
    for _, e in sorted(hits, key=lambda h: (h[0], -h[1][1]))[: a.n]:
        text = "\n".join(e[2])
        mark = " [SUPERSEDED]" if re.search(r"\[SUPERSEDED BY", text, re.I) else ""
        out(f"\n{e[0]}{mark} · {path}:{e[1]}\n  {clip(plain(e[2][0]), a.width)}")
    if len(hits) > a.n:
        out(f"\n… {len(hits) - a.n} more (-n raises it). Read one in full: ruling <id>")
    return 0


# ---------------------------------------------------------------- tickets

def id_key(tid):
    m = re.match(r"^(.*?)(\d+)$", tid)
    return (m.group(1), int(m.group(2))) if m else (tid, 0)


TICKET_KEYS = ("id", "title", "status", "type", "size", "priority", "updated", "system", "repo", "assignee", "epic")


def created_dates(w, folder):
    """{file name -> date first committed}, from one git call. Empty outside git."""
    try:
        res = subprocess.run(["git", "-C", w.root, "log", "--diff-filter=A", "--name-only", "--format=@%as", "--", folder],
                             capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    except (OSError, subprocess.SubprocessError):
        return {}
    if res.returncode != 0:
        return {}
    dates, day = {}, ""
    for line in res.stdout.split("\n"):
        if line.startswith("@"):
            day = line[1:].strip()
        elif line.strip():
            dates[os.path.basename(line.strip())] = day  # the log runs newest first, so the oldest add wins
    return dates


def load_tickets(w, with_created=False):
    folder = w.first("tickets")
    closed = {c.lower() for c in w.cfg["closed"]}
    pat = re.compile(w.cfg["ticket_id"])
    full = os.path.join(w.root, folder)
    if not os.path.isdir(full):
        die(f"no tickets folder at {folder}/ (wiki.json: tickets)")
    created = created_dates(w, folder) if with_created else {}
    rows = []
    for f in os.listdir(full):
        if not f.lower().endswith(".md") or not pat.match(f[:-3]):
            continue
        path = folder + "/" + f
        m = w.meta(path)
        row = {k: (m.get(k) if isinstance(m.get(k), str) else "") for k in TICKET_KEYS}
        row["id"] = row["id"] or f[:-3]
        row["title"] = row["title"] or f[:-3]
        row["status"] = (row["status"] or "none").lower()
        row["priority"] = row["priority"].lower()
        row["system_link"] = link_target(row["system"])
        row["system"] = system_name(row["system"])
        row["tags"] = [t for t in as_list(m.get("tags")) if t.lower() != "ticket"]
        row["part_of"] = ", ".join(plain(x) for x in as_list(m.get("part_of")))
        row["open"] = row["status"] not in closed
        row["path"] = path
        first = ""
        for key in ("created", "opened", "raised", "intake"):
            v = m.get(key)
            if isinstance(v, str) and re.match(r"^\d{4}-\d{2}-\d{2}", v):
                first = v[:10]
                break
        row["created"] = first or created.get(f, "")
        row["_meta"] = m
        rows.append(row)
    return rows


def ticket_filter(rows, a):
    def has(values, got):
        return not values or got.lower() in {v.lower() for v in values}
    # "-p P0,P1" and "-p P0 P1" mean the same thing
    for name in ("status", "priority", "type", "repo", "system", "tag"):
        got = getattr(a, name, None)
        if got:
            setattr(a, name, [x for v in got for x in v.split(",") if x])
    keep = []
    for r in rows:
        if a.status:
            want = {s.lower() for s in a.status}
            if not (("open" in want and r["open"]) or ("closed" in want and not r["open"]) or r["status"] in want):
                continue
        elif not a.all and not r["open"]:
            continue
        if not has(a.priority, r["priority"]) or not has(a.type, r["type"]) or not has(a.repo, r["repo"]):
            continue
        if a.system and not any(s.lower() in r["system"].lower() for s in a.system):
            continue
        if a.tag and not all(any(t.lower() == x.lower() for x in r["tags"]) for t in a.tag):
            continue
        if a.assignee and a.assignee.lower() not in r["assignee"].lower():
            continue
        if a.part_of and a.part_of.upper() not in [x.strip().upper() for x in r["part_of"].split(",")]:
            continue
        if a.grep and not all(x.lower() in r["title"].lower() for x in a.grep):
            continue
        day = r[a.date] or ""
        if a.since and day < a.since:
            continue
        if a.before and (not day or day >= a.before):
            continue
        if a.ids:
            lo, _, hi = a.ids.partition("-")
            n = id_key(r["id"])[1]
            if not (int(lo) <= n <= int(hi or lo)):
                continue
        keep.append(r)
    return keep


def since_value(v):
    """`30d`, `8w` or a date -> a date string."""
    if not v:
        return None
    m = re.match(r"^(\d+)([dw])$", v)
    if m:
        days = int(m.group(1)) * (7 if m.group(2) == "w" else 1)
        return (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", v):
        die(f"a date is YYYY-MM-DD, or 30d, or 8w: got {v}")
    return v


PRI_ORDER = {"p0": 0, "p1": 1, "p2": 2, "p3": 3, "p4": 4}


def cmd_tickets(w, a):
    a.since, a.before = since_value(a.since), since_value(a.before)
    rows = load_tickets(w, with_created=(a.date == "created" and (a.since or a.before)) or a.sort == "created")
    keep = ticket_filter(rows, a)
    if a.count_by:
        keys = [k.strip() for k in a.count_by.split(",")]
        tally = collections.Counter()
        for r in keep:
            vals = []
            for k in keys:
                v = r.get(k)
                vals.append((", ".join(v) if isinstance(v, list) else (v or "(none)")))
            tally[tuple(vals)] += 1
        out(f"{len(keep)} tickets by {', '.join(keys)}:")
        for vals, n in sorted(tally.items(), key=lambda kv: (-kv[1], kv[0])):
            out(f"  {n:5d}  {' · '.join(vals)}")
        return 0
    if a.sort == "priority":
        keep.sort(key=lambda r: (PRI_ORDER.get(r["priority"], 9), id_key(r["id"])))
    elif a.sort == "id":
        keep.sort(key=lambda r: id_key(r["id"]))
    else:
        keep.sort(key=lambda r: (r[a.sort] or "", id_key(r["id"])), reverse=True)
    if a.json:
        out(json.dumps([{k: v for k, v in r.items() if not k.startswith("_")} for r in keep], indent=1))
        return 0
    open_n = sum(1 for r in rows if r["open"])
    out(f"{len(keep)} of {len(rows)} tickets match ({open_n} open in all)")
    for r in keep[: a.n]:
        tags = (" [" + ", ".join(r["tags"][:4]) + "]") if a.tags else ""
        out(f"{r['id']:<9} {r['priority'] or '--':<3} {r['status']:<12} {r['type'] or '-':<9} {r[a.date if a.date == 'created' and r['created'] else 'updated'] or '----------'} {clip(r['title'], 90)}{tags}")
    if len(keep) > a.n:
        out(f"… {len(keep) - a.n} more (-n {len(keep)} lists them all; --count-by status,priority counts them)")
    return 0


# "2026-01-01 16:21  handle  lane  session=… | worktree=…" is the method's form; the older ones still match
LANE = re.compile(r"\[LANE\]|^\s*-?\s*\*{0,2}lane\b|\blane\s+session=", re.I)


def cmd_ticket(w, a):
    folder = w.first("tickets")
    path = f"{folder}/{a.id.upper()}.md"
    if not w.has(path):
        path = w.need(a.id)
    m = w.meta(path)
    out(f"{path}\n  {w.title(path)}")
    bits = [f"{k} {system_name(m[k]) if k == 'system' else m[k]}" for k in ("status", "type", "size", "priority", "system", "repo", "updated", "assignee") if isinstance(m.get(k), str) and m[k]]
    out("  " + " · ".join(bits))
    for key in ("tags", "part_of", "depends_on", "epic", "superseded_by"):
        v = as_list(m.get(key))
        if v:
            out(f"  {key}: {', '.join(plain(x) for x in v)}")
    text = w.text(path)
    lanes = [(n, l) for n, l in enumerate(text.split("\n"), 1) if LANE.search(l)]
    if lanes:
        out(f"\nwhere its work is (newest lane line, L{lanes[-1][0]}):\n  {clip(lanes[-1][1].strip(), 600)}")
    lines = text.split("\n")
    heads = headings(text)
    out("\nsections:")
    for i, (lv, t, n) in enumerate(heads):
        nxt = next((h[2] for h in heads[i + 1:] if h[0] <= lv), len(lines) + 1)
        if lv <= 3:
            out(f"  L{n:<5}{'  ' * (lv - 1)}{clip(plain(t), 80)}  ({nxt - n} lines)")
    pages, tickets = [], []
    for status, hit, _, _, _ in w.links(path):
        if status == "ok" and hit != path:
            (tickets if w.is_ticket(hit) else pages).append(hit)
    pages, tickets = list(dict.fromkeys(pages)), list(dict.fromkeys(tickets))
    if pages:
        out(f"\nlinks {len(pages)} pages:")
        for p in pages[:25]:
            out(f"  [{w.tier(p)[1]}] {p}")
    if tickets:
        out("links tickets: " + ", ".join(os.path.basename(t)[:-3] for t in tickets[:30]) + (" …" if len(tickets) > 30 else ""))
    return 0


def cmd_next_id(w, a):
    rows = load_tickets(w)
    by_prefix = collections.defaultdict(int)
    for r in rows:
        prefix, n = id_key(r["id"])
        by_prefix[prefix] = max(by_prefix[prefix], n)
    if not by_prefix:
        key = ""
        try:
            with io.open(os.path.join(w.root, ".ken", "knowledge.json"), encoding="utf-8") as fh:
                key = str(json.load(fh).get("key") or "")
        except (OSError, ValueError):
            pass
        out(f"{key}-001" if key and "{" not in key else "no tickets yet: start at 001")
        return 0
    prefix = max(by_prefix, key=lambda k: sum(1 for r in rows if r["id"].startswith(k)))
    width = max((len(re.sub(r"\D", "", r["id"].split("-")[-1])) for r in rows if r["id"].startswith(prefix)), default=3)
    out(f"{prefix}{by_prefix[prefix] + 1:0{width}d}")
    out(f"(the highest {prefix} id here is {by_prefix[prefix]}. Fetch first: another branch may hold a newer one.)", )
    return 0


# ---------------------------------------------------------------- reading

def cmd_reading(w, a):
    folder = w.first("tickets")
    if a.file:
        text, self_path = read_text(a.file), ""
        if not text:
            die(f"cannot read {a.file}")
    else:
        self_path = f"{folder}/{a.id.upper()}.md"
        if not w.has(self_path):
            die(f"{self_path} not found")
        text = w.text(self_path)
    meta, body = frontmatter(text)
    tid = str(meta.get("id") or (a.id or "?")).strip()
    items, gaps, notes, kinds, unmapped = {}, [], [], [], []

    def add(status, hit, target, head, required, reason, where):
        if status != "ok":
            gaps.append(f"[[{target}{'#' + head if head else ''}]] {status} (in {where})" + (": " + ", ".join(hit[:4]) if hit else ""))
            return
        if hit == self_path:
            return
        it = items.setdefault(hit, {"required": False, "reasons": [], "sections": [], "whole": False})
        it["required"] = it["required"] or required
        if reason not in it["reasons"]:
            it["reasons"].append(reason)
        if head:
            if section(w.text(hit), head)[0] is None:
                gaps.append(f"[[{target}#{head}]] no such section (in {where})")
            if head not in it["sections"]:
                it["sections"].append(head)
        elif required:
            it["whole"] = True

    def add_links(source, chunk, required_pages, reason, tickets_required=False):
        for target, head, _ in raw_links(chunk):
            status, hit = w.resolve(target, source)
            is_t = status == "ok" and w.is_ticket(hit)
            add(status, hit, target, head, required_pages and (tickets_required or not is_t), reason, source)

    def add_paths(source, chunk, reason):
        for m in re.finditer(r"`([^`\n]+\.md)`", chunk):  # a page named by its path in backticks
            status, hit = w.resolve(m.group(1), source)
            if status == "ok":
                add(status, hit, m.group(1), "", True, reason, source)

    # 1. always: the kinds index's "Every ticket" list, and its code list when the ticket's repo is a code repo
    kinds_dir = w.first("kinds")
    index = w.landing(kinds_dir) if kinds_dir else None
    if not index:
        notes.append(f"no work-kinds index under {kinds_dir or 'Reference/Tags'}: no always list and no kinds")
    else:
        imeta, itext = w.meta(index), w.text(index)
        lines, _ = section(itext, "Every ticket")
        if lines:
            add_links(index, "\n".join(lines), True, "always")
            add_paths(index, "\n".join(lines), "always")
        repo = str(meta.get("repo", "")).strip().lower()
        if repo and repo in [c.lower() for c in as_list(imeta.get("code_repos"))]:
            lines, _ = section(itext, "Tickets that change code")
            if lines:
                add_links(index, "\n".join(lines), True, f"repo: {repo}")
                add_paths(index, "\n".join(lines), f"repo: {repo}")
    # 2. kinds: each tag and the system: value, through the kind pages' names and also: lines
    claims, kind_pages = collections.defaultdict(set), {}
    if kinds_dir:
        for p in w.pages:
            if not p.startswith(kinds_dir + "/") or p == index or p.count("/") != kinds_dir.count("/") + 1:
                continue
            m = w.meta(p)
            kind = str(m.get("tag") or re.sub(r"^tag-", "", norm(os.path.basename(p)[:-3]))).strip()
            kind_pages[kind] = p
            for name in [kind] + as_list(m.get("also")):
                claims[name.strip().lower()].add(kind)
    conflicts = sorted((n, sorted(k)) for n, k in claims.items() if len(k) > 1)
    tags = [(t, t) for t in as_list(meta.get("tags")) if t.lower() != "ticket"]
    system_raw = meta.get("system") if isinstance(meta.get("system"), str) else ""
    system = system_name(system_raw)
    if system.strip():
        tags.append((system.strip(), f"system: {system.strip()}"))
    for key, label in tags:
        owners = claims.get(key.lower(), set())
        if len(owners) != 1:
            unmapped.append(label)
            continue
        kind = next(iter(owners))
        if kind in kinds:
            continue
        kinds.append(kind)
        kp = kind_pages[kind]
        add("ok", kp, kp, "", True, f"kind {kind} (from {label})", kp)
        lines, _ = section(w.text(kp), "Required")
        if lines:
            add_links(kp, "\n".join(lines), True, f"kind {kind}", tickets_required=True)
            add_paths(kp, "\n".join(lines), f"kind {kind}")
    # 2b. the system page itself: the one page under the systems folder whose name holds the system's word
    if system.strip() and not a.no_system:
        sys_dir = w.first("systems")
        word = norm(system)
        cands = []
        if link_target(system_raw):
            status, hit = w.resolve(link_target(system_raw), self_path or None)
            cands = [hit] if status == "ok" else []
        if not cands:
            cands = [p for p in w.pages if sys_dir and p.startswith(sys_dir + "/")
                     and word in re.split(r"[\s_-]+", norm(os.path.basename(p)[:-3]))]
            # a system that has grown into a folder is named by its landing page
            landing = [p for p in cands if w.is_landing(p)]
            if len(cands) > 1 and len(landing) == 1:
                cands = landing
        if len(cands) == 1:
            add("ok", cands[0], cands[0], "", True, f"system page (system: {system.strip()})", "the ticket")
        elif sys_dir and os.path.isdir(os.path.join(w.root, sys_dir)):
            notes.append(f"system: {system.strip()} names {'no page' if not cands else str(len(cands)) + ' pages'} under {sys_dir}/"
                         + (": " + ", ".join(os.path.basename(c)[:-3] for c in cands[:5]) if cands else ""))
    # 3. part_of, up to the root
    chain, seen, parent = [], {self_path}, as_list(meta.get("part_of"))
    while parent:
        refs = raw_links(parent[0]) or [(parent[0], "", 0)]
        status, hit = w.resolve(refs[0][0])
        if status != "ok":
            add(status, hit, refs[0][0], "", True, "part_of", "the ticket")
            break
        if hit in seen:
            notes.append(f"part_of cycle at {hit}; the walk stops there")
            break
        seen.add(hit)
        add("ok", hit, hit, "", True, "part_of" if not chain else f"part_of (level {len(chain) + 1})", "the ticket")
        chain.append(hit)
        parent = as_list(w.meta(hit).get("part_of"))
    # 4. feature status rows naming the ticket or a parent
    fs = w.first("feature_status")
    ids = [tid] + [os.path.basename(p)[:-3] for p in chain]
    rows = 0
    if fs and w.has(fs):
        pat = re.compile(r"(?<![\w-])(" + "|".join(re.escape(i) for i in ids) + r")(?![\w-]|\.\d)")
        for line in w.text(fs).split("\n"):
            if not line.startswith("|") or not pat.search(line):
                continue
            cells = re.split(r"(?<!\\)\|", line.strip())
            cells = cells[1:-1] if len(cells) > 2 else cells
            if len(cells) < 2:
                continue
            rows += 1
            add_links(fs, cells[-1], True, f"feature row: {clip(plain(cells[0]), 50)}")
        if not rows:
            notes.append(f"no row of {fs} names this ticket or a parent; find the feature's page by hand (map, find)")
    # 5. links in the ticket's own body, above its kickoff
    m = re.search(r"^##\s+(Kickoff\b|Thread\s*$)", body, re.M | re.I)
    add_links(self_path or "tickets/draft.md", body[: m.start()] if m else body, True, "linked from the ticket")

    required = [(p, it) for p, it in items.items() if it["required"]]
    printed = [(p, it) for p, it in items.items() if not it["required"]]
    if a.json:
        out(json.dumps({"ticket": tid, "kinds": kinds, "unmapped": unmapped, "gaps": gaps, "notes": notes,
                        "required": [{"path": p, "reasons": it["reasons"], "sections": [] if it["whole"] else it["sections"]} for p, it in required],
                        "printed": [{"path": p, "reasons": it["reasons"]} for p, it in printed]}, indent=1))
        return 0
    out(f"reading {tid}")
    out(f"kinds: {', '.join(kinds) or 'NONE'}" + (f"   unmapped: {', '.join(unmapped)}" if unmapped else ""))
    out(f"\nREQUIRED ({len(required)}): read each before the kickoff is written")
    for p, it in required:
        secs = "" if it["whole"] or not it["sections"] else "  sections: " + "; ".join("#" + s for s in it["sections"])
        out(f"  {p}{secs}   <- {'; '.join(it['reasons'])}")
    if printed:
        out(f"\nLINKED TICKETS, not required ({len(printed)})")
        for p, it in printed:
            out(f"  {os.path.basename(p)[:-3]}   <- {'; '.join(it['reasons'])}")
    if gaps or conflicts:
        out("\nFINDINGS")
        for g in gaps:
            out("  " + g)
        for name, ks in conflicts:
            out(f"  the name '{name}' is claimed by kinds {', '.join(ks)}: it maps to neither")
    for n in notes:
        out("note: " + n)
    return 0


# ---------------------------------------------------------------- check

def cmd_check(w, a):
    direct = collections.defaultdict(list)
    subdirs = collections.defaultdict(set)
    for p in w.pages:
        d = os.path.dirname(p)
        direct[d].append(p)
        parts = d.split("/") if d else []
        for i in range(len(parts)):
            subdirs["/".join(parts[:i])].add(parts[i])
    tickets_dir = w.first("tickets")
    findings = collections.OrderedDict()

    no_landing = sorted(((len(v), d) for d, v in direct.items() if d and d != tickets_dir and not w.landing(d)), reverse=True)
    findings["folders with pages and no landing page"] = [f"{n:4d} pages  {d}/" for n, d in no_landing]

    crowded = sorted(((len(v), d) for d, v in direct.items() if d != tickets_dir and len(v) > w.cfg["crowded_folder"]), reverse=True)
    findings[f"folders holding more than {w.cfg['crowded_folder']} pages directly"] = [f"{n:4d} pages  {d or '.'}/" for n, d in crowded]

    long_pages, markers, ambiguous_links, broken = [], [], collections.Counter(), collections.Counter()
    for p in w.pages:
        text = w.text(p)
        n = text.count("\n") + 1
        if n > w.cfg["long_page"] and not w.is_ticket(p):
            long_pages.append((n, p))
        if re.search(r"^(<{7} |={7}$|>{7} )", text, re.M):
            markers.append(p)
        if a.links and p.split("/")[0].lower() != "templates":
            # a blank's links are placeholders, and so is a link still inside {{ }}
            for status, hit, target, _, _ in w.links(p, PLACEHOLDER.sub("", w.body(p))):
                if status == "missing":
                    broken[target] += 1
                elif status == "ambiguous":
                    ambiguous_links[target] += 1
    long_pages.sort(reverse=True)
    findings[f"pages over {w.cfg['long_page']} lines (tickets left out)"] = [f"{n:5d} lines  {p}" for n, p in long_pages]
    findings["files holding merge markers"] = markers

    # a landing page's name (index, readme) repeats in every folder on purpose
    claimed = sorted(((len(set(v)), k) for k, v in w.names.items() if len(set(v)) > 1 and k not in LANDING_STEMS and "{{" not in k), reverse=True)
    findings["names claimed by more than one page"] = [f"{n:3d}x  {k}" for n, k in claimed]

    versions = [p for p in w.pages if not w.is_ticket(p) and re.search(r"(?:[ _-][vVrR]\d+(?:\.\d+)?|[ _-]\d{1,2})$", os.path.basename(p)[:-3]) and not re.search(r"\d{4}-\d{2}(?:-\d{2})?$", p[:-3])]
    findings["page names ending in a version (v2, R3, -2)"] = versions

    odd = collections.Counter()
    if os.path.isdir(os.path.join(w.root, tickets_dir)):
        for r in load_tickets(w):
            for key in ("status", "priority"):
                raw = r["_meta"].get(key)
                if isinstance(raw, str) and len(raw.split()) > 1:
                    odd[f"{key}: {clip(raw, 60)}"] += 1
            if not r["priority"]:
                odd["no priority"] += 1
    findings["ticket fields that do not parse as one word"] = [f"{n:4d}  {k}" for k, n in odd.most_common()]

    holding = []
    for p in w.pages:
        if p.split("/")[0].lower() == "templates":
            continue
        n = len(PLACEHOLDER.findall(w.text(p)))
        if n:
            holding.append((n, p))
    holding.sort(reverse=True)
    findings["pages still holding a {{placeholder}} (Templates left out)"] = [f"{n:4d}  {p}" for n, p in holding]

    if a.links:
        findings["links to a page that does not exist"] = [f"{n:3d}x  [[{t}]]" for t, n in broken.most_common()]
        findings["links to a name more than one page claims"] = [f"{n:3d}x  [[{t}]]" for t, n in ambiguous_links.most_common()]

    out(f"{w.root}\n{len(w.pages)} pages in {len(direct)} folders\n")
    for title, rows in findings.items():
        out(f"{len(rows):5d}  {title}")
    for title, rows in findings.items():
        if rows and not a.summary:
            out(f"\n== {title} ({len(rows)})")
            for r in rows[: a.n]:
                out("  " + r)
            if len(rows) > a.n:
                out(f"  … {len(rows) - a.n} more (-n raises it)")
    if not a.links:
        out("\n(links were not checked: add --links)")
    return 0


# ---------------------------------------------------------------- init

PLACEHOLDER = re.compile(r"\{\{[^{}\n]{1,200}\}\}")


def cmd_init(w, a):
    """Name a library laid down from the blank: fill the names, the key and today's date."""
    key = (a.key or "").strip().upper()
    if not re.fullmatch(r"[A-Z][A-Z0-9]{1,7}", key):
        die("--key is two to eight letters or digits, starting with a letter: CP, SR, OPS2")
    fills = {
        "{{workspace_name}}": a.name.strip(),
        "{{wiki_repo}}": (a.repo or os.path.basename(os.path.abspath(w.root))).strip(),
        "{{KEY}}": key,
        "{{date}}": a.date or datetime.date.today().isoformat(),
    }
    leave = {".git", "node_modules", "__pycache__", "_tools"}
    changed, left = [], []
    for d, dirs, files in os.walk(w.root):
        rel_dir = os.path.relpath(d, w.root).replace(os.sep, "/")
        dirs[:] = sorted(x for x in dirs if x not in leave and not (rel_dir == "." and x.lower() == "templates"))
        for f in sorted(files):
            if not f.lower().endswith((".md", ".json")):
                continue
            full = os.path.join(d, f)
            rel = os.path.relpath(full, w.root).replace(os.sep, "/")
            with io.open(full, encoding="utf-8", newline="") as fh:
                text = fh.read()
            new = text
            for k, v in fills.items():
                new = new.replace(k, v)
            if new != text:
                changed.append(rel)
                if not a.dry_run:
                    with io.open(full, "w", encoding="utf-8", newline="") as fh:
                        fh.write(new)
            n = len(PLACEHOLDER.findall(new))
            if n:
                left.append((n, rel))
    verb = "would fill" if a.dry_run else "filled"
    out(f"{verb} {len(changed)} files: name {fills['{{workspace_name}}']!r}, repo {fills['{{wiki_repo}}']!r}, key {key}, date {fills['{{date}}']}")
    for rel in changed:
        out("  " + rel)
    if left:
        out(f"\nstill to fill by a person, {sum(n for n, _ in left)} blanks in {len(left)} files (session zero does this):")
        for n, rel in sorted(left, reverse=True):
            out(f"  {n:3d}  {rel}")
    out("\nnext: open SESSION-ZERO.md" if os.path.exists(os.path.join(w.root, "SESSION-ZERO.md")) else "")
    return 0


# ---------------------------------------------------------------- board

BOARD_CSS = r"""
/* layout: a summary strip, a filter bar, then tickets grouped by month, newest first */
:root{--bg:#f6f8f8;--panel:#fff;--ink:#16211f;--soft:#56655f;--line:#d8e0dd;--accent:#0b7a75;--accent-ink:#fff;--chip:#e7eeec;--p0:#b3261e;--p1:#b45f06;--p2:#0b7a75;--p3:#6b7772;--warn:#8a5a00;--mono:ui-monospace,"Cascadia Mono","SF Mono",Consolas,monospace;--sans:"Segoe UI Variable Text","Segoe UI",system-ui,-apple-system,Roboto,Helvetica,Arial,sans-serif}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#0f1615;--panel:#161f1d;--ink:#e3ecea;--soft:#9aa9a4;--line:#2a3633;--accent:#4fc4bd;--accent-ink:#06201e;--chip:#22302d;--p0:#ff8a80;--p1:#f0b35a;--p2:#4fc4bd;--p3:#9aa9a4;--warn:#f0b35a;color-scheme:dark}}
:root[data-theme="dark"]{--bg:#0f1615;--panel:#161f1d;--ink:#e3ecea;--soft:#9aa9a4;--line:#2a3633;--accent:#4fc4bd;--accent-ink:#06201e;--chip:#22302d;--p0:#ff8a80;--p1:#f0b35a;--p2:#4fc4bd;--p3:#9aa9a4;--warn:#f0b35a;color-scheme:dark}
*{box-sizing:border-box}
body{background:var(--bg);color:var(--ink);font:14px/1.45 var(--sans);margin:0}
.wrap{max-width:1280px;margin:0 auto;padding-block:20px 48px;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px));display:flex;flex-direction:column;gap:16px}
h1{font-size:20px;margin:0;font-weight:650;letter-spacing:-.01em;text-wrap:balance}
.top{display:flex;gap:12px;align-items:baseline;flex-wrap:wrap;justify-content:space-between}
.meta{color:var(--soft);font-size:12.5px}
.grid{overflow-x:auto;background:var(--panel);border:1px solid var(--line);border-radius:6px}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
.matrix th,.matrix td{padding:6px 10px;text-align:right;border-bottom:1px solid var(--line);white-space:nowrap}
.matrix th:first-child,.matrix td:first-child{text-align:left}
.matrix tr:last-child td{border-bottom:0}
.matrix th{font-size:11.5px;text-transform:uppercase;letter-spacing:.05em;color:var(--soft);font-weight:600}
.matrix td button{font:inherit;color:inherit;background:none;border:0;padding:2px 6px;border-radius:4px;cursor:pointer;min-width:2.6em;text-align:right}
.matrix td button:hover{background:var(--chip)}
.matrix td button.zero{color:var(--line);cursor:default}
.bar{display:flex;gap:10px;flex-wrap:wrap;align-items:end}
.bar label{display:flex;flex-direction:column;gap:3px;font-size:11.5px;text-transform:uppercase;letter-spacing:.05em;color:var(--soft);font-weight:600;min-width:0}
.bar input,.bar select{font:14px var(--sans);color:var(--ink);background:var(--panel);border:1px solid var(--line);border-radius:5px;padding:6px 8px;min-width:0;max-width:100%}
.bar input[type=search]{width:16em}
.quick{display:flex;gap:4px;flex-wrap:wrap}
button.q{font:13px var(--sans);color:var(--ink);background:var(--panel);border:1px solid var(--line);border-radius:5px;padding:6px 10px;cursor:pointer}
button.q[aria-pressed=true]{background:var(--accent);color:var(--accent-ink);border-color:var(--accent)}
button:focus-visible,input:focus-visible,select:focus-visible,tr.t:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
.count{font-size:13px;color:var(--soft)}
.count b{color:var(--ink)}
.list th{position:sticky;top:env(safe-area-inset-top,0px);background:var(--panel);text-align:left;padding:7px 10px;font-size:11.5px;text-transform:uppercase;letter-spacing:.05em;color:var(--soft);border-bottom:1px solid var(--line);cursor:pointer;white-space:nowrap;user-select:none}
.list td{padding:6px 10px;border-bottom:1px solid var(--line);vertical-align:top}
.list tr.t{cursor:pointer}
.list tr.t:hover{background:var(--chip)}
.list tr.month td{background:var(--bg);font-weight:650;font-size:12.5px;color:var(--soft);padding-top:14px}
.id{font-family:var(--mono);font-size:12.5px;white-space:nowrap}
.title{min-width:16em}
.pri{font-family:var(--mono);font-weight:700;font-size:12.5px}
.p0{color:var(--p0)}.p1{color:var(--p1)}.p2{color:var(--p2)}.p3,.p4{color:var(--p3)}
.st{display:inline-block;padding:1px 7px;border-radius:999px;background:var(--chip);font-size:12px;white-space:nowrap}
.st.closed{color:var(--soft)}
.tag{display:inline-block;font-size:11.5px;color:var(--soft);margin-right:6px;white-space:nowrap}
.date{white-space:nowrap;color:var(--soft);font-size:12.5px}
tr.detail td{background:var(--bg);padding:10px 14px 14px}
.detail dl{display:grid;grid-template-columns:max-content 1fr;gap:4px 14px;margin:0}
.detail dt{color:var(--soft);font-size:11.5px;text-transform:uppercase;letter-spacing:.05em;padding-top:2px}
.detail dd{margin:0;min-width:0;overflow-wrap:anywhere}
.more{align-self:center}
@media (max-width:760px){.hide-s{display:none}.bar input[type=search]{width:100%}.bar label{flex:1 1 9em}}
"""

BOARD_JS = r"""
(async function(){
let DATA = window.__TICKETS__;
if(!DATA){ try{ DATA = await (await fetch('__DATAFILE__')).json(); }catch(e){ document.getElementById('count').textContent='The ticket data did not load.'; return; } }
const T = DATA.tickets, CLOSED = new Set(DATA.closed);
const $ = id => document.getElementById(id);
const esc = s => String(s==null?'':s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const uniq = k => [...new Set(T.flatMap(t => Array.isArray(t[k]) ? t[k] : [t[k]]).filter(Boolean))].sort();
const fill = (id, vals, all) => { $(id).innerHTML = '<option value="">'+all+'</option>' + vals.map(v => '<option>'+esc(v)+'</option>').join(''); };
fill('f-type', uniq('type'), 'Any'); fill('f-system', uniq('system'), 'Any'); fill('f-tag', uniq('tags'), 'Any');
fill('f-status', ['open','closed',...uniq('status')], 'Any'); fill('f-pri', uniq('priority'), 'Any');
const S = {status:'open', pri:'', type:'', system:'', tag:'', q:'', field:'created', since:'', sort:'date', dir:-1, shown:300, openId:null};
try{ Object.assign(S, JSON.parse(localStorage.getItem('wiki-board')||'{}'), {shown:300, openId:null}); }catch(e){}
const save = () => { try{ localStorage.setItem('wiki-board', JSON.stringify(S)); }catch(e){} };
const day = t => t[S.field] || t.updated || t.created || '';
const isOpen = t => !CLOSED.has(t.status);
function match(t, skip){
  if(skip!=='status' && S.status){ if(S.status==='open'){ if(!isOpen(t)) return false; } else if(S.status==='closed'){ if(isOpen(t)) return false; } else if(t.status!==S.status) return false; }
  if(skip!=='pri' && S.pri && t.priority!==S.pri) return false;
  if(S.type && t.type!==S.type) return false;
  if(S.system && t.system!==S.system) return false;
  if(S.tag && !t.tags.includes(S.tag)) return false;
  if(S.since && day(t) < S.since) return false;
  if(S.q){ const hay=(t.id+' '+t.title+' '+t.tags.join(' ')+' '+t.system+' '+t.assignee).toLowerCase(); for(const w of S.q.toLowerCase().split(/\s+/)) if(w && !hay.includes(w)) return false; }
  return true;
}
const PRI = ['p0','p1','p2','p3','p4',''];
function matrix(){
  const rows = T.filter(t => match(t,'status') && match(t,'pri'));
  const base = T.filter(t => { const s=S.status, p=S.pri; S.status=''; S.pri=''; const ok=match(t); S.status=s; S.pri=p; return ok; });
  const sts = [...new Set(base.map(t=>t.status))].sort((a,b)=> (CLOSED.has(a)-CLOSED.has(b)) || a.localeCompare(b));
  const n = (p,s) => base.filter(t => (t.priority||'')===p && t.status===s).length;
  let h = '<table class="matrix"><tr><th>Priority</th>'+sts.map(s=>'<th>'+esc(s)+'</th>').join('')+'<th>Open</th><th>All</th></tr>';
  for(const p of PRI){ const all = base.filter(t=>(t.priority||'')===p); if(!all.length) continue;
    h += '<tr><td class="pri '+(p||'p3')+'">'+(p?p.toUpperCase():'none')+'</td>'+sts.map(s=>{const c=n(p,s); return '<td><button '+(c?'':'class="zero" tabindex="-1" ')+'data-p="'+p+'" data-s="'+esc(s)+'">'+c+'</button></td>';}).join('')
      +'<td><button data-p="'+p+'" data-s="open">'+all.filter(isOpen).length+'</button></td><td><button data-p="'+p+'" data-s="">'+all.length+'</button></td></tr>'; }
  $('matrix').innerHTML = h+'</table>';
}
function render(){
  matrix();
  let rows = T.filter(t => match(t));
  const key = {date:day, id:t=>t.num, pri:t=>t.priority||'z', status:t=>t.status, title:t=>t.title.toLowerCase(), type:t=>t.type, size:t=>t.size}[S.sort] || day;
  rows.sort((a,b)=>{ const x=key(a), y=key(b); return (x<y?-1:x>y?1:b.num-a.num)*S.dir; });
  $('count').innerHTML = '<b>'+rows.length+'</b> of '+T.length+' tickets · '+rows.filter(isOpen).length+' open';
  let h='', month=null; const grouped = S.sort==='date';
  for(const t of rows.slice(0,S.shown)){
    const m = (day(t)||'undated').slice(0,7);
    if(grouped && m!==month){ month=m; const c = rows.filter(r => (day(r)||'undated').slice(0,7)===m).length; h += '<tr class="month"><td colspan="9">'+esc(m)+' · '+c+'</td></tr>'; }
    h += '<tr class="t" tabindex="0" data-id="'+esc(t.id)+'"><td class="id">'+esc(t.id)+'</td><td class="pri '+(t.priority||'p3')+'">'+esc((t.priority||'–').toUpperCase())+'</td><td><span class="st '+(isOpen(t)?'':'closed')+'">'+esc(t.status)+'</span></td><td class="title">'+esc(t.title)+'</td><td class="hide-s">'+esc(t.type)+'</td><td class="hide-s">'+esc(t.size)+'</td><td class="hide-s">'+esc(t.system)+'</td><td class="date">'+esc(t.created||'–')+'</td><td class="date hide-s">'+esc(t.updated||'–')+'</td></tr>';
    if(S.openId===t.id) h += '<tr class="detail"><td colspan="9"><dl>'
      + [['Tags', t.tags.map(x=>'<span class="tag">'+esc(x)+'</span>').join('')], ['Scope', esc(t.scope)], ['Assignee', esc(t.assignee)], ['Part of', esc(t.part_of)], ['Repo', esc(t.repo)], ['File', '<span class="id">'+esc(t.path)+'</span>']].filter(r=>r[1]).map(r=>'<dt>'+r[0]+'</dt><dd>'+r[1]+'</dd>').join('') + '</dl></td></tr>';
  }
  $('rows').innerHTML = h || '<tr><td colspan="9" class="meta">No ticket matches these filters.</td></tr>';
  $('more').hidden = rows.length <= S.shown; $('more').textContent = 'Show '+Math.min(300, rows.length-S.shown)+' more';
  $('f-status').value=S.status; $('f-pri').value=S.pri; $('f-type').value=S.type; $('f-system').value=S.system; $('f-tag').value=S.tag; $('f-q').value=S.q; $('f-field').value=S.field; $('f-since').value=S.since;
  document.querySelectorAll('button.q[data-since]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.since===quick())));
  save();
}
const iso = d => d.toISOString().slice(0,10);
const ago = n => iso(new Date(Date.now()-n*864e5));
const quick = () => !S.since ? 'all' : ({[ago(7)]:'7',[ago(30)]:'30',[ago(90)]:'90'}[S.since] || '');
const set = (k,v) => { S[k]=v; S.shown=300; render(); };
[['f-status','status'],['f-pri','pri'],['f-type','type'],['f-system','system'],['f-tag','tag'],['f-field','field'],['f-since','since']].forEach(([id,k]) => $(id).addEventListener('change', e => set(k, e.target.value)));
$('f-q').addEventListener('input', e => set('q', e.target.value));
document.querySelectorAll('button.q[data-since]').forEach(b => b.addEventListener('click', () => set('since', b.dataset.since==='all' ? '' : ago(+b.dataset.since))));
$('reset').addEventListener('click', () => { Object.assign(S,{status:'open',pri:'',type:'',system:'',tag:'',q:'',since:'',sort:'date',dir:-1}); S.shown=300; render(); });
$('matrix').addEventListener('click', e => { const b=e.target.closest('button'); if(!b||b.classList.contains('zero')) return; S.pri=b.dataset.p; S.status=b.dataset.s; S.shown=300; render(); });
$('head').addEventListener('click', e => { const th=e.target.closest('th'); if(!th) return; const k=th.dataset.k; if(S.sort===k) S.dir=-S.dir; else { S.sort=k; S.dir = k==='date'?-1:1; } render(); });
const toggle = tr => { S.openId = S.openId===tr.dataset.id ? null : tr.dataset.id; render(); };
$('rows').addEventListener('click', e => { const tr=e.target.closest('tr.t'); if(tr) toggle(tr); });
$('rows').addEventListener('keydown', e => { if(e.key==='Enter'){ const tr=e.target.closest('tr.t'); if(tr) toggle(tr); } });
$('more').addEventListener('click', () => { S.shown+=300; render(); });
render();
})();
"""

BOARD_BODY = r"""<div class="wrap">
<div class="top"><h1>__NAME__</h1><span class="meta">__COUNT__ tickets · read __STAMP__ · __SOURCE__</span></div>
<div class="grid" id="matrix"></div>
<div class="bar">
<label>Search<input type="search" id="f-q" placeholder="id, title, tag"></label>
<label>Status<select id="f-status"></select></label>
<label>Priority<select id="f-pri"></select></label>
<label>Type<select id="f-type"></select></label>
<label>System<select id="f-system"></select></label>
<label>Tag<select id="f-tag"></select></label>
<label>Date<select id="f-field"><option value="created">Created</option><option value="updated">Updated</option></select></label>
<label>Since<input type="date" id="f-since"></label>
<div class="quick"><button class="q" data-since="7">7 days</button><button class="q" data-since="30">30 days</button><button class="q" data-since="90">90 days</button><button class="q" data-since="all">All</button><button class="q" id="reset">Reset</button></div>
</div>
<div class="count" id="count"></div>
<div class="grid"><table class="list"><thead><tr id="head"><th data-k="id">Id</th><th data-k="pri">Pri</th><th data-k="status">Status</th><th data-k="title">Title</th><th data-k="type" class="hide-s">Type</th><th data-k="size" class="hide-s">Size</th><th class="hide-s">System</th><th data-k="date">Created</th><th class="hide-s">Updated</th></tr></thead><tbody id="rows"></tbody></table></div>
<button class="q more" id="more" hidden>Show more</button>
</div>"""


def cmd_board(w, a):
    a.since = since_value(a.since)
    rows = load_tickets(w, with_created=True)
    if a.since:
        rows = [r for r in rows if (r["created"] or r["updated"] or "") >= a.since or (r["updated"] or "") >= a.since]
    if a.open:
        rows = [r for r in rows if r["open"]]
    tickets = []
    for r in rows:
        scope = " · ".join(as_list(r["_meta"].get("scope")))
        tickets.append({"id": r["id"], "num": id_key(r["id"])[1], "title": r["title"], "status": r["status"], "priority": r["priority"],
                        "type": r["type"], "size": r["size"], "system": r["system"], "repo": r["repo"], "tags": r["tags"],
                        "assignee": r["assignee"], "part_of": r["part_of"], "created": r["created"], "updated": r["updated"],
                        "scope": clip(scope, a.scope) if a.scope else "", "path": r["path"]})
    data = {"closed": [c.lower() for c in w.cfg["closed"]], "tickets": tickets}
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    name = a.title or (os.path.basename(w.root) + " tickets")
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    head = git_head(w.root)
    body = (BOARD_BODY.replace("__NAME__", html.escape(name)).replace("__COUNT__", str(len(tickets)))
            .replace("__STAMP__", stamp).replace("__SOURCE__", html.escape(head or w.first("tickets") + "/")))
    out_path = os.path.abspath(a.out or os.path.join(w.root, "ticket-board.html"))
    data_name = os.path.splitext(os.path.basename(out_path))[0] + "-data.json"
    script = BOARD_JS.replace("__DATAFILE__", data_name)
    inline = "" if a.split else f"<script>window.__TICKETS__={blob};</script>\n"
    page = (f"<title>{html.escape(name)}</title>\n<meta name=\"claude:viewport-fit-sides\" content=\"cover\">\n<style>{BOARD_CSS}</style>\n"
            f"{body}\n{inline}<script>{script}</script>\n")
    if not a.fragment:
        page = "<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n" + page.replace("<div class=\"wrap\">", "</head>\n<body>\n<div class=\"wrap\">", 1) + "</body>\n</html>\n"
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(page)
    if a.split:
        with open(os.path.join(os.path.dirname(out_path), data_name), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    open_n = sum(1 for t in tickets if t["status"] not in data["closed"])
    out(f"wrote {out_path}" + (f" and {data_name}" if a.split else ""))
    out(f"{len(tickets)} tickets, {open_n} open · {os.path.getsize(out_path) // 1024} KB")
    return 0


def git_head(root):
    try:
        res = subprocess.run(["git", "-C", root, "log", "-1", "--format=%h %as"], capture_output=True, text=True, timeout=20)
        return ("commit " + res.stdout.strip()) if res.returncode == 0 and res.stdout.strip() else ""
    except (OSError, subprocess.SubprocessError):
        return ""


# ---------------------------------------------------------------- command line

def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(prog="wiki.py", description="Find your way round a link-based wiki without a search index.")
    p.add_argument("--root", help="the wiki's folder (default: found by walking up from here)")
    p.add_argument("--version", action="version", version=VERSION)
    sub = p.add_subparsers(dest="cmd")

    s = sub.add_parser("map", help="the tree: each folder, its landing page, what it holds")
    s.add_argument("folder", nargs="?")
    s.add_argument("--depth", type=int, default=2)
    s.add_argument("--pages", action="store_true", help="list the pages of the folder too")
    s.add_argument("-n", type=int, default=40)
    s.set_defaults(fn=cmd_map)

    s = sub.add_parser("open", help="one page's outline, or one section: page#heading")
    s.add_argument("page")
    s.add_argument("--full", action="store_true", help="print the whole page")
    s.add_argument("--short", type=int, default=60, help="a page this short is printed whole")
    s.set_defaults(fn=cmd_open)

    s = sub.add_parser("links", help="what a page links to; --back for what links to it")
    s.add_argument("page")
    s.add_argument("--back", action="store_true")
    s.add_argument("--tickets", action="store_true", help="list every ticket")
    s.set_defaults(fn=cmd_links)

    s = sub.add_parser("walk", help="the pages one or two links away, each with its summary")
    s.add_argument("page")
    s.add_argument("--depth", type=int, default=1)
    s.add_argument("--tickets", action="store_true", help="follow links to tickets too")
    s.add_argument("-n", type=int, default=60)
    s.set_defaults(fn=cmd_walk)

    s = sub.add_parser("find", help="pages by name, heading and text, the binding ones first")
    s.add_argument("words", nargs="+")
    s.add_argument("--in", dest="inside", help="only under this folder")
    s.add_argument("--no-tickets", action="store_true")
    s.add_argument("-n", type=int, default=5, help="results per tier")
    s.set_defaults(fn=cmd_find)

    s = sub.add_parser("rows", help="the table rows of a page that hold the words")
    s.add_argument("page")
    s.add_argument("words", nargs="+")
    s.add_argument("--width", type=int, default=500)
    s.set_defaults(fn=cmd_rows)

    s = sub.add_parser("ruling", help="one entry of the decisions log by id, or the entries holding the words")
    s.add_argument("query", nargs="+")
    s.add_argument("-n", type=int, default=8)
    s.add_argument("--width", type=int, default=260)
    s.set_defaults(fn=cmd_ruling)

    s = sub.add_parser("tickets", help="tickets by their fields; open ones unless told otherwise")
    s.add_argument("-s", "--status", nargs="+", help="open, closed, or status names")
    s.add_argument("-p", "--priority", nargs="+")
    s.add_argument("-t", "--type", nargs="+")
    s.add_argument("--tag", nargs="+", help="every tag given must be on the ticket")
    s.add_argument("--system", nargs="+")
    s.add_argument("--repo", nargs="+")
    s.add_argument("--assignee")
    s.add_argument("--part-of", dest="part_of", help="the tickets whose part_of names this id")
    s.add_argument("--grep", nargs="+", help="words in the title")
    s.add_argument("--ids", help="a range of numbers: 3751-3792")
    s.add_argument("--since", help="a date, 30d or 8w")
    s.add_argument("--before", help="a date, 30d or 8w")
    s.add_argument("--date", choices=["updated", "created"], default="updated", help="the date --since and --before read")
    s.add_argument("-a", "--all", action="store_true", help="closed tickets too")
    s.add_argument("--sort", choices=["updated", "created", "priority", "id"], default="priority")
    s.add_argument("--count-by", help="count by fields in place of listing: status,priority")
    s.add_argument("--tags", action="store_true", help="show each ticket's tags")
    s.add_argument("--json", action="store_true")
    s.add_argument("-n", type=int, default=50)
    s.set_defaults(fn=cmd_tickets)

    s = sub.add_parser("ticket", help="one ticket: its fields, where its work is, what it links")
    s.add_argument("id")
    s.set_defaults(fn=cmd_ticket)

    s = sub.add_parser("reading", help="the pages a ticket's kickoff must read, found by walking links")
    s.add_argument("id", nargs="?")
    s.add_argument("--file", help="a draft ticket on disk")
    s.add_argument("--no-system", action="store_true", help="leave out the system page step")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_reading)

    s = sub.add_parser("next-id", help="the next free ticket id")
    s.set_defaults(fn=cmd_next_id)

    s = sub.add_parser("board", help="every ticket as one HTML page to filter and sort")
    s.add_argument("--out", help="the file to write (default: ticket-board.html in the wiki)")
    s.add_argument("--since", help="only tickets created or updated since: a date, 30d or 8w")
    s.add_argument("--open", action="store_true", help="only open tickets")
    s.add_argument("--title")
    s.add_argument("--scope", type=int, default=400, help="characters of each ticket's scope to carry (0 for none)")
    s.add_argument("--split", action="store_true", help="write the data beside the page as JSON")
    s.add_argument("--fragment", action="store_true", help="leave out the html, head and body tags")
    s.set_defaults(fn=cmd_board)

    s = sub.add_parser("init", help="name a new library: fill its name, ticket key and today's date")
    s.add_argument("--name", required=True, help="what the library is called: \"Claims Portal\"")
    s.add_argument("--key", required=True, help="the ticket key: CP gives CP-001")
    s.add_argument("--repo", help="the repo's name (default: this folder's name)")
    s.add_argument("--date", help="YYYY-MM-DD (default: today)")
    s.add_argument("--dry-run", action="store_true", help="show what would change")
    s.set_defaults(fn=cmd_init)

    s = sub.add_parser("check", help="the wiki's shape: landing pages, long pages, names, merge markers")
    s.add_argument("--links", action="store_true", help="resolve every link too (slower)")
    s.add_argument("--summary", action="store_true", help="counts only")
    s.add_argument("-n", type=int, default=15)
    s.set_defaults(fn=cmd_check)

    a = p.parse_args(argv)
    if not a.cmd:
        p.print_help()
        return 0
    if a.cmd == "reading" and not a.id and not a.file:
        die("name a ticket or pass --file")
    return a.fn(Wiki(find_root(a.root)), a) or 0


if __name__ == "__main__":
    sys.exit(main())
