# Who sees what

1. What you can't see doesn't exist for you. The answer is 404 `not_found`, the same as for an id that was never used,
   so that nobody can find out what others have.
2. A page has an author: the one who added it. Pages from before 2023 have no author in the database; they were written
   by the owner of their notebook. An edit doesn't change the author.
3. A draft is for its author only. For everybody else it isn't there: not in lists, not in search, recent or exports,
   and not in a `page_count`.
4. Only the author can turn a page back into a draft, because that takes it away from everybody else.
5. Pages, drafts included, count towards the limit of the owner of the notebook they are in, whoever wrote them. At the
   limit, adding a page answers 409 `too_many_pages`.
6. Moving a page is the same as deleting it from one notebook and adding it to the other, except that its id and
   author stay.
