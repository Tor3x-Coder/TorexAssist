# ============================================================
#  main.py  -  TOREX ASSIST  -  START HERE
# ============================================================
#  Run it with:      python main.py
#
#  WHAT HAPPENS
#    1. It checks your internet (quietly, in the background).
#    2. It discovers your installed apps (also in the background).
#    3. It opens the microphone and starts listening.
#    4. It says hello.
#    5. It waits to hear the wake word.
#    6. When it hears it:
#         - if it is a PC command  -> run it instantly (no AI)
#         - if it is a question    -> ask the AI
#                                    Gemini first, Ollama if that fails
#    7. After EVERY answer it keeps listening for a few more seconds
#       (the FOLLOW-UP WINDOW) so you can just keep talking without
#       saying the wake word again. Silence ends the window.
#    8. Back to step 5. Forever.
#
#  LIFECYCLE  (see also the big comment in commands.py)
#    exit  ("exit", "I am done with you", "go offline", ...)
#          -> full close of the assistant itself
#    sleep -> the MACHINE sleeps; the assistant pauses with it
#    lock  -> the screen locks; the assistant KEEPS LISTENING
#    shut down / restart -> machine-level, confirmed first
#
#  TO STOP IT:  say an exit phrase, or press Ctrl + C in the window.
# ============================================================

import datetime
import os
import re
import sys
import threading
import time

import config
import brain
import commands
import dictation
import ears
import internet
import keyboard_input
import power_watch
import speaker


# ------------------------------------------------------------
#  Words that mean "goodbye, shut yourself down".
#  These close THE ASSISTANT (not the machine). Matched with word
#  ONLY when the phrase is the whole sentence, so "how do I quit
#  smoking" does not hang up on you.
# ------------------------------------------------------------
EXIT_WORDS = [
    # plain and simple
    "exit",
    "quit",
    # shutting the assistant itself down
    "shut yourself down",
    "shut yourself off",
    "power yourself down",
    "power yourself off",
    "go to sleep now",          # NOTE: plain "go to sleep" sleeps the MACHINE
    # farewells
    "goodbye assistant",
    "goodbye buddy",
    "bye buddy",
    "see you later",
    "goodbye",
    # "done with you" style
    "done with you",
    "i am done with you",
    "i'm done with you",
    "we are done",
    "that is all for now",
    "that's all for now",
    "that will be all",
    # "go offline" style
    "go offline",
    "go off line",
    "go offline now",
    "you can go offline",
    "you can go now",
    "stop listening",
    "close yourself",
    "close buddy",
]

# When we last warned "you have a timer running" on exit, so saying
# "exit" a second time closes for real (see handle()).
_exit_warned_at = None


# ------------------------------------------------------------
#  The greeting. Changes with the time of day, like you asked.
#  Edit these lines to say whatever you like.
# ------------------------------------------------------------
def make_greeting():
    hour = datetime.datetime.now().hour
    name = config.USER_NAME

    if 5 <= hour < 12:
        greeting = "Good morning " + name + ". Welcome back, brother."
    elif 12 <= hour < 17:
        greeting = "Good afternoon " + name + ". Good to see you again."
    elif 17 <= hour < 22:
        greeting = "Good evening " + name + ". Welcome back, brother."
    else:
        greeting = "Hello " + name + ". It is late, but I am here."

    # Tell the user which brain is ready, so there are no surprises.
    if internet.is_online() and config.gemini_ready():
        status = "I am online, so I will use the cloud brain."
    elif internet.is_online():
        status = "I am online, but you have not added a Gemini key yet, so I will use the local brain."
    else:
        status = "There is no internet right now, so I am using the offline brain inside this laptop."

    return greeting + " " + status


# ------------------------------------------------------------
#  A tiny beep so you know it is thinking.
#  This matters because the offline brain can take several seconds
#  on the first question, and silence feels like a crash.
# ------------------------------------------------------------
def thinking_beep():
    try:
        if sys.platform == "win32":
            import winsound
            winsound.Beep(880, 90)      # frequency, milliseconds
    except Exception:
        pass


# A short, higher beep that means "go on, I am listening".
def listening_beep():
    try:
        if sys.platform == "win32":
            import winsound
            winsound.Beep(1046, 80)
            # Let the beep finish passing through the mic, so it gets
            # thrown away and is not mistaken for your voice.
            time.sleep(0.25)
    except Exception:
        pass


# ------------------------------------------------------------
#  Handle one thing the user said
# ------------------------------------------------------------
def handle(heard_text):
    """Returns True to keep running, False to exit."""
    print("You said: " + heard_text)

    # 1. Does the user want to quit? (Full close of the assistant.)
    #    Safety net: timers live inside the running app, so if one is
    #    still counting down we confirm first - closing would kill it.
    #    Saying "exit" AGAIN within 20 seconds closes for real.
    global _exit_warned_at
    said = commands.clean_text(heard_text)
    said = re.sub(r"^(?:(?:ok|okay|alright|i am|i'm) )+", "", said)
    # Also try without a trailing "now" / "please" / "buddy".
    shorter = re.sub(r" (?:now|please|buddy)$", "", said)
    for phrase in EXIT_WORDS:
        if commands.clean_text(phrase) in (said, shorter):
            import reminders
            running = reminders.active_count()
            just_warned = (_exit_warned_at is not None
                           and time.time() - _exit_warned_at < 20)
            if running > 0 and not just_warned:
                _exit_warned_at = time.time()
                speaker.say("You still have " + str(running) +
                            " timer running. Say 'exit' again if you really "
                            "want to close me, or say 'cancel my timer' first.")
                return True
            speaker.say("Alright " + config.USER_NAME + ", I am going offline. See you soon.")
            return False
    _exit_warned_at = None

    # "Type what I say" takes over the mic until you say "stop typing".
    if re.fullmatch(r"type what i say|start (?:typing|dictation)|take (?:a )?dictation",
                    commands.clean_text(heard_text)):
        dictation.run(ears.listen_for_command, listening_beep)
        return True

    # 2. Is it a PC command? Check this FIRST, always.
    #    Commands never go to the AI. They are instant and they work
    #    with no internet at all. See commands.py for why.
    was_command, reply = commands.try_command(heard_text)

    if was_command:
        speaker.say(reply)
        return True

    # 3. Not a command. This is a real question - send it to the brain.
    #    brain.ask() tries Gemini, and silently falls back to Ollama
    #    if Gemini fails for any reason. You never see an error.
    thinking_beep()
    answer = brain.ask(heard_text)
    speaker.say(answer)
    return True


# ------------------------------------------------------------
#  THE FOLLOW-UP WINDOW
# ------------------------------------------------------------
#  After every answer we keep listening for a few seconds (about 8,
#  set in config.ini) WITHOUT needing the wake word again. That makes
#  a real conversation possible:
#
#      you : "hey buddy" ... "what is the weather?"
#      app : "It is 31 degrees and sunny."
#      you : "and tomorrow?"          <- no wake word needed
#
#  Each new answer opens a fresh window. Silence ends it and drops
#  us back to wake-word-only listening. An exit phrase ends the app.
# ------------------------------------------------------------
def follow_up_conversation():
    """
    Keep the ears open briefly after an answer.
    Returns True to keep running, False if the user said goodbye.
    """
    if config.FOLLOW_UP_WINDOW <= 0:
        return True     # window switched off in config.ini

    wake_words = [w.lower() for w in ears.WAKE_WORDS]

    while True:
        heard = ears.listen_for_command(timeout=config.FOLLOW_UP_WINDOW)

        if not heard:
            return True         # silence -> the window is over

        # A stray wake word inside the window is not a question.
        if heard.strip().lower() in wake_words:
            continue

        if not handle(heard):
            return False
        # handle() answered -> loop around and listen for the next
        # follow-up. The conversation continues until you go quiet.


# ------------------------------------------------------------
#  THE MAIN PROGRAM
# ------------------------------------------------------------
def main():
    # A nicer window title (follows the product name in config.ini)
    try:
        if sys.platform == "win32":
            import ctypes
            ctypes.windll.kernel32.SetConsoleTitleW(config.APP_NAME)
    except Exception:
        pass

    print("=" * 64)
    print("   " + " ".join(config.APP_NAME.upper()))
    print("=" * 64)
    print("  Wake word  : " + config.WAKE_WORD)
    print("  Your name  : " + config.USER_NAME)
    print("  Cloud brain: " + (config.GEMINI_MODEL if config.gemini_ready() else "(no API key yet)"))
    print("  Local brain: Ollama " + config.OLLAMA_MODEL)
    if config.EARS_BACKEND == "whisper":
        print("  Ears model : faster-whisper (" + config.WHISPER_MODEL + ")  [big ears, offline]")
    else:
        print("  Ears model : " + os.path.basename(config.MODEL_FOLDER))
    print("=" * 64)

    # ---- Step 1: start the background internet checker ----
    internet.start()

    # ---- Step 2: make sure the offline brain is awake ----
    # We do this at startup rather than during a blackout, so that the
    # first offline question is not slow.
    # In the background, so a slow Ollama never freezes startup.
    threading.Thread(target=brain.make_sure_ollama_is_running,
                     daemon=True).start()

    # ---- Step 3: discover your apps in the background ----
    # Scanning the Start Menu takes a moment, so we do it now instead
    # of during your first "open something".
    threading.Thread(target=commands.warm_up_apps, daemon=True).start()

    # ---- Step 4: open the ears ----
    if not ears.setup():
        print("\nCould not start listening. Read the message above and try again.")
        input("\nPress Enter to close...")
        return

    # ---- Step 4.5: FIRST-RUN WIZARD ----
    # Brand-new install (no config.ini)? Buddy introduces itself, asks
    # your name, grades the mic, writes the settings - then restarts so
    # everything loads the fresh name cleanly. Existing users: skipped.
    import wizard
    if wizard.first_run_needed():
        wizard.run()
        print("\nSettings saved. Restarting with your name in my memory...")
        time.sleep(1.0)
        os.execv(sys.executable, [sys.executable, os.path.abspath(__file__)])

    # ---- Step 5: say hello ----
    # Small pause so the Windows sound system is fully awake first.
    # Without this, the very first greeting is sometimes silent.
    time.sleep(1.0)
    greeting = make_greeting()
    if 5 <= datetime.datetime.now().hour < 12:
        greeting += " " + commands.briefing()
    speaker.say(greeting)

    # Speaks up if the light goes or the battery runs low.
    power_watch.start(speaker.say)

    print("\nReady. Say '" + config.WAKE_WORD + "' to talk to me.")
    if config.FOLLOW_UP_WINDOW > 0:
        print("After each answer I keep listening for " +
              str(config.FOLLOW_UP_WINDOW) +
              " seconds, so you can just keep talking.")
    print("Say 'what can you do' for the command list.")
    print("You can also TYPE here and press Enter.")
    print("Say 'exit' or press Ctrl+C to quit.\n")
    keyboard_input.start()

    # ---- Step 6: the forever loop ----
    while True:
        try:
            # Wait here until the wake word is heard.
            phrase = ears.wait_for_wake_word()

            if phrase is None:          # you typed instead of talking
                if not handle(keyboard_input.typed.get()):
                    break
                continue

            print("\n>>> Heard: " + phrase)

            # Case A: it was an instant command ("check battery"),
            # not the wake word. Just do it, no extra listening needed.
            if phrase not in [w.lower() for w in ears.WAKE_WORDS]:
                keep_going = handle(phrase)
                if keep_going:
                    keep_going = follow_up_conversation()
                if not keep_going:
                    break
                continue

            # Case B: it was the wake word. Now listen properly.
            listening_beep()
            heard = ears.listen_for_command()

            if not heard:
                speaker.say("I did not hear anything. Call me again when you are ready.")
                continue

            keep_going = handle(heard)
            if keep_going:
                keep_going = follow_up_conversation()
            if not keep_going:
                break

            # Tiny pause before listening again, so we do not pick up
            # the tail end of our own voice or the room echo.
            time.sleep(0.3)

        except KeyboardInterrupt:
            # Ctrl + C in the window
            print("\n\nStopped by the user.")
            break

        except Exception as error:
            # Never die. One bad moment should not kill the assistant.
            print("\n[error] Something went wrong: " + str(error))
            print("[error] I will keep listening.\n")
            time.sleep(1)
            continue

    # ---- Clean up ----
    # shutdown() swallows everything (including another Ctrl+C),
    # so the very last step is always a calm one.
    ears.shutdown()
    print("TorexAssist has stopped.")


# This is the standard Python way to say "run main() when this file
# is started directly".
if __name__ == "__main__":
    main()
