# The paper. Figures and tables are generated from the collected data; see README.md.
#
# The figure and table scripts need numpy and matplotlib, which live in the
# study's own virtual environment.  That environment is git-ignored, so in a
# fresh worktree it is not beside this file -- look for it next door too, and
# fall back to whatever `python3` is on PATH so the failure names the missing
# package rather than a missing path.
PY ?= $(firstword $(wildcard ../Study/.venv/bin/python \
                             ../../InfinityCastle/Study/.venv/bin/python) \
                  python3)

LATEX  ?= pdflatex
TEXBIN := /Library/TeX/texbin
export PATH := $(TEXBIN):$(PATH)

.PHONY: all figures tables clean combined combined-figures combined-tables explore

all: paper.pdf

figures:
	$(PY) scripts/make_figures.py

tables:
	$(PY) scripts/make_tables.py

# Two passes: the second resolves the cross-references the first one wrote.
paper.pdf: paper.tex figures tables
	$(LATEX) -interaction=nonstopmode paper.tex >/dev/null
	$(LATEX) -interaction=nonstopmode paper.tex | grep -E '^!|Output written' || true

# ---- combined.tex, the paper covering both studies.  PY_V2 needs numpy and matplotlib;
# the EPUB also needs pandoc and poppler.
PY_V2 ?= python3

combined: combined.pdf combined.epub

combined-tables:
	$(PY_V2) -B scripts/make_tables_v2.py

combined-figures:
	$(PY_V2) -B scripts/make_figures_v2.py
	$(PY_V2) -B scripts/make_figures_v2.py --ebook

# The exploratory analysis, from its derived file.  Without --print it reads the testbed
# captures, which are not in git.
explore:
	$(PY_V2) -B scripts/explore_v2.py --print

combined.pdf: combined.tex combined-tables combined-figures
	$(LATEX) -interaction=nonstopmode combined.tex >/dev/null
	$(LATEX) -interaction=nonstopmode combined.tex >/dev/null
	$(LATEX) -interaction=nonstopmode combined.tex | grep -E '^!|Output written' || true

combined.epub: combined.pdf scripts/make_epub.py
	$(PY_V2) -B scripts/make_epub.py

clean:
	rm -f paper.aux paper.log paper.out paper.pdf
