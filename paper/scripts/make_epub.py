#!/usr/bin/env python3
"""The EPUB reading copy of combined.tex: same words and numbers, one reflowing column.

    python3 -B paper/scripts/make_figures_v2.py --ebook     # first: the figures at phone width
    python3 paper/scripts/make_epub.py                      # writes paper/combined.epub

Needs pandoc, pdflatex (with tikz) and pdftoppm, and combined.aux from a finished build, for the reference numbers.
The wait-rule diagram is redrawn taller and the pseudocode is set as a list; figure and table numbers are the PDF's.
"""
import html
import re
import subprocess
import tempfile
from pathlib import Path

PAPER = Path(__file__).resolve().parents[1]
EB = PAPER / "ebook"
tex = (PAPER / "combined.tex").read_text()
aux = (PAPER / "combined.aux").read_text()
NUM = dict(re.findall(r"\\newlabel\{([^}]+)\}\{\{(.*?)\}\{", aux))
NUM = {k: re.sub(r"\\mbox\s*\{(.*?)\}", r"\1", v).replace("{", "").replace("}", "") for k, v in NUM.items()}
CITE = dict(re.findall(r"\\bibcite\{([^}]+)\}\{(\d+)\}", aux))
MACROS = r"""\newcommand{\nmapsn}{\texttt{nmap -sn}}\newcommand{\Refuted}{\textbf{refuted}}\newcommand{\Kept}{kept}\newcommand{\x}{×}"""


def pandoc(src, *args):
    r = subprocess.run(["pandoc", *args], input=src, capture_output=True, text=True, check=True)
    if r.stderr:
        print("pandoc:", r.stderr.strip())
    return r.stdout


def resolve(s):
    s = s.replace("---", "—")
    s = re.sub(r"(Fig|Section|Table)\.?~\\ref\{([^}]+)\}", lambda m: f"{m[1]}{'.' if m[1] == 'Fig' else ''}~{NUM[m[2]]}", s)
    s = re.sub(r"Eqs?\.~\(\\ref\{([^}]+)\}\)", lambda m: f"Eq.~({NUM[m[1]]})", s)
    s = re.sub(r"\\cite\{([^}]+)\}", lambda m: ", ".join(f"[{CITE[k.strip()]}]" for k in m[1].split(",")), s)
    s = s.replace("$\\times$", "×").replace("{,}", ",")
    return s


def frag(s):
    out = pandoc(MACROS + "\n" + resolve(s), "-f", "latex", "-t", "html5").strip()
    return re.sub(r"^<p>|</p>$", "", out) if out.count("<p>") == 1 else out


def image(body, name, width_em=None, alt=""):
    """A LaTeX fragment as a sharp PNG, sized in em so that it grows with the reader's text."""
    with tempfile.TemporaryDirectory() as d:
        Path(d, "a.tex").write_text(r"\documentclass[border=2pt,11pt]{standalone}\usepackage{amsmath,tikz,xcolor}\usetikzlibrary{positioning,arrows.meta}"
                                    r"\definecolor{zblue}{HTML}{2A78D6}\definecolor{zviolet}{HTML}{4A3AA7}\begin{document}" + body + r"\end{document}")
        subprocess.run(["pdflatex", "-interaction=nonstopmode", "a.tex"], cwd=d, check=True, capture_output=True)
        subprocess.run(["pdftoppm", "-r", "450", "-png", "-singlefile", "a.pdf", str(EB / "figures" / name)], cwd=d, check=True)
        size = re.search(r"Page size:\s+([\d.]+)", subprocess.run(["pdfinfo", f"{d}/a.pdf"], capture_output=True, text=True).stdout)
    w = width_em or float(size[1]) / 11 * 1.05
    return f'<img src="figures/{name}.png" alt="{html.escape(alt)}" style="width:{w:.1f}em;max-width:100%"/>'


RULE = r"""\begin{tikzpicture}[font=\sffamily\small,>={Stealth[length=5pt]},
 q/.style={draw=zblue,fill=zblue!7,rounded corners=3pt,align=center,inner sep=5pt,text width=33mm},
 a/.style={draw=black!45,fill=black!4,align=center,inner sep=5pt,text width=27mm},
 d/.style={draw=zviolet,fill=zviolet!9,align=center,inner sep=5pt,text width=27mm,line width=.9pt},
 l/.style={midway,fill=white,inner sep=1.5pt,font=\sffamily\footnotesize\itshape}]
\node[q](w){Already in the\\neighbour table?};
\node[q,below=9mm of w](e){Device seen here in\\the last 30 days?};
\node[q,below=9mm of e](o){Any cold contacts of\\its own on record?};
\node[q,below=9mm of o](n){At least 20 cold\\contacts from the\\whole network?};
\node[a,right=13mm of w](t){\textbf{tail only}\\Eq.~(1)};
\node[q,right=13mm of e,text width=27mm](k){Network\\scanned before?};
\node[d,right=13mm of o](dev){\textbf{device wait}\\Eq.~(2)};
\node[a,right=13mm of n](p){\textbf{network's 97th}\\\textbf{percentile}};
\node[a,below=9mm of p](f){\textbf{first-scan wait}\\2\,s in study 2};
\draw[->](w)--(e) node[l]{no};\draw[->](e)--(o) node[l]{yes};\draw[->](o)--(n) node[l]{no};
\draw[->](w)--(t) node[l]{yes};\draw[->](e)--(k) node[l]{no};\draw[->](o)--(dev) node[l]{yes};\draw[->](n)--(p) node[l]{yes};
\draw[->](k)--(t) node[l]{yes};\draw[->](n.south) |- (f.west) node[l,pos=.75]{no};
\draw[->](k.east) -- ++(5mm,0) |- (f.east) node[l,pos=.25]{no};
\end{tikzpicture}"""
ALGO = """<div class="algo"><p><b>For each</b> address <i>a</i>: choose its wait <i>W</i> by Fig. 2. The number of transmissions <i>k</i> is 3,
plus 1 for each whole 500 ms of <i>W</i> beyond the first, at most 8.</p>
<p><b>While</b> any transmission is due or unexpired:</p><ul><li>send to each address that is due: known devices every <i>W</i>/<i>k</i>, the rest every resend interval</li>
<li>on a reply to a first transmission: update <i>srtt</i> and <i>rttvar</i></li></ul>
<p><i>T</i> ← Eq. (1) &#160; <i>(read once, here)</i></p><p><i>E</i> ← last transmission to the tail-only addresses + <i>T</i></p>
<p><b>Repeat</b> until now ≥ <i>E</i> and every address with a wait <i>W</i> has answered or reached its first transmission + max(<i>W</i>, <i>T</i>).</p></div>"""
ALT = {"x_packets": "Timelines of two scans, one row per responder; in the second, r10 answers just after the scan ends",
       "x_conversation": "Messages between zhen and r10 in a scan that finds it and one that does not", "x_runs": "Thirty scans as horizontal lines with r10's replies marked",
       "x_escape": "Scatter of scan end against the arrival of r10's first echo reply", "x_tail": "Tail estimate over time at 50× and 500×", "testbed": "Round-trip times of the ten responders at four spreads",
       "cold_a": "Time of every cold scan at 1× and 5×", "cold_b": "Time of every cold scan at 50× and 500×", "grid": "Share of scans in which each responder was found", "advantage": "nmap's time divided by zhen's at four spreads",
       "calibration": "Mean hosts found by wait and spread", "s1_runs": "Time of every study 1 discovery run", "s1_window": "How long each study 1 configuration listened", "home": "Time of all 120 home scans"}


def rows(src):
    body = src[src.index("\\toprule"):src.index("\\bottomrule")]
    body = re.sub(r"\\(top|mid)rule|^%.*$", "", body, flags=re.M)
    return [[c.strip() for c in re.split(r"(?<!\\)&", l)] for l in body.split("\\\\") if l.strip()]


def table(label, src):
    inp = re.search(r"\\input\{(.*?)\}", src)
    r = rows((PAPER / (inp[1] + ".tex")).read_text() if inp else src)
    td = lambda c, tag="td", x="": f"<{tag}{x}>{c}</{tag}>"
    out = []
    if label == "tab:verdicts":
        for c in r[1:]:
            if c[0].startswith("\\multicolumn"):
                out.append(td(frag(re.search(r"\\emph\{(.*?)\}", c[0])[1]), "td", ' colspan="2" class="group"'))
            else:
                out.append(td(f"<b>{c[0]}</b> {frag(c[1])}<br/><span class=\"num\">{frag(c[3])}</span>") + td(frag(c[2])))
        head = td("claim, and the number that decided it", "th", ' style="width:72%"') + td("verdict", "th")
    elif label == "tab:cold":
        head = td("time (s), then recall", "th") + "".join(td(f"{d}×", "th") for d in (1, 5, 50, 500))
        for c in r[2:]:
            out.append(td(frag(c[0])) + "".join(td(f"{c[i]}<br/><span class=\"num\">{c[i + 1]}</span>") for i in range(1, 9, 2)))
    elif label == "tab:loss":
        head = td("runs missing r09 / r10", "th") + "".join(td(f"{d}×", "th") for d in (1, 5, 50, 500))
        for c in r[2:]:
            out.append(td(c[0]) + "".join(td(f"{c[i]} / {c[i + 1]}") for i in range(1, 9, 2)))
    else:
        head = "".join(td(frag(c), "th") for c in r[0])
        out = ["".join(td(frag(x)) for x in c) for c in r[1:]]
    return f"<table><thead><tr>{head}</tr></thead><tbody>" + "".join(f"<tr>{x}</tr>" for x in out) + "</tbody></table>"


# ---- split the floats and equations out of the text
body = tex[tex.index("\\section{Introduction}"):tex.index("\\begin{thebibliography}")]
abstract = tex[tex.index("\\begin{abstract}") + 16:tex.index("\\end{abstract}")]
floats = {}


def brace(s, i):
    d = 0
    for j in range(i, len(s)):
        d += (s[j] == "{") - (s[j] == "}")
        if d == 0:
            return s[i + 1:j]


def take(m):
    src = m[0]
    label = re.search(r"\\label\{((?:fig|tab):[^}]+)\}", src)[1]
    cap = frag(brace(src, src.index("\\caption") + 8))
    kind = "Table" if label.startswith("tab") else "Fig."
    capt = f"<figcaption><b>{kind} {NUM[label]}.</b> {cap}</figcaption>"
    if label.startswith("tab"):
        inner = capt + table(label, src)
    elif label == "fig:rule":
        inner = image(RULE, "rule", 24, "Decision diagram for the wait of one address") + capt
    elif label == "fig:algo":
        inner = ALGO + capt
    else:
        n = re.search(r"\{v2_(\w+)\}", src)[1]
        inner = "".join(f'<img class="plot" src="figures/{x}.png" alt="{html.escape(ALT[x])}"/>' for x in (("cold_a", "cold_b") if n == "cold" else (n,))) + capt
    floats[label] = f'<figure id="{label.replace(":", "-")}">{inner}</figure>'
    return "\n\n"


body = re.sub(r"\\begin\{(figure|table)(\*?)\}.*?\\end\{\1\2\}", take, body, flags=re.S)
eqs = {}


def eq(m):
    label = re.search(r"\\label\{(.*?)\}", m[1])[1]
    n = NUM[label]
    t = re.sub(r"\\label\{.*?\}", "", m[1]).strip()
    eqs[n] = f'<p class="eq">{image("$\\displaystyle " + t + "$", f"eq{n}", alt=t)} <span>({n})</span></p>'
    return f"\n\nEQEQ{n}\n\n"


body = re.sub(r"\\begin\{equation\}(.*?)\\end\{equation\}", eq, body, flags=re.S)
n_floats = len(floats)
page = pandoc(MACROS + "\n" + resolve(body), "-f", "latex", "-t", "html5", "--top-level-division=section")
for n, h in eqs.items():
    assert f"<p>EQEQ{n}</p>" in page
    page = page.replace(f"<p>EQEQ{n}</p>", h)
# ---- each float goes after the paragraph, or list, that first mentions it
blocks = re.split(r"(?<=</p>)\n(?!</li>)|(?<=</ul>)\n|(?<=</h1>)\n|(?<=</h2>)\n|(?<=</h3>)\n|(?<=</h4>)\n|(?<=</h5>)\n", page)
out, depth = [], 0
waiting = []
for b in blocks:
    out.append(b)
    depth += b.count("<ul") - b.count("</ul")
    for label in list(floats):
        kind = "Table" if label.startswith("tab") else "Fig."
        if re.search(rf"{re.escape(kind)}[\s\u00a0]{re.escape(NUM[label])}(?![0-9IVX])", re.sub(r"<figure.*?</figure>", "", b, flags=re.S)):
            waiting.append(floats.pop(label))
    if depth == 0 and not b.lstrip().startswith("<h"):
        out += waiting
        waiting = []
assert not floats and not waiting, (list(floats), waiting)
page = "\n".join(out)
# ---- headings: the PDF's own numbers
ROMAN = "I II III IV V VI VII VIII IX X XI XII XIII".split()
sec = sub = 0


def head(m):
    global sec, sub
    if m[1] == "1":
        sec, sub = sec + 1, 0
        return f"<h1{m[2]}>{ROMAN[sec - 1]}. {m[3]}</h1>"
    if m[1] == "2":
        sub += 1
        return f"<h2{m[2]}>{'ABCDEFGH'[sub - 1]}. {m[3]}</h2>"
    return m[0]


page = re.sub(r"<h(\d)([^>]*)>(.*?)</h\1>", head, page, flags=re.S)
bib = tex[tex.index("\\begin{thebibliography}"):tex.index("\\end{thebibliography}")]
refs = "".join(f"<p class=\"ref\">[{CITE[k]}] {frag(t)}</p>" for k, t in re.findall(r"\\bibitem\{(.*?)\}(.*?)(?=\\bibitem|\Z)", bib, re.S))
page = f"<h1>Abstract</h1><p>{frag(abstract)}</p>\n{page}\n<h1>References</h1>{refs}"
page = re.sub(r"\[(\d+)\](?!</)", r"[\1]", page)
doc = f"<html><head><title>How Long Should a Scanner Wait?</title></head><body>{page}</body></html>"
(EB / "combined.html").write_text(doc)
(EB / "epub.css").write_text("""body{line-height:1.45}
h1{font-size:1.35em;margin:1.6em 0 .5em} h2{font-size:1.15em;margin:1.3em 0 .4em} h3,h4,h5{font-size:1em;margin:1em 0 .2em}
p{margin:0 0 .8em;text-align:left} figure{margin:1.4em 0;text-align:center;page-break-inside:avoid;break-inside:avoid}
img.plot{width:100%;max-width:34em;height:auto;max-height:80vh;object-fit:contain} figcaption{font-size:.88em;text-align:left;margin:.5em 0;line-height:1.35}
table{width:100%;border-collapse:collapse;font-size:.85em;text-align:left} th,td{padding:.35em .3em;border-bottom:1px solid #bbb;vertical-align:top}
th{font-weight:bold} td.group{font-style:italic;padding-top:.9em} .num{opacity:.75} .eq{text-align:center} .eq img{vertical-align:middle;height:auto}
.algo{text-align:left;border-top:1px solid #888;border-bottom:1px solid #888;padding:.6em 0;font-size:.95em} .algo p{margin:0 0 .5em} .ref{font-size:.9em}
code{font-family:monospace;font-size:.9em;white-space:nowrap}
""")
(EB / "meta.yaml").write_text("""---
title: "How Long Should a Scanner Wait? Two Pre-specified Studies of Local Host Discovery on macOS"
author: "Juan Carlos Estévez Rodríguez"
lang: en-GB
description: "Draft 2, reading copy"
...
""")
subprocess.run(["pandoc", "combined.html", "-f", "html", "-t", "epub3", "--metadata-file=meta.yaml", "--css=epub.css", "--toc", "--toc-depth=2", "--split-level=1", "-o", "../combined.epub"], cwd=EB, check=True)
print(n_floats, "figures and tables,", len(eqs), "equations; TeX left in the text:", sorted(set(re.findall(r"\\[a-zA-Z]+|\$[^<]{0,20}", re.sub(r'alt="[^"]*"', "", page)))))
