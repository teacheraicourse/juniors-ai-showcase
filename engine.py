"""The Gemini engine of one child's website: the same functions as Section 2 of My_AI_Showcase.ipynb
(ask, talk, speak, transcribe, voice_turn), but without Colab, without a GPU, and safe for many visitors at once.
Each website gets its own Engine with that child's own 10 keys."""

import os
import re
import tempfile
import threading
import time
import uuid
import wave
from difflib import SequenceMatcher

from google import genai
from google.genai import types

# ---- The AI brains (the same names as in the notebook) ------------------------------
MODEL_SMALL = 'gemini-3.1-flash-lite'
MODEL_TTS = 'gemini-3.8-flash-lite-tts'
MODEL_TRANSCRIBE = MODEL_SMALL
FALLBACK_SMALL = [MODEL_SMALL, 'gemini-3.5-flash-lite', 'gemini-3.1-flash-lite-preview']
FALLBACK_BIG = ['gemini-3.8-flash', 'gemini-3.7-flash', 'gemini-3.6-flash', 'gemini-3.5-flash']
BUSY_WAITS = [3, 6]          # when Google is busy: wait 3, then 6 seconds (visitors are waiting)

SAFE_RULE = (" Keep everything friendly for children. Never ask for or repeat personal information "
             "such as full names, addresses, phone numbers or passwords.")
SPOKEN_RULE = (" Your answer will be SPOKEN out loud: answer in 1 to 3 short sentences, "
               "without lists, emojis, stars or markdown. Answer in the language the visitor speaks. "
               "Keep everything friendly for children, and never ask for personal information.")
TALK_MEMORY = 6              # the spoken AI remembers the last 6 turns
CHAT_MEMORY = 10             # the chat AI remembers the last 10 messages

WORK_DIR = os.path.join(tempfile.gettempdir(), "showcase_work")
os.makedirs(WORK_DIR, exist_ok=True)

AUDIO_TYPES = {".wav": "audio/wav", ".mp3": "audio/mp3", ".ogg": "audio/ogg", ".flac": "audio/flac",
               ".aac": "audio/aac", ".m4a": "audio/mp4", ".mp4": "audio/mp4", ".webm": "audio/webm"}


class ModelBusy(Exception):
    """This model is too busy right now (503), or all keys are tired for it (429)."""


def new_file(ending):
    """A new, unique file name in the work folder. Files older than one hour are removed first."""
    now = time.time()
    for name in os.listdir(WORK_DIR):
        path = os.path.join(WORK_DIR, name)
        try:
            if now - os.path.getmtime(path) > 3600:
                os.remove(path)
        except OSError:
            pass
    return os.path.join(WORK_DIR, f"{uuid.uuid4().hex}{ending}")


def write_wav(file, pcm):
    """Gemini sends raw sound: 24000 samples per second, 16 bit, mono."""
    with wave.open(file, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        w.writeframes(pcm)
    return file


def name_of(persona):
    """'Sunny, a happy robot' -> 'Sunny'"""
    return persona.split(",")[0].strip()


def _clean(text):
    text = text.lower()
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def accuracy(original, heard):
    """How much of the original text came back? Gives back (letters %, words %)."""
    a, b = _clean(original), _clean(heard)
    letters = SequenceMatcher(None, a.replace(" ", ""), b.replace(" ", "")).ratio() * 100
    words = SequenceMatcher(None, a.split(), b.split()).ratio() * 100
    return round(letters, 1), round(words, 1)


def next_model(model):
    for models in (FALLBACK_SMALL, FALLBACK_BIG):
        if model in models:
            n = models.index(model)
            return models[n + 1] if n + 1 < len(models) else None
    return None


class Engine:
    def __init__(self, keys, label):
        self.label = label                       # e.g. "leo": only used in log lines, never the key itself
        self.clients = [genai.Client(api_key=key) for key in keys]
        self.next_key = 0
        self.broken = set()                      # keys that may not use the free version (403)
        self.lock = threading.Lock()

    def _take_key(self):
        with self.lock:
            i = self.next_key % len(self.clients)
            self.next_key += 1
            return i

    def call_gemini(self, model, contents, config=None):
        """Send anything to Gemini with the next key. Gives back the full response, or a text that
        starts with ❌. Raises ModelBusy when this model does not work right now."""
        if not self.clients:
            return "❌ This website has no Gemini keys yet (the teacher still has to add them)."
        busy_count = tired_count = 0
        while True:
            usable = len(self.clients) - len(self.broken)
            if usable == 0:
                return "❌ None of the keys may use the free version of Gemini."
            i = self._take_key()
            if i in self.broken:
                continue
            try:
                return self.clients[i].models.generate_content(model=model, contents=contents, config=config)
            except Exception as error:
                message = str(error)
                if "429" in message or "RESOURCE_EXHAUSTED" in message:
                    tired_count += 1
                    if tired_count >= usable:
                        raise ModelBusy(f"all keys are tired for {model}")
                elif "403" in message or "PERMISSION_DENIED" in message:
                    print(f"🚫 [{self.label}] key {i + 1} may not use the free version", flush=True)
                    self.broken.add(i)
                elif ("503" in message or "500" in message or "UNAVAILABLE" in message
                      or "overloaded" in message.lower()):
                    if busy_count == len(BUSY_WAITS):
                        raise ModelBusy(f"Google is too busy with {model}")
                    time.sleep(BUSY_WAITS[busy_count])
                    busy_count += 1
                elif "404" in message or "NOT_FOUND" in message:
                    raise ModelBusy(f"model {model} was not found")
                else:
                    return f"❌ Error: {message[:300]}"

    def ask(self, prompt, temperature=1.0, model=MODEL_SMALL, top_k=None, top_p=None, system=None):
        """A prompt -> the answer as text. When a model is busy, the next model of its list is used."""
        config = types.GenerateContentConfig(temperature=temperature, top_k=top_k, top_p=top_p,
                                             system_instruction=system)
        try:
            response = self.call_gemini(model, prompt, config)
        except ModelBusy as busy:
            other = next_model(model)
            if other is None:
                return f"❌ {busy}. Wait a minute and try again."
            return self.ask(prompt, temperature, other, top_k, top_p, system)
        if isinstance(response, str):
            return response
        return response.text or "(the AI gave no text back)"

    def talk(self, persona_1, persona_2, topic, turns=4, temperature=1.0):
        """Two AI personas talk about a topic. Gives back the conversation as a list of lines."""
        personas = [persona_1, persona_2]
        conversation = []
        for turn in range(turns):
            me, other = personas[turn % 2], personas[(turn + 1) % 2]
            so_far = "\n".join(conversation) if conversation else "(nobody has said anything yet)"
            prompt = (f"You are talking with {name_of(other)} about this topic: {topic}\n"
                      f"The conversation so far:\n{so_far}\n\n"
                      f"Now it is your turn. Answer in at most 2 short sentences. Stay in your character.")
            answer = self.ask(prompt, temperature=temperature,
                              system=f"You are {me}. Always stay in this character. Keep it friendly for children.")
            conversation.append(f"{name_of(me)}: {answer.strip()}")
        return conversation

    def speak(self, text, voice="Kore", model=MODEL_TTS):
        """Text -> speech. Gives back the name of a new .wav file, or a text that starts with ❌."""
        config = types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice))))
        try:
            response = self.call_gemini(model, text, config)
        except ModelBusy as busy:
            return f"❌ {busy}. Wait a minute and try again."
        if isinstance(response, str):
            return response
        try:
            pcm = response.candidates[0].content.parts[0].inline_data.data
        except Exception:
            return "❌ No audio came back. Try a shorter text."
        return write_wav(new_file(".wav"), pcm)

    def transcribe(self, file, model=MODEL_TRANSCRIBE):
        """Speech -> text (many languages, also Chinese)."""
        mime = AUDIO_TYPES.get(os.path.splitext(file)[1].lower())
        if mime is None:
            return "❌ This kind of sound file is not known: record with the microphone, or use .wav or .mp3."
        with open(file, "rb") as f:
            audio_bytes = f.read()
        contents = [types.Part.from_bytes(data=audio_bytes, mime_type=mime),
                    "Write down exactly what is said in this audio, word for word, in the language "
                    "that is spoken. Give only the words, nothing else."]
        try:
            response = self.call_gemini(model, contents, types.GenerateContentConfig(temperature=0))
        except ModelBusy as busy:
            other = next_model(model)
            if other is None:
                return f"❌ {busy}. Wait a minute and try again."
            return self.transcribe(file, other)
        if isinstance(response, str):
            return response
        text = (response.text or "").strip()
        return text or "❌ The AI heard no words. Is there speech in the recording?"

    def voice_turn(self, recording, persona, voice, memory, typed_text=""):
        """One spoken turn: 👂 ears (speech -> text), 🧠 brain (answer), 👄 mouth (answer -> sound).
        Gives back: heard, answer, sound file (or None), and the seconds of every step."""
        seconds = {}
        start = time.time()
        if typed_text and typed_text.strip():
            heard = typed_text.strip()
        elif recording:
            heard = self.transcribe(recording)
        else:
            return "❌ Nothing to hear: record your voice first.", "", None, seconds
        seconds["👂 ears"] = round(time.time() - start, 1)
        if heard.startswith("❌"):
            return heard, "", None, seconds

        start = time.time()
        lines = []
        for visitor, ai in (memory or [])[-TALK_MEMORY:]:
            lines += ["Visitor: " + visitor, "You: " + ai]
        prompt = ("The conversation so far:\n" + "\n".join(lines) + "\n" if lines else "") + \
                 "Visitor: " + heard + "\nAnswer the visitor's last message, in your own style."
        answer = self.ask(prompt, temperature=0.8, system=persona + SPOKEN_RULE).strip()
        seconds["🧠 brain"] = round(time.time() - start, 1)
        if answer.startswith("❌"):
            return heard, answer, None, seconds

        start = time.time()
        sound = self.speak(answer, voice=voice)
        seconds["👄 mouth"] = round(time.time() - start, 1)
        return heard, answer, (sound if sound.endswith(".wav") else None), seconds


def show_seconds(seconds):
    """'⏱️ 👂 ears 1.2 s + 🧠 brain 0.9 s + 👄 mouth 2.4 s = 4.5 s'"""
    if not seconds:
        return ""
    parts = " + ".join(f"{step} {s} s" for step, s in seconds.items())
    return f"⏱️ {parts} = {round(sum(seconds.values()), 1)} s"
