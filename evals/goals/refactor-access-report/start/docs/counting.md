# How we count

A log line:

    192.0.2.7 - - [03/Nov/2026:10:15:00 +0100] "GET /news?id=4 HTTP/1.1" 200 5120 "-" "Mozilla/5.0" 0.012

The last field is the time the answer took, in seconds. Lines of any other form are
unreadable: they are counted, shown when there are any, and otherwise ignored. Bytes that
are not UTF-8 do not make a line unreadable. Empty lines are nothing at all.

- **requests**: all readable lines
- **page views**: `GET` requests with status 200 or 304 that do not come from a robot. The
  part of the path after `?` does not matter, and `/news/` is the same page as `/news`.
- **visitors**: different pairs of address and browser among the page views
- **visits**: page views of one visitor belong to the same visit as long as there are never
  more than 30 minutes between one and the next. Exactly 30 minutes is still the same visit.
  It is the time in the log that counts, not the order of the lines: files can be given in any
  order, and lines of several servers are mixed.
- **bytes**: the sum, where `-` is 0
- **median time**, **slowest 5%**: the time that at least 50% and 95% of the requests did
  not exceed, in milliseconds. Always a time that really occurred, never an average of two.
- **errors**: share of requests with status 500 and above, one decimal
- **top pages**: the most viewed pages. Pages with the same number are in the order in which they first
  appear in the input.

Robots have `bot`, `crawler` or `spider` in their browser field, in any capitals.

A `.gz` file that ends in the middle, because it is still being written, is counted as far
as it can be read. The line that was cut off is a line like any other.

With no requests at all the times are `0 ms` and the errors `0.0%`, and there is no list.
