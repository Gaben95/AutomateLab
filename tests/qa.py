"""Deploy-free static, HTTP, Chromium and axe-core checks."""
import functools
import json
import os
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
pages = sorted(p for p in root.rglob("*.html") if not {".git", "node_modules", ".venv", "venv"}.intersection(p.relative_to(root).parts))
assert pages, "No HTML pages"
axe_path = Path(os.environ.get("AXE_PATH", str(root / "node_modules/axe-core/axe.min.js"))).resolve()
assert axe_path.is_file(), f"Install axe-core or set AXE_PATH: {axe_path}"

for path in pages:
    soup = BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")
    assert len(soup.select("h1")) == 1, path
    assert soup.html and soup.html.get("lang"), path
    assert soup.title and soup.select_one("meta[name=description]") and soup.select_one("link[rel=canonical]"), path
    assert len(soup.select("main#main[tabindex='-1']")) == 1, path
    ids = [x["id"] for x in soup.select("[id]")]
    assert len(ids) == len(set(ids)), path
    for node in soup.select("a[href],link[href],script[src]"):
        u = urlsplit(node.get("href", node.get("src", "")))
        if u.scheme or u.netloc:
            continue
        target = (root / unquote(u.path).lstrip("/")) if u.path.startswith("/") else (path.parent / unquote(u.path) if u.path else path)
        if target.is_dir():
            target = target / "index.html"
        assert target.is_file(), (path, target)
        if u.fragment:
            assert BeautifulSoup(target.read_text(encoding="utf-8"), "html.parser").find(id=u.fragment), (path, u.fragment)
    for i in soup.select("input[id]"):
        assert soup.find("label", attrs={"for": i["id"]}), path
    levels = [int(h.name[1]) for h in soup.select("h1,h2,h3,h4,h5,h6")]
    assert all(b <= a + 1 for a, b in zip(levels, levels[1:])), (path, levels)
print(f"Static checks passed: {len(pages)} HTML pages", flush=True)

class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass

server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(root)))
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()
origin = f"http://127.0.0.1:{server.server_port}"
violations = []
manual_review = []
errors = []
http_errors = []

try:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("response", lambda r: http_errors.append((r.status, r.url)) if r.url.startswith(origin) and r.status >= 400 and not r.url.endswith("/favicon.ico") else None)
        page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin + "/") else route.abort())
        def load(f):
            rel = f.relative_to(root).as_posix()
            route = "/" + rel.removesuffix("index.html") if rel.endswith("index.html") else "/" + rel
            response = page.goto(origin + route, wait_until="load")
            assert response and response.ok, (route, response.status if response else None)
            assert page.locator("main").count() == 1, route
            assert page.evaluate("document.styleSheets.length > 0"), route
            return route

        for w in [320, 390, 768, 1440]:
            page.set_viewport_size({"width": w, "height": 900})
            for f in pages:
                route = load(f)
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (w, route)
                if w in [320, 1440]:
                    page.add_script_tag(path=str(axe_path))
                    result = page.evaluate("""async () => await axe.run(document, {
                        runOnly: {type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa','best-practice']}
                    })""")
                    for issue in result["violations"]:
                        violations.append({"path": route, "width": w, "rule": issue["id"], "impact": issue["impact"], "nodes": [n["target"] for n in issue["nodes"]]})
                    for issue in result["incomplete"]:
                        manual_review.append({"path": route, "width": w, "rule": issue["id"], "nodes": [n["target"] for n in issue["nodes"]]})
                    page.keyboard.press("Tab")
                    assert page.locator(":focus").get_attribute("href") == "#main", (w, route, "skip link not first")
                    assert page.locator(":focus").evaluate("(e) => e.getBoundingClientRect().top >= 0"), (w, route, "skip link hidden")
                    page.keyboard.press("Enter")
                    assert page.locator("#main").evaluate("(e) => document.activeElement === e"), (w, route, "skip target not focused")
            print(f"HTTP + viewport {w}px: {len(pages)} pages", flush=True)

        load(root / "index.html")
        assert page.locator("#hours").inner_text() == "16.3 h"
        assert page.locator("#value").inner_text() == "$388"
        page.locator("#tasks").fill("0")
        assert page.locator("#hours").inner_text() == "-1.0 h"
        assert page.locator("#value").inner_text() == "-$45"
        for invalid in ["", "-1", "100001", "0.5"]:
            page.locator("#tasks").fill(invalid)
            assert page.locator("#hours").inner_text() == "—", invalid
        page.locator("#tasks").fill("20")
        assert page.locator("#hours").inner_text() == "16.3 h"
        assert page.locator(".result").get_attribute("aria-live") == "polite"
        load(root / "contact/index.html")
        assert page.get_by_role("link", name="contact@opsvelto.com").get_attribute("href") == "mailto:contact@opsvelto.com"
        load(root / "margin-check-demo/index.html")
        assert page.locator("#margin-before").inner_text() == "40.00%"
        assert page.locator("#margin-after").inner_text() == "25.00%"
        assert page.locator("#margin-floor").inner_text() == "21.43"
        assert "Below target" in page.locator("#margin-status").inner_text()
        page.locator("#margin-target").fill("46")
        assert page.locator("#margin-floor").inner_text() == "27.78"
        for invalid in ["", "0", "-1", "1e2", "1.001", "100000000"]:
            page.locator("#margin-price").fill(invalid)
            assert page.locator("#margin-floor").inner_text() == "—", invalid
        page.locator("#margin-price").fill("10")
        page.locator("#margin-old").fill("6")
        page.locator("#margin-new").fill("7")
        page.locator("#margin-target").fill("30")
        assert page.locator("#margin-floor").inner_text() == "10.00"
        assert "Meets target" in page.locator("#margin-status").inner_text()
        page.locator("#margin-target").fill("30.01")
        assert page.locator("#margin-floor").inner_text() == "10.01"
        assert "Below target" in page.locator("#margin-status").inner_text()
        page.locator("#margin-target").fill("100")
        assert page.locator("#margin-floor").inner_text() == "—"
        load(root / "free-margin-check/index.html")
        link = page.get_by_role("link", name="Download free PDF (111 KB)")
        assert link.get_attribute("download") == "Free-Margin-Check.pdf"
        pdf_response = page.request.get(origin + link.get_attribute("href"))
        assert pdf_response.ok and pdf_response.body().startswith(b"%PDF-")
        assert len(pdf_response.body()) == 113266
        load(root / "products/supplier-price-check/index.html")
        assert page.get_by_text("Coming soon — not yet available for purchase.").is_visible()
        browser.close()
finally:
    server.shutdown()
    server.server_close()

print(json.dumps({"axe_violations": violations, "axe_manual_review": manual_review}, indent=2))
assert not http_errors, http_errors
assert not errors, errors
assert not violations, f"{len(violations)} axe violations; see report above"
print(f"Passed: {len(pages)*4} viewport checks, {len(pages)*2} axe and skip-link checks, calculator and contact checks. Manual-review items are not a WCAG certification.")
