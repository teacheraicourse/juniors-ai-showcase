"""The Juniors with AI showcase server: every child's website at its own hard-to-guess address,
e.g. https://<service>.onrender.com/leo-k7p2x

Start it:  uvicorn app:app --host 0.0.0.0 --port 8000
Every folder in sites/ with a settings.json is one website (make them with add_site.py).
The Gemini keys of a website are in the setting GEMINI_KEYS_<NAME>, e.g. GEMINI_KEYS_LEO = "key1,key2,...,key10"
(<NAME> = the part of the folder name before the "-"). Keys are never in the files."""

import json
import os
from pathlib import Path

import gradio as gr
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, PlainTextResponse

from engine import Engine
from guard import ActivityLog, Limits
from website import build_site

SITES_DIR = Path(os.environ.get("SITES_DIR", Path(__file__).parent / "sites"))
KEYS_FILE = Path(__file__).parent.parent / "showcase_keys.env"    # made by add_site.py; not there on Render

if KEYS_FILE.is_file():               # on this computer: the keys collected by add_site.py
    for line in KEYS_FILE.read_text().splitlines():
        setting, _, value = line.partition("=")
        if setting.startswith("GEMINI_KEYS_") and value:
            os.environ.setdefault(setting.strip(), value.strip())

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def no_search_engines(request, call_next):
    response = await call_next(request)
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    return response


@app.get("/", response_class=HTMLResponse)
def home():
    # On purpose no list of the websites: only people who got a link can find a website.
    return "<h3>🌟 Juniors with AI</h3><p>Use the link to a website that you got from its maker.</p>"


@app.get("/robots.txt", response_class=PlainTextResponse)
def robots():
    return "User-agent: *\nDisallow: /\n"


@app.get("/healthz", response_class=PlainTextResponse)
def healthz():
    return "ok"


def keys_for(folder_name):
    setting = "GEMINI_KEYS_" + folder_name.split("-")[0].upper().replace(" ", "_")
    keys = [k.strip() for k in os.environ.get(setting, "").replace("\n", ",").split(",") if k.strip()]
    return setting, keys


log = ActivityLog()
limits = Limits()
for folder in sorted(SITES_DIR.iterdir()) if SITES_DIR.is_dir() else []:
    settings_file = folder / "settings.json"
    if not settings_file.is_file():
        continue
    setting, keys = keys_for(folder.name)
    settings = json.loads(settings_file.read_text(encoding="utf-8"))
    page = build_site(str(folder), settings, Engine(keys, folder.name.split("-")[0]), log, limits)
    gr.mount_gradio_app(app, page, path=f"/{folder.name}", allowed_paths=[str(folder)],
                        footer_links=["gradio"], ssr_mode=False)
    print(f"🌐 /{folder.name}: {len(keys)} keys" + ("" if keys else f"  ⚠️ set {setting}"), flush=True)
