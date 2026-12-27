# Cue sheets, version 2

```
CUES 2
title: The Winter Boat
group wash = front, side-left

# first act
cue 1 at 0:00 fade 0
  house 100
  wash 50
cue 2 at 1:30 "lights down"
  house 0
  wash +20
  front 90
cue 2.5 after 4.5 fade 3.5
  out
```

Everything is as in [version 1](format-1.md), except:

- A cue is `cue`, its number, `at` and a time or `after` and seconds, and then if wanted `fade` and seconds and a note
  in double quotes, in this order.
- `after` counts from the start of the cue before. The first cue can't have it.
- A time can have one decimal. Seconds have at most one decimal and are at most 600.
- The changes are on the indented lines below the cue, one on each. There is at least one.
- `+20` and `-20` count from the level before the cue. The result stays between 0 and 100.
- `group NAME = LIGHTS` stands before the first cue. The name is not that of a light in the sheet or of another group.
  In one cue, the own line of a light counts more than that of its group.
- Comments are on lines of their own, indented or not.
