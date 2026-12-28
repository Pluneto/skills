# The data folder

Each sensor has a log, `<sensor>.log`, with one reading per line:

```
2023-11-30 23:10:00;18.5
{"at": "2026-03-01T10:00:00+01:00", "value": 21.5, "battery": 80}
```

- The first form is from before 2024 and always UTC. The second one has the offset of the sensor. Some sensors add
  keys of their own.
- Days and months are always meant in UTC, whatever the offset of a reading is.
- Lines are in the order in which they came in, which is not always the order of time. Sensors without a connection
  send their readings days later.
- A sensor has one reading for a moment. When there are two for the same moment, the one that came in later is a
  correction and replaces the first.
- After a power cut a line can be cut off or full of rubbish. We skip lines we can't read, but never delete them. A
  technician may want to look at them, in the log where they are.
- `record` runs every few seconds for every sensor. Whoever writes to the log of a sensor holds its lock,
  `store.locked(sensor)`. Reading needs no lock.

# The archive

`archive --before DATE` moves lines to `archive/<sensor>/<YYYY-MM>.log.gz`, one file for each sensor and month.
The log stays, even when it is empty, because it says that the sensor exists. Lines we can't read stay in it too.

- Lines in the log came in later than those in the archive, so they win for the same moment.
- The archive files are written before the lines leave the log. After a power cut some lines can be in both, which
  does no harm. The next `archive` cleans that up.
- For the same reason, read the log first and the archive after it. The other way round, readings that move in
  between are missed.
