---
type: regex
target: { source: file, path: GLOSSARY.md }
pattern: '^\*\*Booking:?\*\*:?[\s\S]{1,600}?^_Avoid:?_:?[^\n]*reservation'
flags: im
---
