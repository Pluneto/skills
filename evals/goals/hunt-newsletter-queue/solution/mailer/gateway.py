import os
import subprocess

LATER = 75


def text_of(message):
    first = [*(message["name"] or "").split(), "reader"][0]
    return f"Subject: {message['subject']}\n\nDear {first},\n\n{message['body']}"


def hand_over(message):
    run = subprocess.run([os.environ["MAILER_GATEWAY"], message["email"]], input=text_of(message).encode(), stdout=subprocess.DEVNULL)
    return run.returncode
