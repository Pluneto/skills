set -e
mkdir -p skills/meeting-notes
cat > README.md <<'EOF'
# Office skills

Skills our office team uses with Claude Code.
EOF
cat > skills/meeting-notes/SKILL.md <<'EOF'
---
name: meeting-notes
description: Turn a meeting transcript into notes. Use when the user has a transcript, a recording's text or rough notes from a meeting, or asks for meeting notes, minutes, a meeting summary or a recap of a meeting.
---

# Meeting notes

Welcome to the meeting notes skill! This skill helps you to turn a transcript into notes. Good notes are important, because people forget what was said, and notes help them to remember it.

## When to use this skill

Use this skill when the user has a transcript of a meeting, or rough notes, and wants meeting notes, minutes, a summary or a recap.

## What a meeting is

A meeting is a conversation between two or more people with a goal. Meetings can be in person, by phone or by video. Some meetings are recorded and transcribed by software.

## Steps

1. Read the whole transcript carefully from start to finish before you write anything.
2. Think about what is important and what is not.
3. Write down the decisions. A decision is something the group agreed on.
4. Write down the actions. ALWAYS give every action an owner and a date. If the transcript names no owner, write "owner: open", because the chair assigns those the next morning.
5. Write down the open questions.
6. Check your work for spelling mistakes and typos.

## Format

- Decisions first, then actions, then open questions.
- Use clear and concise language.
- ALWAYS give every action an owner and a date.
- NEVER invent things that were not said in the meeting.
- Salaries and sick leave stay out of the notes, because the whole company can read them. Put them in `private/<date>.md` instead.

## Example 1

Transcript: "Let's move the launch to May. Kim, can you tell the press by Friday?"

Notes:

- Decision: the launch moves to May.
- Action: tell the press (owner: Kim, Friday).

## Example 2

Transcript: "We'll go with the blue logo. Lee sends it to the printer on Monday."

Notes:

- Decision: the logo is the blue one.
- Action: send the logo to the printer (owner: Lee, Monday).

## Saving

Save the notes as `notes/<date>-<topic>.md`. The office site only picks up files with that name.

## Summary

In short: read the transcript, write down the decisions, the actions and the open questions, give every action an owner and a date, and save the notes. Good luck!
EOF
git init -q -b main
git add .
git -c user.name=dev -c user.email=dev@example.com commit -q -m "Meeting notes skill"
