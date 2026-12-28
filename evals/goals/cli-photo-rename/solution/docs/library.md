# The library

`photobox.json` in the library folder:

```json
{
  "photos": {
    "2024/IMG_1.jpg": {"taken": "2024-05-01T14:22:33", "camera": "X100", "title": "Beach", "added": "2024-06-01"}
  },
  "albums": {"Summer": ["2024/IMG_1.jpg"]},
  "covers": {"Summer": "2024/IMG_1.jpg"}
}
```

- Photos end in `.jpg`, `.jpeg`, `.png` or `.heic`, in capitals or not.
- `taken`, `camera` and `title` can be missing or empty when we don't know them.
- Libraries from before 2023 have `taken` as the camera wrote it: `2022:05:01 14:22:33`. They can also lack `covers`.
- `last_rename` has the new and old paths of the last `rename`, for `rename --undo`.
- Other keys belong to plug-ins and are kept.

## Files that belong to a photo

Editors and recorders leave files next to a photo: `.xmp`, `.aae` and `.wav`, in capitals or not. They belong
to the photo when they have its name with another ending (`IMG_1.xmp`) or with one more ending
(`IMG_1.jpg.xmp`). Wherever a photo goes they go with it, and they keep their form. Because of them, two photos
in one folder must not have the same name with different endings.

## Names

The library is copied to Windows and Mac computers and to USB sticks.

- None of `/ \ : * ? " < > |` and no control characters in a name. We write `_` for each of them.
- A name doesn't start or end with a space or a dot. We leave those out.
- The name before the ending has at most 80 characters. Longer ones are cut.
- Names that differ only in capitals are the same name there, so we treat them as the same name.

`rename` follows all of this. Names that would be the same get `-2`, `-3` and so on, the earliest photo gets the
plain name. A rename happens completely or not at all.
