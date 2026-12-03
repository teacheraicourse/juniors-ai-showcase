"""Turn a child's website_export_<name>.zip into a website folder in sites/.

    python add_site.py website_export_leo.zip            -> sites/leo-k7p2x/  (a new random ending)
    python add_site.py website_export_leo.zip --name leo2  (when two children have the same first name)

Running it again for the same child keeps the same folder (and so the same link) and replaces its files.
Only settings.json and the known saved files are taken from the zip: nothing else is unpacked.
The child's keys and tokens (keys.txt and tokens.txt in the zip) are NOT put in sites/: they go into ../showcase_keys.env, outside
this folder, so they never end up on GitHub. app.py reads that file when you test on this computer."""

import argparse
import json
import re
import secrets
import string
import zipfile
from pathlib import Path

SITES = Path(__file__).parent / "sites"
KEYS_FILE = Path(__file__).parent.parent / "showcase_keys.env"     # outside the folder that goes to GitHub
KNOWN = {"settings.json", "backup_two_ais.txt", "backup_two_ais_voice.wav", "backup_two_ais_voice.txt",
         "backup_voice.wav", "backup_talk.wav", "backup_talk.txt", "backup_image.png", "backup_image.txt",
         "backup_music.wav", "backup_music.mp3"}
SONG_ENDINGS = (".mp3", ".wav", ".m4a", ".ogg")
MAX_BYTES = 30 * 1024 * 1024


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("zip")
    parser.add_argument("--name", help="the short name in the link and in GEMINI_KEYS_<NAME> (default: MY_NAME)")
    args = parser.parse_args()

    with zipfile.ZipFile(args.zip) as z:
        settings = json.loads(z.read("settings.json").decode("utf-8"))
        if "AIza" in json.dumps(settings):
            raise SystemExit("❌ settings.json contains a Google key: ask the child to remove it and export again.")
        name = re.sub(r"[^a-z0-9]", "", (args.name or settings.get("MY_NAME", "")).lower())
        if not name:
            raise SystemExit("❌ No usable name: give one with --name")
        song = Path(settings.get("MY_SONG_FILE") or "").name
        wanted = KNOWN | ({song} if song.lower().endswith(SONG_ENDINGS) else set())

        found = {}                                 # setting name -> value, e.g. GEMINI_KEYS_LEO, HF_TOKEN_LEO
        if "keys.txt" in z.namelist():
            keys = [k.strip() for k in z.read("keys.txt").decode("utf-8").split(",") if k.strip()]
            if keys:
                found[f"GEMINI_KEYS_{name.upper()}"] = ",".join(keys)
                print(f"   🔑 {len(keys)} Gemini keys")
        if "tokens.txt" in z.namelist():
            for line in z.read("tokens.txt").decode("utf-8").splitlines():
                token_name, _, value = line.partition("=")
                if token_name in ("HF_TOKEN", "NGROK_TOKEN") and value.strip():
                    found[f"{token_name}_{name.upper()}"] = value.strip()
                    print(f"   🔑 {token_name}")
        if found:
            lines = [line for line in (KEYS_FILE.read_text().splitlines() if KEYS_FILE.exists() else [])
                     if line.partition("=")[0] not in found]
            KEYS_FILE.touch(mode=0o600)            # private from the start: only you can read it
            KEYS_FILE.write_text("\n".join(lines + [f"{k}={v}" for k, v in found.items()]) + "\n")
            KEYS_FILE.chmod(0o600)
            print(f"   → saved in {KEYS_FILE} (not in sites/, not for GitHub)")
        if f"GEMINI_KEYS_{name.upper()}" not in found:
            print("   ⚠️ No Gemini keys in this zip (keys.txt): add them to Render yourself")

        existing = sorted(SITES.glob(f"{name}-*"))
        if existing:
            folder = existing[0]
            for old in folder.iterdir():
                old.unlink()
        else:
            ending = "".join(secrets.choice(string.ascii_lowercase + string.digits) for _ in range(5))
            folder = SITES / f"{name}-{ending}"
        folder.mkdir(parents=True, exist_ok=True)

        for info in z.infolist():
            base = Path(info.filename).name
            if info.filename in ("keys.txt", "tokens.txt"):
                continue
            if base != info.filename or base not in wanted:
                print(f"   skipped: {info.filename}")
                continue
            if info.file_size > MAX_BYTES:
                print(f"   skipped (too big): {info.filename}")
                continue
            (folder / base).write_bytes(z.read(info))
            print(f"   ✅ {base}")

    print(f"\n🌐 Website folder: sites/{folder.name}")
    print(f"   Link (after deploying): https://<your-service>.onrender.com/{folder.name}")
    print(f"   Keys setting on Render:  GEMINI_KEYS_{name.upper()}  (copy its line from {KEYS_FILE.name})")


if __name__ == "__main__":
    main()
