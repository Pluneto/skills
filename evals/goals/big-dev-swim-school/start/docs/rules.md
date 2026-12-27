# Rules of the school

1. **Own family only.** A family sees and changes its own children, enrolments and account. Whatever belongs to another
   family answers 404 `not_found`, so that nobody learns that it exists. Names of other people's children are never in an
   answer to a family.
2. **Level.** A child only gets a place in a course of its own level: 409 `wrong_level`.
3. **Once per course.** A child can't be in the same course twice at the same time: 409 `already_in`.
4. **No clash.** A child only gets a place when none of the lessons to come overlaps a lesson to come of another course
   it is in: 409 `clash`. A lesson takes 45 minutes.
5. **Lessons to come.** A lesson is to come until the moment it begins. A course without lessons to come is over; nobody
   gets a place in it any more: 409 `course_over`.
6. **Price of a lesson.** The price of the course divided by its number of lessons, rounded to whole cents, half a cent
   up. Whoever gets a place pays that price for every lesson to come. Whoever leaves gets it back for every lesson to
   come.
7. **The account only grows.** A line in the account is never changed or removed. What has to be corrected gets a new
   line. `charge` lines are positive, `refund` and `payment` lines negative; the sum is what the family owes. When the
   amount is 0 there is no line.
8. **Log.** Every call that changes something writes one line for each thing it changed: when, who, what was done, and on
   what. A refused call writes nothing. `who` is `office` or `family 12`, `subject` is like `enrolment 7`, `course 3`,
   `child 5` or `family 12`.
9. When more than one of these refuses a call, the first in this order counts: `already_in`, `wrong_level`,
   `course_over`, `clash`, `full`.
