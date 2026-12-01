# RedmondHR

Manager-only HR toolkit for **Redmond & Associates**.

RedmondHR helps a manager keep employee records, expiry reminders, roles/specialties, and review/disciplinary uploads on a local machine. It sits **alongside** company-wide cloud storage — large shared company documents and general info can continue to live there; this app focuses on manager HR workflows.

**Out of scope for this MVP:** cloud hosting, payroll, leave management, mobile apps, RigReady.

---

## Features

### Employee records (CRUD)
- Name, date of birth, phone, address
- Driver's license number + expiration
- Health card number + expiration (Canadian personal information, treat as sensitive)
- Hire / start date (stored as both date_of_hire and company_start_date), wage, notes
- Phone, Ontario driver's licence, and health card format when you leave the field. A postal code in the address becomes A1A 1A1. Saving without JavaScript uses the same rules.
- Hourly wage: a decimal is dollars (25.5 becomes $25.50). 1 or 2 digits are whole dollars (25 becomes $25.00). 3 or 4 digits use the last two as cents (2550 becomes $25.50, 875 becomes $8.75). 5 or more digits with no decimal stay as typed.
- Role (Mover Year 1-3 / Team Lead / Office Staff) + Specialty (None / AZ / Millwright) + Millwright level when applicable
- Wage and promotion history can be edited. Types are Starting Wage, Wage change, and Promoted to Team Lead. Add to history needs an effective date. The profile wage follows the latest history amount.
- Uploads: past reviews and disciplinary documents (files on disk; metadata in SQLite)

### Notifications
Shown on the Dashboard as separate boxes. Each box has its own Next days setting (a whole number from 1 to 365). The default is 30 until you change it. The number is saved in the local database and remembered the next time you open RedmondHR. There is no single look-ahead for the whole dashboard.

- Driver's license expiry
- Health card expiry
- Follow-Up Orientation (company start within the last 6 months; due at start + 21 days)
- Probation Over (company start within the last 6 months; due at start + 3 months)
- Birthdays (shows turning age)
- Raises: yearly anniversary of the company start date. Team Leads use their promotion date from wage history instead. A Team Lead with no promotion date is flagged.
- Milestones: every 5 years at the company (5, 10, 15, ...), including Team Leads. Team Leads also get a New TL Bracket at 5 and 10 years from the promotion date.

Birthdays, raises, and milestones stay overdue for 60 days after the date unless cleared, then the next occurrence is used. License and health card expiries stay listed until cleared. Upcoming items use that box's own Next days setting. Dismissed reminders can be Cleared from the dashboard. Clearing plays a short local animation, a quiet ding (with a mute button), and a larger burst when a box empties. When every box is empty the dashboard says nothing is overdue. `/notifications` redirects to the dashboard.

Reports keep their own look-ahead (default 30 days, or `REDMONDHR_WINDOW_DAYS`).

### Employees list sorting
Click column headers to sort (▴ ascending / ▾ descending). Search (`q`) is preserved when toggling.
- `?sort=name|hire|role|specialty|wage` with `?dir=asc|desc` (alias `order=`)
- Natural ascending: name by last name, then first name; hire earliest to latest; role Year 1 to Team Lead, then Office Staff; specialty Millwright (Y2 to Full Cert) to AZ to None; wage low to high when parseable
- Second click on the same header reverses; clicking a different header starts that column ascending

### Reports
- Birthdays
- Yearly raises (start date, or Team Lead promotion date)
- Tenure milestones (5-year company marks, and New TL Bracket at 5 and 10 years)
- CSV export for birthdays, raises, milestones, or all three (`kind=anniversaries` still exports raises)

---

## Requirements

- Python 3.10+ (3.11/3.12 recommended)
- Windows, macOS, or Linux

---

## Install & run (dev / foreground)

For day-to-day offline use on a work laptop, prefer **Offline / double-click start** below.

### Windows-friendly

Open **Command Prompt** or **PowerShell** in this folder (`redmondhr`).

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Then open: [http://127.0.0.1:8000](http://127.0.0.1:8000)

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### Optional manager password

By default the app is open for local use. To require a simple password in the browser:

**Windows (Command Prompt):**
```bat
set REDMONDHR_PASSWORD=your-password-here
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

**Windows (PowerShell):**
```powershell
$env:REDMONDHR_PASSWORD="your-password-here"
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

**macOS / Linux:**
```bash
export REDMONDHR_PASSWORD=your-password-here
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Other useful env vars:
| Variable | Default | Meaning |
|----------|---------|---------|
| `REDMONDHR_PASSWORD` | _(empty)_ | If set, login required |
| `REDMONDHR_SECRET_KEY` | dev default | Cookie signing secret |
| `REDMONDHR_DATA_DIR` | `./data` | SQLite + uploads folder |
| `REDMONDHR_WINDOW_DAYS` | `30` | Default look-ahead for Reports |
| `REDMONDHR_LOAD_DEMO` | `1` | Load demo employees when DB is empty |
| `REDMONDHR_EXIT_WHEN_IDLE` | off | Set by `start-redmondhr.sh` only. Shut down after the browser closes |
| `REDMONDHR_IDLE_GRACE` | `45` | Seconds to wait for the first page to open after launch |
| `REDMONDHR_IDLE_CLOSE_GRACE` | `10` | Seconds to wait after the last page closes, so a refresh can cancel shutdown |

---

## Offline / double-click start

Once dependencies are installed in `.venv`, you can run RedmondHR **without internet**. Starting opens a small console window and your browser. **Closing the browser stops RedmondHR**, and the console window then closes on its own. A normal `uvicorn --reload` run does not do this.

### Windows Desktop + WSL Ubuntu (Adam's setup)

Adam develops in **Ubuntu/WSL** via VS Code. The project lives at:

`\\wsl.localhost\Ubuntu\home\adamredmond\workspace\redmondhr`

His Windows Desktop (OneDrive) is typically:

`C:\Users\AdamRedmond\OneDrive - Redmond Movers\Desktop`

**Important:** CMD cannot use a UNC path as the current directory, and a `.lnk` cannot reliably set `TargetPath` / `WorkingDirectory` to a WSL UNC path (PowerShell `ArgumentException`). The Desktop shortcut therefore launches via `wsl.exe` with `--cd` (Linux path), and `WorkingDirectory` is `%USERPROFILE%` (or System32) — **never** the UNC project path.

#### One-time install inside WSL (needs internet once)

```bash
cd /home/adamredmond/workspace/redmondhr
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
chmod +x start-redmondhr.sh stop-redmondhr.sh
```

#### Drop RedmondHR.lnk on the OneDrive Desktop (PowerShell, run NOW)

From **Windows PowerShell** (any folder — no need to cd into the project):

```powershell
$d="$env:USERPROFILE\OneDrive - Redmond Movers\Desktop"; if(!(Test-Path $d)){$d=[Environment]::GetFolderPath('Desktop')}; $s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d 'RedmondHR.lnk')); $s.TargetPath='wsl.exe'; $s.Arguments='-d Ubuntu --cd /home/adamredmond/workspace/redmondhr -- bash ./start-redmondhr.sh'; $s.WorkingDirectory=$env:USERPROFILE; $s.WindowStyle=1; $s.Description='Start RedmondHR (WSL Ubuntu)'; $s.IconLocation='shell32.dll,165'; $s.Save(); Write-Host "Installed:" $s.FullName
```

That creates **RedmondHR.lnk** which runs:

`wsl.exe -d Ubuntu --cd /home/adamredmond/workspace/redmondhr -- bash ./start-redmondhr.sh`

#### Installer script (detects WSL UNC or accepts flags)

From PowerShell, pointing at the project UNC (or after extracting updates):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "\\wsl.localhost\Ubuntu\home\adamredmond\workspace\redmondhr\install-desktop-shortcut.ps1"
```

Or with explicit flags (no UNC detection needed):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "\\wsl.localhost\Ubuntu\home\adamredmond\workspace\redmondhr\install-desktop-shortcut.ps1" -WslDistro Ubuntu -WslLinuxPath /home/adamredmond/workspace/redmondhr
```

`install-desktop-shortcut.bat` also works when double-clicked from the WSL UNC share **without** `cd`ing into it; pass `--wsl Ubuntu /home/adamredmond/workspace/redmondhr` to force WSL mode. Use `--no-start-menu` to skip the Start Menu entry.

The installer also writes a **RedmondHR.bat** fallback on the Desktop (same `wsl.exe` command) in WSL mode.

Then double-click **RedmondHR** on the Desktop (or Start Menu). A **console window stays open** while the app runs (WindowStyle normal). `start-redmondhr.sh` opens the **Windows** default browser when it detects WSL, then waits in the foreground. **Closing the browser stops RedmondHR**, and that console window closes on its own. No separate stop shortcut is required for normal use.

#### Native Windows project folder (non-WSL)

If the repo is on a real drive letter (not `\\wsl...`), the installer writes a `.lnk` to `start-redmondhr.bat` instead:

```bat
install-desktop-shortcut.bat
start-redmondhr.bat
stop-redmondhr.bat
```

Adam's primary path is **WSL** (closing the browser quits the app, then the console). Native `start-redmondhr.bat` still:
- Use `.venv` (exits with setup instructions if missing; prefers `pythonw` so the server has no console)
- Start uvicorn in the **background** on `http://127.0.0.1:8000`
- Open your default browser
- Append logs to `data\redmondhr.log`
- Write a pid file at `data\redmondhr.pid`
- If already running on port 8000, just open the browser
- Stop with `stop-redmondhr.bat` (native Windows does not yet use the close-window lifecycle)

#### Quit (normal)

**Close the browser.** The open page tells RedmondHR when it is leaving. About 10 seconds later, if no new page has checked in, the server shuts down and the launcher console closes with it. Refreshing, moving between pages, or leaving a tab in the background does not stop it, even if that tab sits for hours. Closing the console window still stops the server if you need to quit sooner.

#### Emergency stop (optional)

Only if the console was killed without cleanup, or you started uvicorn some other way:

```bash
# inside Ubuntu/WSL:
/home/adamredmond/workspace/redmondhr/stop-redmondhr.sh
# or:
wsl.exe -d Ubuntu --cd /home/adamredmond/workspace/redmondhr -- bash ./stop-redmondhr.sh
```

### Linux (AdamLenovo / optional)

#### One-time install (needs internet once)

```bash
cd /path/to/redmondhr
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

#### Start / quit / shortcut

```bash
./start-redmondhr.sh              # console stays open; closing the browser quits and the window closes
./install-desktop-shortcut.sh     # optional: ~/Desktop + app menu (Terminal=true)
# emergency only:
./stop-redmondhr.sh
```

The Linux installer writes a trusted-ish `.desktop` entry with absolute paths and `Terminal=true`. Closing the browser stops the server, and that terminal then closes.

### Dev / foreground (reload)

For development with auto-reload, keep using the classic foreground command from **Install & run** above (`uvicorn … --reload`). That dev server stays up when you close the browser.

---

## Demo / sample data

On first run with an empty database, a few **[DEMO]** employees are inserted automatically so notifications and reports have something to show.

To reload demo rows later:

```bat
.venv\Scripts\python scripts\load_demo.py
.venv\Scripts\python scripts\load_demo.py --force
```

Demo names are prefixed with `[DEMO]` and flagged in the UI. Delete them anytime.

---

## Data layout

```
data/
  redmondhr.db      # SQLite database
  uploads/          # Review / disciplinary files
```

Keep `data/` on a private disk or backup path. Do not commit it to git (see `.gitignore`).

---

## Pushing to GitHub

This project was created as a fresh local app. To put it in an empty GitHub repo:

```bat
git init
git add .
git commit -m "Initial RedmondHR MVP"
git remote add origin https://github.com/YOUR_USER/YOUR_REPO.git
git branch -M main
git push -u origin main
```

Do **not** commit `.venv/`, `data/`, or real passwords.

---

## Future notes

- **Multi-manager:** Today this is a single optional shared password for local use. A future path could add real user accounts, roles, and audit logs while keeping the same SQLite/local-first model (or migrating the DB to a shared host if the team outgrows one machine).
- **Cloud storage:** Continue using company cloud storage for large shared documents and org-wide information. RedmondHR is the manager toolkit for employee HR fields, reminders, and attached review/disciplinary files.

---

## Tests

```bash
python -m unittest discover -s tests
```

Covers Team Lead raise dates, a missing promotion date, the 60 day lookback, 5 year milestones, the 6 month cutoff for orientation and probation, per-box Next days settings, Clear still saving when the page asks for JSON, and shutdown only after the last page closes.

---

## Tech

- Python **FastAPI**
- **SQLite** (local)
- **Jinja2** templates and a small local script for the dashboard (no CDN)
- Local `./data` for database and uploads
