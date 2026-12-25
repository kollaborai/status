# Kollab Status

https://kollaborai.github.io/status shows whether the Kollab relay and kollabor.ai work right now, and their past outages.

- `index.html` is the page. The visitor's browser asks both addresses itself.
- `check.py` runs in `.github/workflows/check.yml` and keeps the list of outages in `history.json`.
- `test_check.py` tests it: `python3 test_check.py`, Python 3.11 or later.

Nothing here runs on Kollab's servers, so the page stays up when they are down.
