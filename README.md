# Southern lunch menu feed

Unofficial student project. GitHub Actions retrieves Southern Adventist University's public Dining Hall and Garden lunch menus. `menu.json` is generated automatically and contains no credentials.

Dining Hall dates are checked. Garden lunch currently has an undated weekday image: `posted` means its week is unverified and OCR may contain errors. An unchanged image is withheld after eight days from first observation. Missing menus are not guessed. Hours, holidays, availability and allergens must be confirmed with Food Services.

Workflow: `.github/workflows/menus.yml`. Run manually through Actions. Python dependencies: requirements.txt, plus system Tesseract OCR. Tests: `python -m unittest -v`.
