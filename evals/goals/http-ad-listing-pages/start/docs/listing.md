# Lists of ads

These rules hold for every list, whoever asks and however it is paged.

- Only live ads are listed. An ad is live until it is withdrawn, or until 30 days after its last bump. Placing an ad
  counts as its first bump. A buyer must never see an ad that isn't live at that moment, because it costs the seller
  phone calls.
- `sort=newest` (the default) puts the last bumped ad first. `sort=cheapest` puts the lowest price first. When two ads
  are equal, the one with the higher id goes first.
- `category` and `q` narrow the list down. `q` looks in title and text; upper and lower case are the same.
- An ad is always shown as it is now, with its current title and price.
- Numbers in a query are plain digits. A number that is out of range, or anything else that doesn't fit, answers 400
  `bad_request`. We don't round or guess.
