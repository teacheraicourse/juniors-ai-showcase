# ✏️ To send your website to your teacher: change False into True, and run this cell.
#    (It stays False so that "Run all" never sends anything by accident.)
SEND_TO_TEACHER = False

# It makes ONE file, website_export_<your name>.zip, in your Showcase folder in Google Drive,
# and also downloads it. Send that file ONLY to your teacher.
# 🔑 The file also contains your 10 Gemini keys, HF_TOKEN and NGROK_TOKEN (from 🔑 Secrets),
#    so your teacher's server can use them: never send it in a group chat.
# (This is Section 4 of My_AI_Showcase.ipynb. Older copy of the notebook without Section 4?
#  Add a new code cell at the end, paste this into it, run Section 1, then run this cell.)

import json, os, zipfile


def send_to_teacher():
    from google.colab import drive, files, userdata
    if "MY_NAME" not in globals():
        raise SystemExit("❌ First run Section 1 (My settings), then run this cell again.")

    if not os.path.isdir("/content/drive/MyDrive"):
        drive.mount("/content/drive")
    folder = globals().get("SHOWCASE_FOLDER", "/content/drive/MyDrive/2026_AI_Course/Showcase")
    os.makedirs(folder, exist_ok=True)

    setting_names = ["MY_NAME", "WEBSITE_TITLE", "WEBSITE_SUBTITLE", "TABS", "TAB_NAMES", "MY_BEST_PROJECT",
                     "MY_DOC_LINK", "PERSONA", "PERSONA_EXAMPLES", "PERSONA_WELCOME", "KNOBS", "PERSONA_1",
                     "PERSONA_2", "TWO_AIS_TOPIC", "TWO_AIS_TURNS", "VOICE_1", "VOICE_2", "MY_VOICE",
                     "VOICE_EXAMPLES", "TALK_GREETING", "IMAGE_EXAMPLES", "MUSIC_EXAMPLES",
                     "MY_SONG_FILE", "MY_SONG_TITLE"]
    settings = {name: globals()[name] for name in setting_names if name in globals()}
    settings_text = json.dumps(settings, ensure_ascii=False, indent=2)
    if "AIza" in settings_text:             # Google keys start with AIza: they belong in 🔑 Secrets, not here
        raise SystemExit("❌ One of your settings contains a key (AIza...). Remove it from Section 1 first.")

    def secret(name):
        """The value of one 🔑 Secret, or "" when it is not there (or 'Notebook access' is off)."""
        try:
            return (userdata.get(name) or "").strip()
        except Exception:
            return ""

    key_names = [f"G_KEY_{n:02d}" for n in range(1, 11)]     # the same 10 key names as in Section 2
    found = {name: secret(name) for name in key_names}
    missing = [name for name, key in found.items() if not key or "," in key or "\n" in key]
    keys = [key for name, key in found.items() if name not in missing]
    print(f"🔑 Found {len(keys)} of {len(key_names)} keys")
    if missing:
        print("   Not found (check the name and switch 'Notebook access' ON):", ", ".join(missing))
    if not keys:
        raise SystemExit("❌ No keys found: the website cannot talk without them. Look at the 🔑 Secrets box.")

    tokens = {}
    for name in ["HF_TOKEN", "NGROK_TOKEN"]:                 # your Hugging Face and ngrok tokens
        token = secret(name)
        if token and "\n" not in token:
            tokens[name] = token
            print(f"🔑 {name} found")
        else:
            print(f"   ⚠️ {name} not found (check the name and switch 'Notebook access' ON)")

    saved_files = ["backup_two_ais.txt", "backup_two_ais_voice.wav", "backup_two_ais_voice.txt",
                   "backup_voice.wav", "backup_talk.wav", "backup_talk.txt", "backup_image.png",
                   "backup_image.txt", "backup_music.wav", "backup_music.mp3"]
    song = settings.get("MY_SONG_FILE", "")
    zip_name = os.path.join(folder, f"website_export_{str(settings.get('MY_NAME', '')).strip().lower() or 'me'}.zip")
    with zipfile.ZipFile(zip_name, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("settings.json", settings_text)
        z.writestr("keys.txt", ",".join(keys))
        z.writestr("tokens.txt", "".join(f"{name}={value}\n" for name, value in tokens.items()))
        for name in saved_files + ([song] if song else []):
            path = os.path.join(folder, name)
            if os.path.isfile(path):
                z.write(path, os.path.basename(name))
                print("   ✅", os.path.basename(name))
            elif name == song:
                print(f"   ⚠️ Your song {song} is not in {folder}: it will not be on the website")

    print(f"\n📦 Ready: {zip_name}  ({os.path.getsize(zip_name) // 1024} KB)")
    print("   🔑 It contains your keys: send it ONLY to your teacher (not in a group chat).")
    print("   Your saved picture, music and voices are the LAST ones your website made:")
    print("   make a new one first (Section 3) if you want to show another one.")
    files.download(zip_name)


if SEND_TO_TEACHER:
    send_to_teacher()
else:
    print("ℹ️ Section 4 is off. To send your website to your teacher: change SEND_TO_TEACHER = False into True,")
    print("   and run this cell again.")
