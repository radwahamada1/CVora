# CVora user guide

CVora tailors your resume for each job you apply to. You browse jobs as usual; when you click **Apply**,
CVora reads the posting, compares it with your Master Resume, writes a tailored version, and builds a PDF.
You review it and decide what to use. CVora never submits applications for you.

## 1. First run

1. **Master Resume.** Open *Master Resume*. Click **Import resume…** to read an existing PDF, Word (.docx) or
   text file, or fill in the sections by hand. Check every section, then click **Save Master Resume**.
   Everything CVora writes later comes only from what's saved here.
2. **Browser extension** (Chrome or Edge, one-time setup, about a minute):
   1. Open `chrome://extensions` (or `edge://extensions`) and turn on **Developer mode**.
   2. Click **Load unpacked** and choose the `extension` folder inside the CVora install folder
      (Start menu › CVora › *CVora browser extension folder*).
   3. Click the CVora toolbar icon, paste the pairing code from *Settings › Browser extension*, click **Connect**.
3. **AI (optional).** CVora works offline with built-in rules. For stronger tailoring, choose *Anthropic Claude* in
   *Settings › AI*, save your API key, and allow data sharing. The settings page says exactly what is sent.

## 2. Everyday use

- Open a job on **LinkedIn** or **Indeed** and click **Apply**. The orb shows progress: reading, analyzing,
  tailoring, building the PDF, then a mint ring when your resume is ready. Click the orb to review.
- On any other site, open the CVora extension and click **Scan this page**, or use **Add a job manually**
  in the app (paste the description).
- *Settings › Resume generation* lets you choose when CVora makes a resume: on Apply (default), as soon as you
  open a job, or only when you ask.

## 3. Reviewing a resume

- **Job analysis** shows the requirements, which ones your profile matches (with the entries that prove it),
  the gaps, and the match score with its calculation:
  required 60, preferred 20, experience 10, education and certifications 10; parts that don't apply to a
  posting are left out and the rest scaled to 100. A partial match counts half.
- **Resume editor** lists every change with before/after, the reason, and the profile entries it's based on.
  Untick a change to reject it, or click **Edit text** to write it yourself, then **Apply my choices**.
  Changes marked *Blocked* failed CVora's fact check (for example a number or skill not in your profile)
  and are never used.
- **Preview** shows the PDF. **Download PDF** saves it with your name, the company and the job title.
  Each regeneration is kept as a separate version.

## 4. The orb

Drag it anywhere; CVora remembers the spot and brings it back on screen if a monitor is disconnected.
Right-click it for quick actions. Hide or resize it in *Settings › Desktop*. Ctrl+Alt+C opens CVora from anywhere.

| Orb | Meaning |
|---|---|
| Faint ring | Ready |
| Small dot at the top | A job page is open |
| Full violet ring | Apply detected |
| Moving arcs | Reading, analyzing, tailoring |
| Filling ring | Building the PDF |
| Mint ring | Your resume is ready |
| Coral ring | Something went wrong; click for details |

## 5. Privacy

- Your profile, jobs and resumes are stored only on this computer (`%LOCALAPPDATA%\CVora`).
- API keys are kept in Windows Credential Manager.
- With AI enabled, CVora sends the job description and your Master Resume **without your name, email, phone
  number or links** to the provider you chose, only while making a resume, and only after you allow it.
  Importing a resume with AI sends its text with your email, phone number and links removed (your name stays).
- The extension talks only to CVora on this computer. It reads the job page you have open, keeps no browsing
  history and takes no screenshots. Jobs you only look at are not saved.
- *Settings › Privacy › Delete all my data* removes everything. Uninstalling CVora asks whether to delete it.

## 6. Limits worth knowing

- LinkedIn and Indeed change their pages often. If CVora can't read a job, use **Scan this page** or add it manually.
- Resume PDFs support Latin-script text. Arabic and other scripts aren't supported in the PDF yet; CVora tells
  you when something can't be printed.
- No tool can guarantee how every applicant tracking system reads a resume. CVora's layout is single-column
  with real, selectable text and standard section names, which most systems handle well.
- The installer isn't code-signed yet, so Windows SmartScreen may warn the first time you run it.

## 7. Troubleshooting

| Problem | What to do |
|---|---|
| Extension says "CVora isn't running" | Start CVora (it lives in the tray). |
| "The pairing code changed" | Copy the code again from *Settings › Browser extension*. |
| "Port 47821 is in use" | Another program uses CVora's port. Close it and restart CVora. |
| A job isn't detected | Use **Scan this page** in the extension, or **Add a job manually**. |
| PDF build failed | Open *Settings › About › Open logs* and check `cvora.log`. |
| Check the installation | Run `CVora.exe --selftest`; the report is saved in the logs folder as `selftest.json`. |
