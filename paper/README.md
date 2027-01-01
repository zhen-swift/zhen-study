# The paper

**[Read it as a PDF](combined.pdf) or as an [EPUB](combined.epub)** (the EPUB suits a phone or an e-reader:
its text resizes and its figures are redrawn for a narrow screen).

*How Long Should a Scanner Wait? Two Pre-specified Studies of Local Host Discovery on macOS* covers study 1
and study 2. It is **draft 2, 2027-01-01**, and has not been submitted anywhere. The venue is unsettled; it is
set in IEEEtran conference format.

| what | where |
|---|---|
| **The paper**, both studies | `combined.tex`, `combined.pdf`, `combined.epub` |
| its figures | `figures/v2_*`, drawn by `scripts/make_figures_v2.py`; phone-width versions in `ebook/figures/` |
| its tables | `tables/v2_*.tex`, written by `scripts/make_tables_v2.py` |
| its exploratory analysis (Section VII) | `scripts/explore_v2.py` → `data/explore_v2.json` |
| its EPUB | `scripts/make_epub.py` |
| The earlier draft, study 1 alone, kept as it was | `paper.tex`, `paper.pdf`, `figures/fig*`, `tables/tab_*`, the other scripts |

Figures whose name starts with `v2_x_` are exploratory: they were made after the pre-specified analysis, test
nothing, and say so in their captions.

```bash
make combined           # tables, figures, PDF, then EPUB
make explore            # prints the exploratory numbers quoted in Section VII
```

`make combined` needs Python with numpy and matplotlib, LaTeX with IEEEtran and TikZ, pandoc and poppler.
The figures, tables and numbers regenerate from the records in this repository. The one exception is
`data/explore_v2.json`: it was read from the testbed packet captures, which are not in git. Each capture was
checked against the SHA-256 in `v2/data/phase2/runs.ndjson`, and the file holds only times and testbed addresses.

Draft 2 explains more than `v2/RESULTS.md` section 4 does about why zhen missed a device when cold: in all 18
misses the device's first ARP reply had been lost, and at 500× it was the device's own wait, not the tail, that
ended the scan. `RESULTS.md` is left as written.

---

# The earlier draft: study 1 alone

Everything below describes `paper.tex`. It was written before the repository was split, so its `Study/…` paths
mean this repository's root.

The write-up of the netsanity measurement study, against `Study/`.

**The venue is unsettled.** This draft is **IEEEtran conference format** by
default, which is what `PROTOCOL.md` section 10 asks for ("8–12 pages, IEEE or
ACM two-column, with the Pareto figure as Figure 1"). The note at the top of
`paper.tex` says how to move it to `acmart`: it is two lines of preamble, and
nothing in the body depends on the class. Every figure is drawn at 3.5 in, the
IEEEtran column width, so a move to acmart's 3.33 in column costs a
regeneration of `figures/` and not a redraw.

## Building

The figure and table scripts need numpy and matplotlib. They live in the
study's own virtual environment (`Study/.venv`, created as `SIMULATION.md`
describes), which is git-ignored and so is not present in a fresh worktree; the
`Makefile` looks for it beside this directory and then in a sibling checkout,
and `PY=/path/to/python make` overrides it.

```bash
# once, if there is no TeX on the machine
brew install --cask basictex
tlmgr init-usertree
tlmgr --usermode install ieeetran siunitx preprint courier times helvetic psnfss

make            # figures, tables, then two pdflatex passes
make figures    # Paper/figures/*.pdf from Study/data/runs.ndjson
make tables     # Paper/tables/*.tex from the same file
```

## What is generated, and from what

Nothing in `figures/` or `tables/` is drawn or typed by hand. Both are
regenerated from **`Study/data/runs.ndjson` plus `Study/analysis/strata.json`**
— the collected data and the stratum sidecar — by the two scripts in
`scripts/`. A number transcribed into a LaTeX source by hand is a number nobody
can recompute, which is the rule `PROTOCOL.md` section 8 sets for the whole
study.

| path | what it is |
|---|---|
| `paper.tex` | the paper |
| `scripts/paperdata.py` | the loader; re-uses `Study/analysis/collection.py` so the recall rule and the stratum map have one definition |
| `scripts/figstyle.py` | matplotlib settings: 3.5 in width, `pdf.fonttype 42`, the validated palette, marker-and-dash identity so the figures survive greyscale |
| `scripts/make_figures.py` | Figures 1–5, `.pdf` and `.png` |
| `scripts/make_tables.py` | Tables I–IV as complete `tabular` environments |

`Study/` is **read-only** to this directory. `paperdata.py` sets
`sys.dont_write_bytecode` before importing from it, because an import that
leaves a `__pycache__` behind is a write.

**`Study/figures/` holds the *simulation's* figures and none of them is reused
here.** They are evidence about the model, not measurements, and the paper says
so where it cites them.

## `pdf.fonttype 42`

IEEE's submission checker rejects Type 3 fonts outright. `figstyle.py` sets
`pdf.fonttype` and `ps.fonttype` to 42 so matplotlib embeds TrueType, and every
figure is drawn at its final size so nothing is scaled in LaTeX and the font
sizes in the figure are the font sizes on the page.
