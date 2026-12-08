<p align="center">
  <img src="brand/png/app/cvora-app-256.png" width="96" alt="CVora logo">
</p>

<h1 align="center">CVora</h1>

<p align="center">
  <b>Your resume, tailored to every job you apply for, without inventing anything.</b><br>
  A Windows desktop assistant that works alongside LinkedIn and Indeed.
</p>

<p align="center">
  <img src="docs/screenshots/home-light.png" width="49%" alt="CVora home screen, light mode">
  <img src="docs/screenshots/home-dark.png" width="49%" alt="CVora home screen, dark mode">
</p>

---

## Contents

- [What CVora does](#what-cvora-does)
- [Install](#install)
- [Set up (one time, about 3 minutes)](#set-up-one-time-about-3-minutes)
- [Everyday use](#everyday-use)
- [Review a tailored resume](#review-a-tailored-resume)
- [The floating orb](#the-floating-orb)
- [The app, screen by screen](#the-app-screen-by-screen)
- [Light and dark mode](#light-and-dark-mode)
- [Check CVora: when something doesn't work](#check-cvora-when-something-doesnt-work)
- [AI: offline or with Claude](#ai-offline-or-with-claude)
- [Privacy](#privacy)
- [Troubleshooting](#troubleshooting)
- [For developers](#for-developers)

---

## What CVora does

You look for jobs the way you already do. When you click **Apply** on a LinkedIn or Indeed job, CVora:

1. **Reads the job posting** from the page you have open.
2. **Analyzes it**: required skills, preferred skills, years of experience, education and certificates.
3. **Compares it with your Master Resume**, the one verified copy of your experience that you keep in CVora.
4. **Tailors a copy for this job**: it reorders your skills, rewords your summary and highlights the experience
   that matters. Each change is fact-checked against your Master Resume, so a skill, number or job title you
   don't have can never appear.
5. **Builds a clean, single-column PDF** with LaTeX and checks that it can be read by applicant tracking systems
   (real selectable text, standard section names, one page where possible).
6. **Lets you know** through the floating orb on your desktop that the resume is ready to review.

You stay in control: you see every change, the reason for it and the line of your resume it's based on, and
you can reject or rewrite any of them. **CVora never submits an application for you.**

## Install

| | |
|---|---|
| **System** | Windows 10 or 11, 64-bit |
| **Browser** | Google Chrome or Microsoft Edge (for automatic job detection) |
| **Disk** | About 250 MB |
| **Admin rights** | Not needed; CVora installs for your user only |

1. Run **`CVora-Setup-0.1.0.exe`**. (Developers: build it with `packaging\build.ps1`, see
   [For developers](#for-developers).)
2. Windows SmartScreen may warn you the first time, because the installer isn't code-signed yet.
   Click **More info › Run anyway**.
3. Choose whether CVora should **start when you sign in to Windows**. You can change this later in
   *Settings › Desktop*.
4. CVora opens and the **setup window** appears.

CVora runs in the background: the floating orb sits on your desktop and an icon sits in the system tray
(next to the clock). Closing the window doesn't quit CVora; use **Quit CVora** in the tray icon's menu for that.

## Set up (one time, about 3 minutes)

CVora needs two things before it can tailor resumes: **your Master Resume** and **the browser extension**.
The setup window walks you through both and opens by itself until they're done. You can reopen it any time with
**Continue setup** on the Home screen.

### Step 1: Your Master Resume

<p align="center"><img src="docs/screenshots/setup-1-light.png" width="520" alt="Setup step 1: import your resume"></p>

1. Click **Import my resume** and choose your existing resume: **PDF**, **Word (.docx)** or **text**.
2. CVora reads it and fills in **My profile**. Check each tab: *Personal and skills*, *Experience*,
   *Projects*, *Education* and *Other*.
3. Fix anything it misread, add anything that's missing, then click **Save**.

> Everything CVora ever writes comes **only** from what you save here. The more complete and accurate your
> Master Resume, the better your tailored resumes. CVora never changes your Master Resume by itself.

<p align="center"><img src="docs/screenshots/profile-light.png" width="80%" alt="My profile screen"></p>

### Step 2: Connect your browser

<p align="center"><img src="docs/screenshots/setup-2-light.png" width="520" alt="Setup step 2: connect your browser"></p>

The CVora extension notices when you click **Apply** and sends that job to CVora. It talks only to CVora on your
own computer.

1. In Chrome, open **`chrome://extensions`** (in Edge, **`edge://extensions`**).
2. Turn on **Developer mode** (top right in Chrome, left sidebar in Edge).
3. Click **Load unpacked** and choose the extension folder shown in the setup window. Use **Copy** or
   **Open folder** to find it. After a normal install it's `%LOCALAPPDATA%\Programs\CVora\extension`, or
   `extension` inside whichever folder you installed CVora to.
4. Click the **puzzle-piece icon** in the browser toolbar and **pin** CVora so its icon is always visible.
5. Click the **CVora icon**, paste the **pairing code** from the setup window (use **Copy code**) and click **Connect**.
6. The setup window switches to **Connected** by itself. That's it.

> The pairing code stops other programs and websites from talking to CVora. If you ever click **New code** in
> Settings, paste the new one into the extension again.

### Step 3: How it works

<p align="center"><img src="docs/screenshots/setup-3-light.png" width="520" alt="Setup step 3: how it works"></p>

A short recap of the everyday flow. Click **Finish**, and you're ready.

## Everyday use

### On LinkedIn or Indeed (automatic)

1. Open a job posting.
2. Click **Apply** (or **Easy Apply**) as you normally would.
3. Watch the orb: it shows *Apply detected*, then works through *reading*, *analyzing*, *tailoring* and
   *building the PDF*. This takes a few seconds offline, a little longer with AI.
4. The orb turns **mint green**, and a small message says your resume is ready. **Click the orb** to review it.
5. Download the PDF and attach it to your application.

Want a resume as soon as you open a job, without clicking Apply? Choose
*Settings › Resume generation › As soon as I open a job posting*.

### On any other job site

- **Scan this page:** click the CVora icon in the browser toolbar, then **Scan this page**. CVora reads the job
  you're looking at. It works on most career sites that publish standard job data.
- **Paste it yourself:** on CVora's Home screen click **Tailor for a job**, paste the job description and add the
  job title and company.

## Review a tailored resume

Click the orb, or open any resume from **Home** or **Resumes**. Each resume opens in its own workspace with three
tabs.

### Preview

<p align="center"><img src="docs/screenshots/workspace-preview-light.png" width="85%" alt="Resume preview"></p>

- See the finished PDF exactly as an employer will. Zoom with **−** and **+**, and change pages with the arrows.
- The line above the preview confirms CVora's checks, for example *PDF checked: 1 page, text is selectable*.
- **Download PDF** saves it with a clear file name: your name, the company and the job title.
- **Open externally** opens it in your usual PDF viewer. **Regenerate** builds a fresh version.
- Every version is kept. Switch between them with the **Version** menu.

### Changes

<p align="center"><img src="docs/screenshots/workspace-changes-light.png" width="85%" alt="Changes tab"></p>

Every change CVora made is listed with:

- **Before** and **after**,
- **Why** it was made (for example, *adds the skills this job asks for that you have*),
- **Based on**: the exact lines of your Master Resume that prove it.

What you can do:

- **Untick** *Use this change* to reject a change.
- Click **Edit text** to write it your own way.
- Use **Accept all** or **Reject all** for everything at once.
- Click **Apply my choices** to rebuild the PDF with your decisions.

Changes marked **Blocked** failed CVora's fact check, for example a number or skill that isn't in your
profile. They're shown so you know, but they're never used.

### Job match

<p align="center"><img src="docs/screenshots/workspace-match-light.png" width="85%" alt="Job match tab"></p>

- **Match score** (0–100) with its full calculation. The score is made up of **required** skills (60 points),
  **preferred** skills (20), **experience** (10) and **education and certifications** (10). Parts a posting
  doesn't mention are left out and the rest scaled up to 100. A partial match counts half.
- **Requirements table:** every requirement in the posting, whether you meet it, and the **evidence** from your
  profile.
- **Gaps to be honest about:** what the job asks for that your profile doesn't show. These are worth adding to your Master Resume
  *if they're true*, or preparing for in the interview.
- **Open job posting** goes back to the original page. **Regenerate resume** rebuilds after you update your
  profile.

## The floating orb

The orb is a small, always-on-top button that shows what CVora is doing. It glows softly and turns a different
colour for each state:

<p align="center">
  <img src="docs/screenshots/orb-states-dark.png" alt="Orb states on a dark desktop"><br>
  <img src="docs/screenshots/orb-states-light.png" alt="Orb states on a light desktop">
</p>

| Orb | Meaning | What to do |
|---|---|---|
| Violet ring, slow glow | Ready and waiting | Nothing |
| Small dot on top | A job page is open | Click **Apply** when you're ready |
| Bright violet ring | Apply detected | Wait a few seconds |
| Moving arcs | Reading, analyzing, tailoring | Wait |
| Filling ring | Building the PDF | Almost done |
| **Mint ring** | **Your resume is ready** | **Click the orb** |
| Coral ring | Something went wrong | Click the orb for details |

- **Click** it to open CVora (or the resume that's ready).
- **Drag** it anywhere. CVora remembers where you put it and brings it back if you unplug a monitor.
- **Right-click** it for quick actions: open CVora, add a job, cancel the current resume, pause detection, hide the orb.
- Change its **size** (small, medium, large), turn the **glow** off, or hide it in *Settings › Desktop*.
- **Ctrl + Alt + C** opens CVora from anywhere.

## The app, screen by screen

CVora has four sections in the sidebar.

### Home

<p align="center"><img src="docs/screenshots/home-new-light.png" width="85%" alt="Home screen on a new install"></p>

Home always tells you the next step:

- **Setup card:** what's still missing (Master Resume, browser connection) and a button to finish it.
- **Tailor for a job:** paste a job description to make a resume by hand.
- **Import my resume:** read a PDF, Word or text resume into your profile.
- **Check CVora:** test that everything works (see [below](#check-cvora-when-something-doesnt-work)).
- **Recent resumes:** your latest tailored resumes with their match scores. Click **Open** to review one.

### Resumes

<p align="center"><img src="docs/screenshots/resumes-light.png" width="85%" alt="Resumes list"></p>

Every tailored resume you've made, newest first, with the company, date and match score. **Search** by company
or job title. Open one to review it, or delete the ones you no longer need.

### My profile

Your **Master Resume**, split into tabs: *Personal and skills*, *Experience*, *Projects*, *Education* and *Other*
(certifications, languages, awards).

- **Add**, **Remove**, **Move up** and **Move down** manage entries. Put achievements one per line.
- **Import** reads an existing resume. **Save** stores your changes; **Discard changes** undoes them.

### Settings

<p align="center"><img src="docs/screenshots/settings-light.png" width="85%" alt="Settings screen"></p>

| Section | What's in it |
|---|---|
| **Appearance** | System, Light or Dark |
| **AI** | Offline (built in) or Anthropic Claude with your API key, and a connection test |
| **Browser extension** | Connection status, pairing code (**Copy**, **New code**), setup help |
| **Resume generation** | When to make a resume (on Apply, on opening a job, or only when you ask), pause detection |
| **Desktop** | Show or hide the orb, its size and glow, start with Windows, start in the background, Ctrl+Alt+C |
| **Privacy** | Where your data is kept, **Open data folder**, **Delete all my data** |
| **About** | Version and **Open logs** |

The **Check CVora** button is at the top right.

## Light and dark mode

CVora follows your Windows light or dark setting by default and switches when Windows does. To choose yourself:

- click **Dark mode** / **Light mode** at the bottom of the sidebar, or
- go to *Settings › Appearance* and pick **System**, **Light** or **Dark**.

| Light | Dark |
|---|---|
| <img src="docs/screenshots/workspace-changes-light.png" alt="Changes tab, light"> | <img src="docs/screenshots/workspace-changes-dark.png" alt="Changes tab, dark"> |
| <img src="docs/screenshots/workspace-match-light.png" alt="Job match, light"> | <img src="docs/screenshots/workspace-match-dark.png" alt="Job match, dark"> |
| <img src="docs/screenshots/resumes-light.png" alt="Resumes, light"> | <img src="docs/screenshots/resumes-dark.png" alt="Resumes, dark"> |
| <img src="docs/screenshots/settings-light.png" alt="Settings, light"> | <img src="docs/screenshots/settings-dark.png" alt="Settings, dark"> |
| <img src="docs/screenshots/setup-2-light.png" alt="Setup, light"> | <img src="docs/screenshots/setup-2-dark.png" alt="Setup, dark"> |

The orb keeps its dark look in both modes so it stands out on any wallpaper.

## Check CVora: when something doesn't work

If clicking Apply doesn't seem to do anything, open **Check CVora** from Home or Settings. It tests each part
and gives you a button to fix whatever isn't working.

<p align="center">
  <img src="docs/screenshots/check-light.png" width="45%" alt="Check CVora, light">
  <img src="docs/screenshots/check-dark.png" width="45%" alt="Check CVora, dark">
</p>

| Check | Green means | If it isn't green |
|---|---|---|
| **Master Resume** | Your profile is saved | **Set it up**: import or fill in your resume, then **Save** |
| **Browser extension** | The extension is connected | **Connect browser**: load the extension and paste the pairing code |
| **Job detection** | CVora will react when you click Apply | Turn off *Pause job detection* in Settings |
| **AI** | Shows whether you're offline or using Claude | Optional; see [AI](#ai-offline-or-with-claude) |
| **PDF engine** | PDFs can be built on this computer | Open *Settings › About › Open logs* and check `cvora.log` |

**CVora tailors a resume when all of these are green.**

## AI: offline or with Claude

- **Offline (default):** CVora analyzes and tailors with built-in rules. Nothing leaves your computer.
- **Anthropic Claude (optional):** stronger requirement analysis and better-written summaries and bullets.
  1. Get an API key from the Anthropic Console.
  2. In *Settings › AI* choose **Anthropic Claude**, paste the key and click **Save key**. It's stored in Windows
     Credential Manager, not in a file.
  3. Read what is sent and tick **Allow**. Click **Test connection** to check it.

With or without AI, every line still goes through the same fact check against your Master Resume, and the PDF is
always assembled by CVora itself.

## Privacy

- Your profile, jobs and resumes are stored **only on this computer** (`%LOCALAPPDATA%\CVora`).
- API keys are kept in **Windows Credential Manager**.
- With AI turned on, CVora sends the job description and your Master Resume **without your name, email, phone
  number or links**, only while making a resume, and only after you allow it.
- The extension talks **only to CVora on your computer** (127.0.0.1) and needs the pairing code. It reads the job
  page you have open, keeps **no browsing history** and takes **no screenshots**.
- Jobs you only look at aren't saved. Logs never contain resume content.
- *Settings › Privacy › Delete all my data* removes everything. Uninstalling asks whether to delete it too.

## Troubleshooting

| Problem | What to do |
|---|---|
| Clicking Apply does nothing | Open **Check CVora** and fix whatever isn't green |
| Extension says *CVora isn't running* | Start CVora from the Start menu (it then lives in the tray) |
| Extension says *The pairing code changed* | Copy the code again from *Settings › Browser extension* |
| *Port 47821 is in use* | Another program is using CVora's port. Close it and restart CVora |
| A job isn't detected | LinkedIn and Indeed change their pages often. Use **Scan this page** or **Tailor for a job** |
| The orb disappeared | Turn on *Settings › Desktop › Show the floating orb*, or press **Ctrl+Alt+C** |
| PDF build failed | *Settings › About › Open logs* and check `cvora.log` |
| Check the whole installation | Run `CVora.exe --selftest`; the report is saved as `selftest.json` in the logs folder |

**Limits worth knowing**

- PDFs support Latin-script text. Arabic and other scripts aren't supported in the PDF yet, and CVora tells you when
  something can't be printed.
- No tool can guarantee how every applicant tracking system reads a resume. CVora's single-column layout with real
  text and standard section names is the format most systems handle best.

A longer guide is in [docs/USER_GUIDE.md](docs/USER_GUIDE.md).

## For developers

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install PySide6-Essentials==6.12.0 pyinstaller==6.22.3 keyring==25.7.0 pytest==9.2.0 pydantic httpx pypdf pypdfium2 pdfplumber pillow anthropic websocket-client==1.8.0
```

| Task | Command |
|---|---|
| Run from source | `.venv\Scripts\python -m cvora` |
| Run the tests | `.venv\Scripts\python -m pytest` (quit CVora first; browser tests need port 47821) |
| Self-test | `.venv\Scripts\python -m cvora --selftest` |
| Build the installer | `powershell -ExecutionPolicy Bypass -File packaging\build.ps1` |
| Regenerate these screenshots | `.venv\Scripts\python docs\screenshots\make_screenshots.py` |

**Built with:** Python 3.12, Qt (PySide6), SQLite, Tectonic (LaTeX), a Manifest V3 browser extension, and the
official Anthropic SDK.

Project layout, the Tectonic setup and the rules that keep CVora honest are in
[docs/DEVELOPMENT.md](docs/DEVELOPMENT.md). Feature status with test evidence is in [TRACKER.md](TRACKER.md).
Brand assets: [brand/README.md](brand/README.md). Third-party licences: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

> Screenshots use a fictional sample profile (*Maya Haddad*) and are generated automatically from the real app.
