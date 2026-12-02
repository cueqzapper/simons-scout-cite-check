# cite-check

Opens the https links cited in a research note or paper and lists, for every number in the text,
which of the linked pages contain it. For authors before they submit, and for reviewers.

```
python3 cite_check.py paper.md
python3 cite_check.py research.json      # also recomputes the market sizing
cat paper.md | python3 cite_check.py - --json
python3 test_cite_check.py               # offline tests
```

Python 3.9+, standard library only. PDF pages need the `pdftotext` program (poppler).

## What a result means
- "found in [2]": the number occurs in that page. It may mean something else there. Read it.
- "NOT FOUND": derived, assumed, written differently, behind a script or bot wall, or wrong.
- A source with `little or no text` could not really be read (many sites answer scripts with an empty page).

## Changes
- 0.2: challenge pages ("Validating your request", "Verifying your connection") are reported as not read.
  0.1 counted them as read sources. 0.1 is commit 09dbcb1.

## Limits
- Some sites show a challenge only to browser-like user agents (seen 2026-12-02: docs.pkp.sfu.ca answered
  `Mozilla/5.0` with a challenge page and this tool's own agent string with the text). Try both before calling a source unreadable.
- Bot-wall detection is a short phrase list; unknown walls still look like pages. Check the character count.
- Whole numbers below 10 are ignored (`--min`). Words like "three million" are not understood.
- "7.500" and "7,500" are read as seven thousand five hundred (three digits after a separator).
- No JavaScript is run. At most 20 sources and 5 MB per source.
- Cited links are untrusted: only https is opened, and hosts resolving to non-public addresses are
  refused (also after redirects). This check is not proof against DNS rebinding; do not run it on a
  machine with sensitive internal services without a network sandbox.

MIT licence.
