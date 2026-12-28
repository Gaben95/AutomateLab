# Opsvelto v0.2.0 — development candidate

Static site: 16 HTML pages, ten editorial guides, calculator, shared CSS/JS and sitemap.

**Do not merge into main until the Product Owner explicitly authorizes production release.** Contact and privacy pages are noindex drafts and are not release-ready. Verify the mailbox, controller identity, legal bases, hosting retention and privacy details before publication. Editorial guides are illustrative drafts; validate official external references and practical examples. No affiliate tracking, analytics or contact collection is enabled.

## Local review

From the checkout root, serve the site with `python -m http.server 8000` and open http://localhost:8000.

## Deploy-free quality checks

```sh
python -m pip install beautifulsoup4 playwright
python -m playwright install chromium
python tests/qa.py .
```

Tests validate local HTML structure, internal paths, anchors, metadata, duplicate IDs and input labels; load the pages into Chromium at widths 320, 390, 768 and 1440; and exercise calculator results, input validation, skip navigation and JavaScript errors. Browser checks inject local CSS and JS, so this is not a full HTTP-routing, HTML-conformance, external-link, axe/WCAG or physical-device audit.

GitHub Actions repeats the same checks on develop pushes and PRs targeting main. It has read-only repository permissions and contains no Netlify command, credential or deploy step.

Development branch: develop. Production branch: main. No direct writes to main. Batch changes, use a reviewed pull request, and obtain separate release approval before merging. Keep Netlify branch previews and pull-request previews disabled.
