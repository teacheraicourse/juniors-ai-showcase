# Showcase server: the children's websites online for a week, without Colab

One free Render web service serves every child's website at its own hard-to-guess link, for example
`https://juniors-ai-showcase.onrender.com/leo-k7p2x`.

**What visitors get:**
- **The 5 Gemini tabs are live:** 👋 🧠 🗣️ 🔊 🎙️.
- **🖼️ Image and 🎵 Music show the child's saved results and Suno song.** The free server has no GPU.
- **After 15 minutes without visitors the site sleeps.** The next visitor waits about a minute.

**Protection:**
- Each visitor gets at most 40 Gemini calls per hour, and each website at most 400.
- Search engines are told not to list the sites, and the home page doesn't list them.
- Every action goes into an activity log: the Render log, and a private Google Sheet if you set one up. No IP addresses are kept.

## 1. The children (in Colab, about 5 minutes)

1. Open their notebook. **Section 4** is the last cell; it's the same code as [export_cell.py](export_cell.py).
   - **Older copy without Section 4:** add a new code cell at the end and paste in `export_cell.py`.
2. Run **Section 1**. In Section 4, change `SEND_TO_TEACHER = False` into `True`, and run it.
   - **Why the switch:** it stays `False` so that **Run all** never sends anything by accident.
3. Send `website_export_<name>.zip` (in their Showcase folder, also downloaded) **only to the teacher**.

   **The zip contains their 10 Gemini keys,** read from the same 🔑 Secrets (`G_KEY_01` to `G_KEY_10`) that Section 2 uses.
   It also contains their **`HF_TOKEN`** and **`NGROK_TOKEN`**.
   The cell says what it found, and which names are missing or have "Notebook access" off.
   A missing token is only a warning; missing Gemini keys stop the export.
   The keys are in `keys.txt` and the tokens in `tokens.txt`, inside the zip, never in `settings.json`.

   **Sending:** email or Google Drive sharing with you is fine. Never in a group chat.

**Tip:** the saved picture, music and voices are the **last** ones that child's Colab website made. Make a good one just before exporting.

## 2. You: make the website folders (this computer)

```bash
cd showcase_server
python3 add_site.py ~/Downloads/website_export_leo.zip      # → sites/leo-k7p2x/, prints the link
```

- **It needs no extra libraries.**
- **Keys:** each child's keys go into **`../showcase_keys.env`**. That file is next to this folder, not inside it, so it can't be uploaded to GitHub by mistake, and only you can read it.
  - `app.py` reads it when you test on this computer.
  - It has one line per key setting, for example `GEMINI_KEYS_LEO=AIza…,AIza…`, `HF_TOKEN_LEO=hf_…` and `NGROK_TOKEN_LEO=…`.
  - Only the `GEMINI_KEYS_…` lines go to Render. The website doesn't use the HF and ngrok tokens; they're kept for you.
- **Two children with the same first name:** use `--name leo2` for one of them.
- **A new zip for the same child:** run it again. The child keeps the same folder and the same link.

**Optional test before uploading:**

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app:app --port 8000     # the keys come from ../showcase_keys.env
# open http://localhost:8000/leo-k7p2x
```

## 3. Put it online (once, about 20 minutes)

1. **GitHub:** make a **private** repository and upload the contents of this folder, including `sites/`.
   The repository holds the children's texts and files, but never keys: those stay in `../showcase_keys.env`, outside this folder.
2. **Render** (render.com, sign in with GitHub):
   - Click **New → Blueprint**, choose the repository, and click Apply. It reads [render.yaml](render.yaml): a free Python web service.
   - Under **Environment**, add one setting per child: `GEMINI_KEYS_LEO`, `GEMINI_KEYS_MIA`, …. Copy them from `../showcase_keys.env`: the part before `=` is the name, the part after it is the value. If Render offers **Add from .env**, you can paste the whole file at once.
   - Remove the example `GEMINI_KEYS_LEO` line if no child is called Leo.
   - Then **Manual Deploy**.
3. **Check:** the Render log shows one line per site, like `🌐 /leo-k7p2x: 10 keys`. A `⚠️ set GEMINI_KEYS_…` line means that child's keys are missing.
4. **Send each child their own link:** `https://<service name>.onrender.com/<folder name>`.

**Later changes:** change files in the repository and Render deploys again. The links stay the same.

## 4. The activity log in a Google Sheet (optional, about 20 minutes)

Without it, the log is only on the Render **Logs** page, and I haven't checked how long Render keeps it. With it:
- **Every action is a row:** time, site, visitor code, the visitor's name (if they typed one), tab, what was asked, the result, and the start of the answer.
- **Visitor code:** a random code for one browser visit.

1. **Google Cloud project:** go to console.cloud.google.com, make a new project, and turn on **Google Sheets API** (APIs & Services → Library).
2. **Service account:**
   - Go to **IAM & Admin → Service accounts → Create**. It needs no roles.
   - Open it, then go to **Keys → Add key → JSON**. A file downloads.
3. **The Sheet:**
   - Make a new Google Sheet and **Share** it with the service account's email (`…@….iam.gserviceaccount.com`) as **Editor**.
   - The Sheet ID is the long part of its link: `docs.google.com/spreadsheets/d/<ID>/edit`.
4. **In Render → Environment:**
   - `LOG_SHEET_ID` = the ID.
   - `GOOGLE_SERVICE_ACCOUNT_JSON` = the whole content of the JSON file.

   Then delete the downloaded JSON file.
5. **Check:** after a deploy the Render log says `📒 Activity log: Google Sheet connected`.

## Settings (Render → Environment, all optional)

| Setting | Normal value | What it does |
|---|---|---|
| `LIMIT_PER_VISITOR_HOUR` | 40 | Gemini calls one visitor may make per hour: 1 chat answer = 1, Talk = 3, Two AIs = number of turns, twice as many with voices |
| `LIMIT_PER_SITE_HOUR` | 400 | The same for one whole website. This also covers a visitor who reloads the page to get a new visitor code. |
| `LOG_TIMEZONE` | Europe/Amsterdam | The time zone of the log |

## 5. After the week

1. **Render:** the service → **Settings → Suspend**. All links stop at once.
2. **Keys:**
   - Remove the `GEMINI_KEYS_…` settings in Render.
   - Delete `../showcase_keys.env` (it also holds the HF and ngrok tokens), and the children's zips from your Downloads.
   - The children can delete those keys in Google AI Studio if they don't need them any more.

## Limits to know

- **Render's free plan is 750 hours a month per account.** One service that never sleeps uses about 744, so this fits, but don't run a second free service on the same account.
- **Visitors can't make new pictures or music,** and new results aren't saved: the server's disk is wiped when it sleeps.
- **The microphone needs https.** Render links are https.
- **Phone uploads:** .mp3, .m4a and .ogg uploads go to Gemini as they are.
- **The model names are the ones from the notebook** (`gemini-3.1-flash-lite` and others), in [engine.py](engine.py).

## The files

| File | What it is |
|---|---|
| [app.py](app.py) | The server: finds the sites, gives each its keys, serves it at `/<folder name>` |
| [website.py](website.py) | One child's website: the same tabs as Section 3 of the notebook |
| [engine.py](engine.py) | The Gemini functions of Section 2 (ask, talk, speak, transcribe, voice turn), without Colab |
| [guard.py](guard.py) | The visitor limits and the activity log |
| [export_cell.py](export_cell.py) | The cell the children paste into their notebook |
| [add_site.py](add_site.py) | Turns a child's zip into a folder in `sites/` |
| [render.yaml](render.yaml), [requirements.txt](requirements.txt), [.python-version](.python-version) | What Render needs |
