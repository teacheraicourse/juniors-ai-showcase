"""Builds one child's website from their exported settings.json: the same tabs as Section 3 of
My_AI_Showcase.ipynb. Gemini tabs are live; 🖼️ Image and 🎵 Music show the child's saved results
(making new pictures and music needs a GPU, which this free server does not have)."""

import os
import wave

import gradio as gr

from engine import CHAT_MEMORY, SAFE_RULE, accuracy, name_of, new_file, show_seconds
from guard import visitor_code

DEFAULTS = {
    "MY_NAME": "My", "WEBSITE_SUBTITLE": "Made in the *Juniors with AI* course, 2026",
    "TABS": {}, "TAB_NAMES": {}, "MY_BEST_PROJECT": {}, "MY_DOC_LINK": "",
    "PERSONA": "You are a friendly helper.", "PERSONA_EXAMPLES": ["Hello! Who are you?"],
    "PERSONA_WELCOME": "Chat with my AI! It remembers what you said. Move the knobs during the chat: what changes?",
    "KNOBS": {}, "PERSONA_1": "Sunny, a happy robot", "PERSONA_2": "Grumpy, a grumpy cat",
    "TWO_AIS_TOPIC": "Should children have homework on Sundays?", "TWO_AIS_TURNS": 4,
    "VOICE_1": "Puck", "VOICE_2": "Charon", "MY_VOICE": "Kore", "VOICE_EXAMPLES": ["Welcome to my AI website!"],
    "TALK_GREETING": "Hi! Press the microphone, ask me something, and press Stop.",
    "IMAGE_EXAMPLES": [], "MUSIC_EXAMPLES": [], "MY_SONG_FILE": "", "MY_SONG_TITLE": "My own song, made with Suno",
}
TAB_NAMES = {"best_project": "👋 My best project", "persona": "🧠 My AI persona", "two_ais": "🗣️ Two AIs talk",
             "voice": "🔊 Text & Speech", "talk": "🎙️ Talk to my AI", "image": "🖼️ Image", "music": "🎵 Music"}
NOTICE = ("ℹ️ Messages on this website are saved so the teacher can check how the AI is used. "
          "Please don't type personal information.")
PRIVATE = {"api_visibility": "private"}      # the buttons work on the page, but not as a public API


def text_of(content):
    """The text of one chat message (Gradio may keep it as a list of parts)."""
    if isinstance(content, str):
        return content
    if isinstance(content, dict):
        return content.get("text", "")
    if isinstance(content, (list, tuple)):
        return " ".join(text_of(part) for part in content)
    return str(content)


def build_site(folder, settings, engine, log, limits):
    site = os.path.basename(folder)
    s = {**DEFAULTS, **settings}
    names = {**TAB_NAMES, **(s["TAB_NAMES"] or {})}
    tabs = {tab: bool((s["TABS"] or dict.fromkeys(TAB_NAMES, True)).get(tab, False)) for tab in TAB_NAMES}
    knobs = {"temperature": 1.0, "top_k": 40, "top_p": 0.95, **(s["KNOBS"] or {})}
    persona, my_voice = s["PERSONA"], s["MY_VOICE"]

    def saved(file_name):
        path = os.path.join(folder, file_name)
        return path if file_name and os.path.isfile(path) else None

    def saved_text(file_name):
        path = saved(file_name)
        return open(path, encoding="utf-8").read() if path else None

    def gate(request, who, tab, asked, cost):
        """(visitor code, None) when the visitor may go on, or (visitor code, message) when over the limit."""
        visitor = visitor_code(request)
        ok, message = limits.allow(site, visitor, cost)
        if not ok:
            log.add(site, visitor, who, tab, asked, "⛔ over the limit")
            return visitor, message
        return visitor, None

    # ---- 🧠 Persona ------------------------------------------------------------------
    def persona_chat(message, chat, temperature, top_k, top_p, who, request: gr.Request):
        chat = list(chat or [])
        if not message or not message.strip():
            return "", chat
        visitor, stop = gate(request, who, "persona", message, 1)
        if stop:
            return "", chat + [{"role": "user", "content": message.strip()}, {"role": "assistant", "content": stop}]
        lines = [("Visitor: " if m["role"] == "user" else "You: ") + text_of(m["content"])
                 for m in chat[-CHAT_MEMORY:]]
        prompt = ("The conversation so far:\n" + "\n".join(lines) + "\n" if lines else "") + \
                 "Visitor: " + message.strip() + "\nAnswer the visitor's last message, in your own style."
        answer = engine.ask(prompt, temperature=temperature, top_k=int(top_k), top_p=top_p,
                            system=persona + SAFE_RULE).strip()
        log.add(site, visitor, who, "persona", message, "❌" if answer.startswith("❌") else "✅", answer)
        return "", chat + [{"role": "user", "content": message.strip()}, {"role": "assistant", "content": answer}]

    def knob_test(message, temperature, top_k, top_p, who, request: gr.Request):
        if not message or not message.strip():
            return "Type a question in the box first.", "", "", ""
        visitor, stop = gate(request, who, "knob test", message, 3)
        if stop:
            return stop, "", "", ""
        answers = [engine.ask(message.strip(), temperature=temperature, top_k=int(top_k), top_p=top_p,
                              system=persona + SAFE_RULE).strip() for _ in range(3)]
        same = len(set(answers)) == 1
        verdict = (f"🎛️ temperature {temperature}, top-k {int(top_k)}, top-p {top_p}: " +
                   ("✅ all 3 answers are THE SAME" if same else f"🔀 {len(set(answers))} different answers out of 3"))
        log.add(site, visitor, who, "knob test", f"{message} (t={temperature}, k={int(top_k)}, p={top_p})",
                verdict, answers[0])
        return verdict, answers[0], answers[1], answers[2]

    # ---- 🗣️ Two AIs ---------------------------------------------------------------------
    def two_ais(topic, persona_1, persona_2, turns, voices, who, request):
        tab = "two AIs (voice)" if voices else "two AIs"
        turns = int(turns)
        visitor, stop = gate(request, who, tab, topic, turns * (2 if voices else 1))
        if stop:
            return "", None, stop
        lines = engine.talk(persona_1, persona_2, topic, turns=turns)
        text = "\n\n".join(lines)
        if "❌" in text:
            saved_two = saved_text("backup_two_ais.txt")
            log.add(site, visitor, who, tab, topic, "❌ AI tired" + (", saved one shown" if saved_two else ""))
            if voices and saved("backup_two_ais_voice.wav"):
                return (saved_text("backup_two_ais_voice.txt") or "", saved("backup_two_ais_voice.wav"),
                        "(Live AI is tired, this is a saved Voice-Talk)")
            if saved_two:
                return "(Live AI is tired, this is a saved conversation)\n\n" + saved_two, None, ""
            return text, None, "❌ The AI is tired. Try again in a minute."
        if not voices:
            log.add(site, visitor, who, tab, topic, "✅", text)
            return text, None, ""
        sound, quiet = b"", b"\x00\x00" * 12000          # half a second of silence between the speakers
        for n, line in enumerate(lines):
            file = engine.speak(line.partition(": ")[2], voice=s["VOICE_1"] if n % 2 == 0 else s["VOICE_2"])
            if not file.endswith(".wav"):
                log.add(site, visitor, who, tab, topic, "🔇 voices tired, text only", text)
                return text, None, "🔇 The voices are tired, here is the conversation as text."
            with wave.open(file, "rb") as w:
                sound += w.readframes(w.getnframes()) + quiet
        file = new_file(".wav")
        with wave.open(file, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(24000)
            w.writeframes(sound)
        log.add(site, visitor, who, tab, topic, "✅", text)
        return text, file, (f"✅ Live Voice-Talk: {name_of(persona_1)} = {s['VOICE_1']}, "
                            f"{name_of(persona_2)} = {s['VOICE_2']}")

    def two_ais_text(topic, persona_1, persona_2, turns, who, request: gr.Request):
        return two_ais(topic, persona_1, persona_2, turns, False, who, request)

    def two_ais_voice(topic, persona_1, persona_2, turns, who, request: gr.Request):
        return two_ais(topic, persona_1, persona_2, turns, True, who, request)

    # ---- 🔊 Text & Speech -----------------------------------------------------------------
    def voice_speak(text, who, request: gr.Request):
        text = (text or "").strip()
        if not text:
            return None, "✏️ First type a sentence in the box (or click an example), then click Speak."
        visitor, stop = gate(request, who, "speak", text, 1)
        if stop:
            return None, stop
        file = engine.speak(text[:1000], voice=my_voice)
        if file.endswith(".wav"):
            log.add(site, visitor, who, "speak", text, "✅")
            return file, "✅ Live voice"
        log.add(site, visitor, who, "speak", text, file)
        if saved("backup_voice.wav"):
            return saved("backup_voice.wav"), "(Live voice is tired, this is a saved recording)"
        return None, file

    def voice_listen(recording, expected, who, request: gr.Request):
        if not recording:
            return "Click the microphone, say something, then click Stop."
        visitor, stop = gate(request, who, "listen", "(a recording)", 1)
        if stop:
            return stop
        heard = engine.transcribe(recording)
        log.add(site, visitor, who, "listen", f"(a recording) expected: {expected or '-'}",
                "❌" if heard.startswith("❌") else "✅", heard)
        if (expected or "").strip() and not heard.startswith("❌"):
            letters, words = accuracy(expected, heard)
            return f"👂 I heard: {heard}\n🎯 Accuracy: letters {letters}%, words {words}%"
        return f"👂 I heard: {heard}"

    # ---- 🎙️ Talk to my AI -----------------------------------------------------------------
    def talk_turn(recording, typed, chat, who, request: gr.Request):
        chat = list(chat or [])
        if not recording and not (typed or "").strip():
            return None, "", chat, None, "❌ Nothing to hear: record your voice first."
        visitor, stop = gate(request, who, "talk", typed or "(a recording)", 3)
        if stop:
            return None, "", chat, None, stop
        memory = [(text_of(chat[n]["content"]), text_of(chat[n + 1]["content"]))
                  for n in range(0, len(chat) - 1, 2)]
        heard, answer, sound, seconds = engine.voice_turn(recording, persona, my_voice, memory, typed)
        if sound:
            log.add(site, visitor, who, "talk", heard, "✅", answer)
            chat += [{"role": "user", "content": heard}, {"role": "assistant", "content": answer}]
            return None, "", chat, sound, show_seconds(seconds)
        log.add(site, visitor, who, "talk", heard, answer[:100] if answer else heard[:100], answer)
        saved_talk = saved_text("backup_talk.txt")
        if saved("backup_talk.wav") and saved_talk and "|" in saved_talk and not answer:
            saved_heard, saved_answer = saved_talk.split("|", 1)
            chat += [{"role": "user", "content": saved_heard}, {"role": "assistant", "content": saved_answer}]
            return None, "", chat, saved("backup_talk.wav"), "(Live AI is tired, this is a saved answer)"
        if answer and not answer.startswith("❌"):
            chat += [{"role": "user", "content": heard}, {"role": "assistant", "content": answer}]
            return None, "", chat, None, "🔇 The voice is tired, here is the answer as text. " + show_seconds(seconds)
        return None, "", chat, None, answer or heard

    def visit(who, request: gr.Request):
        log.add(site, visitor_code(request), who, "(opened the website)")

    # ---- The page ---------------------------------------------------------------------------
    title = s.get("WEBSITE_TITLE") or f"🌟 {s['MY_NAME']}'s AI website"
    with gr.Blocks(title=title, delete_cache=(3600, 3600)) as page:
        gr.Markdown(f"# {title}\n{s['WEBSITE_SUBTITLE']}")
        who = gr.Textbox(label=f"Your first name (optional): so {s['MY_NAME']} knows who visited",
                         max_lines=1, max_length=40)
        gr.Markdown(f"<small>{NOTICE}</small>")

        if tabs["best_project"]:
            with gr.Tab(names["best_project"]):
                gr.Markdown("\n\n".join(f"### {part}\n{text}" for part, text in s["MY_BEST_PROJECT"].items()))
                if s["MY_DOC_LINK"]:
                    gr.Markdown(f"📄 [One of my Google Docs]({s['MY_DOC_LINK']})")

        if tabs["persona"]:
            with gr.Tab(names["persona"]):
                gr.Markdown(s["PERSONA_WELCOME"])
                chatbot = gr.Chatbot(label="Chat with my AI", height=380)
                question = gr.Textbox(label="Your message", placeholder="Type here and press Enter", lines=1)
                gr.Examples(s["PERSONA_EXAMPLES"], inputs=question)
                with gr.Row():
                    temperature = gr.Slider(0, 2, value=knobs["temperature"], step=0.1,
                                            label="temperature (adventure knob)")
                    top_k = gr.Slider(1, 40, value=knobs["top_k"], step=1, label="top-k (menu size)")
                    top_p = gr.Slider(0.1, 1.0, value=knobs["top_p"], step=0.05, label="top-p")
                with gr.Row():
                    send = gr.Button("Send 🧠", variant="primary")
                    gr.Button("🔄 New chat").click(lambda: ("", []), None, [question, chatbot], **PRIVATE)
                chat_inputs = [question, chatbot, temperature, top_k, top_p, who]
                send.click(persona_chat, chat_inputs, [question, chatbot], **PRIVATE)
                question.submit(persona_chat, chat_inputs, [question, chatbot], **PRIVATE)
                with gr.Accordion("🎛️ Knob test: does my AI give the same answer 3 times?", open=False):
                    gr.Markdown("The chat remembers everything, so asking again gives a *new* answer. The knob test "
                                "asks one question **3 times, without memory**, with the knobs above. "
                                "Try temperature 0, then 2: what changes?")
                    test_question = gr.Textbox(label="Question for the knob test", value=s["PERSONA_EXAMPLES"][0],
                                               lines=1)
                    verdict = gr.Markdown()
                    with gr.Row():
                        test_answers = [gr.Textbox(label=f"Answer {n}", lines=6) for n in (1, 2, 3)]
                    gr.Button("🎛️ Ask 3 times").click(knob_test, [test_question, temperature, top_k, top_p, who],
                                                      [verdict] + test_answers, **PRIVATE)

        if tabs["two_ais"]:
            with gr.Tab(names["two_ais"]):
                topic = gr.Textbox(label="Topic", value=s["TWO_AIS_TOPIC"])
                with gr.Row():
                    p1 = gr.Textbox(label="AI 1", value=s["PERSONA_1"])
                    p2 = gr.Textbox(label="AI 2", value=s["PERSONA_2"])
                turns = gr.Slider(2, 6, value=min(max(int(s["TWO_AIS_TURNS"]), 2), 6), step=1, label="Number of turns")
                with gr.Row():
                    text_talk = gr.Button("💬 Text-Talk", variant="primary")
                    voice_talk = gr.Button("🔊 Voice-Talk (takes a bit longer)")
                conversation = gr.Textbox(label="The conversation", lines=12)
                two_ais_sound = gr.Audio(label="🔊 Listen to the two AIs", type="filepath", autoplay=True)
                two_ais_status = gr.Markdown()
                outputs = [conversation, two_ais_sound, two_ais_status]
                text_talk.click(two_ais_text, [topic, p1, p2, turns, who], outputs, **PRIVATE)
                voice_talk.click(two_ais_voice, [topic, p1, p2, turns, who], outputs, **PRIVATE)

        if tabs["voice"]:
            with gr.Tab(names["voice"]):
                gr.Markdown("**The AI speaks:** type a sentence and listen.")
                say = gr.Textbox(label="Text to speak", max_length=1000)
                gr.Examples(s["VOICE_EXAMPLES"], inputs=say)
                spoken = gr.Audio(label="The AI's voice", type="filepath")
                speak_status = gr.Markdown()
                gr.Button("Speak 🔊").click(voice_speak, [say, who], [spoken, speak_status], **PRIVATE)
                gr.Markdown("**The AI listens:** record yourself, and (optional) type what you said "
                            "to get an accuracy score.")
                recording = gr.Audio(sources=["microphone", "upload"], type="filepath",
                                     label="Your voice")
                expected = gr.Textbox(label="What you said (optional)")
                heard = gr.Textbox(label="What the AI heard", lines=3)
                gr.Button("Listen 👂").click(voice_listen, [recording, expected, who], heard, **PRIVATE)

        if tabs["talk"]:
            with gr.Tab(names["talk"]):
                gr.Markdown(f"**{s['TALK_GREETING']}**  \nThe AI listens 👂, thinks 🧠 and answers out loud 👄. "
                            "The ⏱️ line shows how long each step took.")
                talk_chat = gr.Chatbot(label="Chat with my AI", height=380)
                talk_mic = gr.Audio(sources=["microphone", "upload"], type="filepath",
                                    label="🎙️ Your voice")
                talk_answer = gr.Audio(label="🔊 The AI answers", type="filepath", autoplay=True)
                talk_info = gr.Markdown()
                talk_typed = gr.Textbox(label="Too noisy? Type your question instead, and press Enter", lines=1)
                with gr.Row():
                    talk_send = gr.Button("Send 🎙️", variant="primary")
                    gr.Button("🔄 New conversation").click(lambda: ([], None, ""), None,
                                                           [talk_chat, talk_answer, talk_info], **PRIVATE)
                talk_inputs = [talk_mic, talk_typed, talk_chat, who]
                talk_outputs = [talk_mic, talk_typed, talk_chat, talk_answer, talk_info]
                talk_mic.stop_recording(talk_turn, talk_inputs, talk_outputs, **PRIVATE)
                talk_send.click(talk_turn, talk_inputs, talk_outputs, **PRIVATE)
                talk_typed.submit(talk_turn, talk_inputs, talk_outputs, **PRIVATE)

        image = saved("backup_image.png")
        if tabs["image"] and image:
            with gr.Tab(names["image"]):
                gr.Markdown(f"My best picture, made by an AI on a big GPU computer during the course. "
                            f"(This website has no GPU, so it shows my saved picture.)")
                gr.Image(value=image, label="The AI's picture", interactive=False)
                parts = (saved_text("backup_image.txt") or "").split("|")
                if len(parts) == 3:
                    gr.Markdown(f"✏️ My prompt: **{parts[0]}**  \n👀 The AI describes it as: **{parts[1]}**  \n"
                                f"🎯 Meaning score: **{parts[2]}%**")

        music = saved("backup_music.mp3") or saved("backup_music.wav")
        song = saved(s["MY_SONG_FILE"])
        if tabs["music"] and (music or song):
            with gr.Tab(names["music"]):
                if music:
                    gr.Markdown("Music made by an AI on a big GPU computer during the course. "
                                "(This website has no GPU, so it plays my saved music.)")
                    gr.Audio(value=music, label="The AI's music", interactive=False)
                if song:
                    gr.Markdown(f"**{s['MY_SONG_TITLE']}:**")
                    gr.Audio(value=song, label=s["MY_SONG_FILE"], interactive=False)

        page.load(visit, who, None, **PRIVATE)
    page.queue(default_concurrency_limit=8)      # up to 8 visitors at the same time per button
    return page
