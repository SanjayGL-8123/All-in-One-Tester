# All-in-One Tester

Desktop web-testing app built with **Electron**, **Python**, and **Playwright**. Enter a local (`http://localhost:...`) or live (`https://...`) URL, confirm permission, and generate an HTML report with screenshots across smoke, functional, API, security, performance, accessibility, SEO, and responsive checks.

> **Authorization Notice:** Only scan websites and local services that you own or have explicit written permission to test.

---

## Features & Checks

When you run a scan, `engine/run_tests.py` executes the following checks:

| Category | What Is Checked |
|----------|-----------------|
| **Smoke** | HTTP status (`< 400`) and initial response time (`< 3s`) |
| **Functional** | Headless Chromium page load, `<title>` presence, and interactive buttons (`button, input[type=submit]`) |
| **Performance** | Full browser page load time (`< 3s`) |
| **Console & Network** | JavaScript console errors and failed network requests (up to 5 reported per category) |
| **Links** | Checks HTTP status of up to 30 unique same-domain `<a href>` links |
| **Accessibility** | Counts `<img>` tags missing `alt` attributes and `<input>` elements missing `aria-label` or `id` |
| **SEO** | Presence of `<meta name="description">` |
| **Responsive** | Horizontal overflow detection & screenshots at Mobile (`375×667`), Tablet (`768×1024`), and Desktop (`1366×768`) |
| **API** | Discovers up to 20 `/api` links on the page and verifies `GET` responses |
| **Security** | Checks 5 security headers (`Content-Security-Policy`, `X-Frame-Options`, `X-Content-Type-Options`, `Strict-Transport-Security`, `Referrer-Policy`), `Server` header disclosure, cookie `Secure`/`HttpOnly` flags, and basic `?q=` probes (`'`, `<script>alert(1)</script>`, `../../etc/passwd`) |

### Output & Reports
- Live `[PASS]`, `[WARN]`, and `[FAIL]` status lines stream directly into the app window.
- Once finished, click **Open report** to view the generated HTML report.
- Output files are saved to `Documents/AllInOneTester/reports/`:
  - `report.html` — Summary table and viewport screenshots
  - `full_page.png` — Full-page desktop screenshot
  - `mobile.png`, `tablet.png`, `desktop.png` — Viewport screenshots

---

## Project Structure

```text
all-in-one-tester/
├── assets/
│   ├── icon.ico            # Multi-size Windows app & installer icon (16×16 to 256×256)
│   └── logo.jpg            # App header logo displayed in the UI
├── dist/
│   └── All-in-One Tester Setup 1.0.0.exe   # Built Windows NSIS installer
├── engine/
│   ├── dist/run_tests.exe  # Standalone PyInstaller test engine executable
│   ├── requirements.txt    # Python dependencies (playwright, requests, pyinstaller)
│   ├── run_tests.py        # Core Playwright + Requests testing engine
│   └── run_tests.spec      # PyInstaller build specification
├── index.html              # Electron renderer UI
├── main.js                 # Electron main process & IPC handlers
├── package.json            # Electron & electron-builder configuration
└── README.md
```

---

## Run in Development

### Prerequisites
- **Node.js** (with `npm`)
- **Python 3.10+** (when running via `npm start`, `main.js` calls `python` on Windows or `python3` on macOS/Linux)

### Setup
1. Install Python dependencies and Playwright's Chromium browser:
   ```bash
   cd engine
   pip install -r requirements.txt
   playwright install chromium
   ```
2. Install Node dependencies and start the Electron app from the project root:
   ```bash
   npm install
   npm start
   ```

### Run the Engine Directly (CLI)
You can also invoke the test engine directly without launching Electron:
```bash
python engine/run_tests.py http://localhost:3000 reports
```
Or using the compiled executable on Windows:
```powershell
.\engine\dist\run_tests.exe http://localhost:3000 reports
```

---

## Build Installer (Windows)

1. **Rebuild the Python engine executable** (creates `engine/dist/run_tests.exe` using the Python environment where `playwright` is installed; `run_tests.spec` uses `collect_all('playwright')` to bundle Playwright and its driver):
   ```bash
   cd engine
   python -m PyInstaller --noconfirm run_tests.spec
   ```
2. **Build the Windows NSIS installer** (from the project root; run `npm install` or `npm ci` first if `node_modules` was cleaned):
   ```bash
   npm run build
   ```
   The installer (`All-in-One Tester Setup 1.0.0.exe`) is generated inside `dist/` with `assets/icon.ico` and `engine/dist/run_tests.exe` bundled as an extra resource.
3. **Browser dependency on target PCs:** Run `playwright install chromium` once on the target machine (the packaged engine automatically resolves the user's `ms-playwright` cache when `PLAYWRIGHT_BROWSERS_PATH` isn't set), or bundle Chromium inside the package by setting `PLAYWRIGHT_BROWSERS_PATH=0` before building.

---

## Troubleshooting

- **`ModuleNotFoundError: No module named 'playwright'` (dev mode or PyInstaller build):**
  Ensure the `python` executable first on your `PATH` (or the Python used to invoke `python -m PyInstaller --noconfirm run_tests.spec`) is the same environment where `pip install -r engine/requirements.txt` was run.
- **`Browser launch` fails / missing Chromium executable:**
  Run `playwright install chromium` so Chromium is present in your local `ms-playwright` cache (`%LOCALAPPDATA%\ms-playwright` on Windows, `~/Library/Caches/ms-playwright` on macOS, `~/.cache/ms-playwright` on Linux).
