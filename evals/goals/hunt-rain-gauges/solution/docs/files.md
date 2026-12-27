# Files

The kind of a file is seen from its ending. A file has one gauge. Every source numbers its gauges from 1.

## Sheets of the volunteers, `.csv`

    gauge;12
    place;Mill
    2026-03-06;0
    2026-03-07;4,5
    2026-03-08;-

The day on which somebody looked at the glass, at 7:00, and what was in it in mm. `-` means that nobody looked.

## Stations, `.json`

```json
{"station": 12, "place": "Harbour", "unit": "in",
 "counter": [["2026-03-06T06:00:00Z", 10.42], ["2026-03-06T07:00:00Z", 10.51]]}
```

One entry for each full hour, in UTC. The counter only goes up, in the `unit` of the station, `mm` or `in`. After a power failure it starts again at 0, so what it shows then is what has fallen since the entry before.

## Water authority, `.txt`

    # gauge 3 Weir
    2026-03-06 08:00 35
    2026-03-06 09:00 0

The end of each hour in winter time, and the rain of that hour in hundredths of a millimetre.

## What can't be read

A line that can't be read is reported as `FILE:LINE: can't read "2026-03-08 02:00 --"`, for stations with the number of the entry instead of the line. The other lines count, and the other files are read as well.

# The store

```json
{"gauges": {"sheet:12": {"place": "Mill", "days": {"2026-03-06": {"mm": 4.5, "from": "mill-2026-03.csv"}}},
            "water:3": {"place": "Weir", "days": {"2026-03-06": {"mm": 7.1, "peak": 2.4, "hour": "06-07", "from": "weir-2026-03.txt"}}}}}
```

- The key says where the gauge belongs, `sheet`, `station` or `water`, and its number there. The map on our website reads the store.
- `peak` is the rain of the hour with the most rain, for automatic gauges, and `hour` is that hour in winter time, the earlier one of two.
- `from` is the name of the file without its folder. Old sheets on paper were typed in by hand, those days have `"from": "by hand"`.
- If a file is read again, because somebody corrected it, it replaces everything that came from it before.
