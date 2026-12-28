The totals of our bicycle counters are wrong. The bridge counter shows fewer bicycles than the display on the device itself, and the school counter shows more than ever passed there. It got bad when we started restarting the server every night at 3:00, so I think the restart throws readings away. Please find out what really goes wrong and fix it.

- Every passage a device measured is counted exactly once, in the right hour, whatever the order in which its uploads arrive, also when our server is killed in the middle of one. `docs/devices.md` describes what the devices do.
- The totals are right at most 2 seconds after we answered an upload.
- Add `python3 -m counters repair --db FILE`. It corrects the hourly numbers that are wrong already, as far as we still have the readings for the whole hour; see `docs/retention.md`. All other hours stay as they are. It prints `corrected N hours`, where N is the number of hours of which the number changed, and running it again prints `corrected 0 hours`. It has to be safe to run while the server is up and receives uploads.

Our database from the current version has to work with the new one. We can't change the devices, and the website uses all the calls in `docs/api.md`. Standard library only, with tests that would have caught this.
