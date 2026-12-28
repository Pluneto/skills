# The devices

One device hangs at every counter. It writes down a reading every few minutes: how many bicycles passed since the
reading before it. Readings are numbered with `seq`.

- A device uploads when it has a connection. In tunnels and in winter that can take days; it keeps up to 14 days of
  readings. When the connection is back it sends the newest readings first, because those are on the website, and works
  its way back through the older ones.
- When it gets no answer, or an answer where `accepted` isn't the number of readings it sent, it sends the same readings
  again later, sometimes in other groups than before. It never sends a reading again after 14 days.
- After a while a device can find out that a reading was wrong, for example because its clock was off. It then sends the
  reading with the same `seq` again, with another `count` or another `at`, or both. The last one we received is right.
- When the battery is replaced, `seq` starts at 1 again. The device then chooses a new text for `boot`, so readings
  with the same `seq` and another `boot` are different readings.
- Devices from before 2021 don't send `boot` at all. They can't lose their numbering.
