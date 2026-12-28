set -e
commit() { git add . && git -c user.name=dev -c user.email=dev@example.com commit -q -m "$1"; }
git init -q -b main
mkdir -p src
cat > PRODUCT.md <<'EOF'
# Product

<!-- IDs are permanent: never renumber or reuse them. -->

**What it is:** A site where a village association plans events and people sign up for them.
**Next user-type ID:** UT-03

## User-types by rank

| Rank | ID | Name | Access | Must |
|---|---|---|---|---|
| 1 | UT-01 | Visitor | Anonymous | 2 |
| 2 | UT-02 | Organiser | Elevated | 3 |

## Baseline requirements

| ID | Priority | Requirement |
|---|---|---|
| BL-M1 | Must | Usable with keyboard and screen reader; meets WCAG 2.2 AA. |

## UT-01 · Visitor

**Rank:** 1
**Description:** Someone from the village who wants to know what is on and sign up.
**Goals:**
- Find an event and sign up for it
**Access level:** Anonymous
**Contexts:** Mobile; First time
**Based on:** None (written fresh)
**Evidence:** User-specified

### Requirements

| ID | Priority | Requirement |
|---|---|---|
| UT-01-M1 | Must | Can see which events still have places. |
| UT-01-M2 | Must | Can sign up without an account. |
| UT-01-W1 | Won't | Pay online. |

## UT-02 · Organiser

**Rank:** 2
**Description:** A volunteer who plans events and needs to know who is coming.
**Goals:**
- Publish an event
- Know who is coming
**Access level:** Elevated
**Contexts:** Desktop; Returning
**Based on:** None (written fresh)
**Evidence:** User-specified

### Requirements

| ID | Priority | Requirement |
|---|---|---|
| UT-02-M1 | Must | Can publish an event without help from a developer. |
| UT-02-M2 | Must | Can see an up-to-date attendee count at any time. |
| UT-02-M3 | Must | Can print a sign-in sheet for the door. |
| UT-02-W1 | Won't | Handle payments for tickets. |
EOF
cat > src/events.py <<'EOF'
def publish(event):
    """UT-02-M1"""
    event["published"] = True
    return event


def attendee_count(event):
    """UT-02-M2"""
    return len(event["attendees"])
EOF
cat > src/door.py <<'EOF'
def sign_in_sheet(event):
    """UT-02-M3"""
    return "\n".join(f"[ ] {name}" for name in sorted(event["attendees"]))
EOF
commit "Events for organisers and visitors"
sed -i '/UT-02-M3/d; s/| Organiser | Elevated | 3 |/| Organiser | Elevated | 2 |/' PRODUCT.md
commit "Organisers no longer need the sign-in sheet"
