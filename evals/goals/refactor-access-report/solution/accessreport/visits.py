from array import array
from bisect import bisect_right

PAUSE = 30 * 60


class Visits:
    def __init__(self):
        self.starts, self.ends = array("q"), array("q")

    def add(self, time):
        starts, ends = self.starts, self.ends
        place = bisect_right(starts, time)
        joins_earlier = place > 0 and time - ends[place - 1] <= PAUSE
        joins_later = place < len(starts) and starts[place] - time <= PAUSE
        if joins_earlier and joins_later:
            ends[place - 1] = ends.pop(place)
            starts.pop(place)
        elif joins_earlier:
            ends[place - 1] = max(ends[place - 1], time)
        elif joins_later:
            starts[place] = time
        else:
            starts.insert(place, time)
            ends.insert(place, time)
