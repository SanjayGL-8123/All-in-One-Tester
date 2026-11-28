import sys, time, os, re
from urllib.parse import urlparse
import requests
from playwright.sync_api import sync_playwright

URL = sys.argv[1].rstrip('/')
OUT = sys.argv[2] if len(sys.argv) > 2 else 'reports'
os.makedirs(OUT, exist_ok=True)
RESULTS = []


def _configure_browsers_path():
    """Use the user's ms-playwright cache in frozen builds unless browsers were bundled."""
    if os.environ.get('PLAYWRIGHT_BROWSERS_PATH') or not getattr(sys, 'frozen', False):
        return
    bundled = os.path.join(getattr(sys, '_MEIPASS', ''), 'playwright', 'driver', 'package', '.local-browsers')
    if os.path.isdir(bundled):
        return
    if sys.platform == 'win32':
        cache = os.path.join(os.environ.get('LOCALAPPDATA', os.path.expanduser(r'~\AppData\Local')), 'ms-playwright')
    elif sys.platform == 'darwin':
        cache = os.path.expanduser('~/Library/Caches/ms-playwright')
    else:
        cache = os.path.expanduser('~/.cache/ms-playwright')
    if os.path.isdir(cache):
        os.environ['PLAYWRIGHT_BROWSERS_PATH'] = cache


def add(category, name, status, detail=''):
    RESULTS.append({'category': category, 'name': name, 'status': status, 'detail': detail})
    print(f'[{status}] {category}: {name} {detail}', flush=True)


def smoke():
    try:
        r = requests.get(URL, timeout=15)
        add('Smoke', 'Site responds', 'PASS' if r.status_code < 400 else 'FAIL', f'HTTP {r.status_code}')
        t = r.elapsed.total_seconds()
        add('Smoke', 'Response time under 3s', 'PASS' if t < 3 else 'WARN', f'{t:.2f}s')
    except Exception as e:
        add('Smoke', 'Site responds', 'FAIL', str(e))


def browser_tests():
    links = []
    _configure_browsers_path()
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=True)
        except Exception as e:
            add('Functional', 'Browser launch', 'FAIL', str(e))
            return links
        page = browser.new_page()
        console_errors, failed_requests = [], []
        page.on('console', lambda m: console_errors.append(m.text) if m.type == 'error' else None)
        page.on('requestfailed', lambda r: failed_requests.append(r.url))
        t0 = time.time()
        try:
            page.goto(URL, wait_until='load', timeout=30000)
        except Exception as e:
            add('Functional', 'Page loads in browser', 'FAIL', str(e))
            browser.close()
            return links
        load = time.time() - t0
        add('Functional', 'Page loads in browser', 'PASS', f'{load:.2f}s')
        add('Performance', 'Load time under 3s', 'PASS' if load < 3 else 'WARN', f'{load:.2f}s')
        add('Functional', 'Page has a title', 'PASS' if page.title() else 'WARN', page.title())
        add('Console', 'No JavaScript errors', 'PASS' if not console_errors else 'FAIL', '; '.join(console_errors[:5]))
        add('Network', 'No failed requests', 'PASS' if not failed_requests else 'FAIL', '; '.join(failed_requests[:5]))
        page.screenshot(path=os.path.join(OUT, 'full_page.png'), full_page=True)

        hrefs = page.eval_on_selector_all('a[href]', 'els => els.map(e => e.href)')
        links = list(dict.fromkeys(hrefs))
        base = urlparse(URL).netloc
        for l in links[:30]:
            if urlparse(l).netloc != base:
                continue
            try:
                r = requests.get(l, timeout=10)
                add('Links', l, 'PASS' if r.status_code < 400 else 'FAIL', f'HTTP {r.status_code}')
            except Exception as e:
                add('Links', l, 'FAIL', str(e))

        no_alt = page.eval_on_selector_all('img:not([alt])', 'els => els.length')
        add('Accessibility', 'Images have alt text', 'PASS' if no_alt == 0 else 'WARN', f'{no_alt} missing')
        no_label = page.eval_on_selector_all('input:not([aria-label]):not([id])', 'els => els.length')
        add('Accessibility', 'Inputs have labels or ids', 'PASS' if no_label == 0 else 'WARN', f'{no_label} unlabeled')
        add('SEO', 'Meta description present', 'PASS' if page.query_selector('meta[name=description]') else 'WARN')
        add('Functional', 'Buttons found', 'PASS' if page.query_selector('button, input[type=submit]') else 'WARN')

        for name, w, h in [('mobile', 375, 667), ('tablet', 768, 1024), ('desktop', 1366, 768)]:
            page.set_viewport_size({'width': w, 'height': h})
            overflow = page.evaluate('document.documentElement.scrollWidth > window.innerWidth')
            page.screenshot(path=os.path.join(OUT, f'{name}.png'))
            add('Responsive', f'No horizontal scroll on {name}', 'WARN' if overflow else 'PASS')
        browser.close()
    return links


def api_tests(links):
    found = [l for l in links if '/api' in l][:20]
    if not found:
        add('API', 'API endpoints found on page', 'WARN', 'none linked from the page')
    for link in found:
        try:
            r = requests.get(link, timeout=10)
            add('API', f'GET {link}', 'PASS' if r.status_code < 400 else 'FAIL', f'HTTP {r.status_code}')
        except Exception as e:
            add('API', f'GET {link}', 'FAIL', str(e))


def security_headers():
    try:
        h = requests.get(URL, timeout=15).headers
    except Exception as e:
        add('Security', 'Headers check', 'FAIL', str(e))
        return
    for n in ['Content-Security-Policy', 'X-Frame-Options', 'X-Content-Type-Options',
              'Strict-Transport-Security', 'Referrer-Policy']:
        add('Security', f'Header {n}', 'PASS' if n in h else 'WARN', '' if n in h else 'missing')
    if 'Server' in h:
        add('Security', 'Server version hidden', 'WARN', f'Server: {h["Server"]}')


def cookies_check():
    try:
        r = requests.get(URL, timeout=15)
    except Exception:
        return
    for c in r.cookies:
        ok = c.secure and c.has_nonstandard_attr('HttpOnly')
        add('Security', f'Cookie {c.name} flags', 'PASS' if ok else 'WARN', '' if ok else 'needs Secure and HttpOnly')


def injection_probe():
    for p in ["'", '<script>alert(1)</script>', '../../etc/passwd']:
        try:
            r = requests.get(URL, params={'q': p}, timeout=10)
            reflected = '<script>' in p and p in r.text
            sql_err = re.search(r'sql syntax|sqlite|odbc|pg_query', r.text, re.I)
            add('Security', f'Injection probe {p[:15]}', 'FAIL' if reflected or sql_err else 'PASS')
        except Exception as e:
            add('Security', 'Injection probe', 'WARN', str(e))


def write_report():
    colors = {'PASS': '#2e7d32', 'FAIL': '#c62828', 'WARN': '#ef6c00'}
    counts = {k: sum(1 for r in RESULTS if r['status'] == k) for k in colors}
    rows = ''.join(
        f"<tr><td>{r['category']}</td><td>{r['name']}</td>"
        f"<td style='color:{colors[r['status']]};font-weight:bold'>{r['status']}</td><td>{r['detail']}</td></tr>"
        for r in RESULTS)
    html = f'''<html><head><meta charset="utf-8"></head><body style="font-family:sans-serif;padding:20px">
<h1>Test Report</h1><p>URL: {URL}</p>
<p>Total {len(RESULTS)} | Passed {counts['PASS']} | Failed {counts['FAIL']} | Warnings {counts['WARN']}</p>
<table border="1" cellpadding="6" style="border-collapse:collapse;width:100%">
<tr><th>Category</th><th>Test</th><th>Status</th><th>Details</th></tr>{rows}</table>
<h3>Screenshots</h3><img src="mobile.png" width="200"> <img src="tablet.png" width="300"> <img src="desktop.png" width="450">
</body></html>'''
    with open(os.path.join(OUT, 'report.html'), 'w', encoding='utf-8') as f:
        f.write(html)
    print('Report written.', flush=True)


if __name__ == '__main__':
    print(f'Testing {URL}', flush=True)
    smoke()
    links = browser_tests()
    api_tests(links)
    security_headers()
    cookies_check()
    injection_probe()
    write_report()
