from . import deputies

HEAD_ONLY = 10000
WITHOUT_BOARD = 100000


def could_take(person, step, request):
    if person["id"] == request["person_id"] or person["role"] != step:
        return False
    return step != "head" or person["team"].casefold() == request["team"].casefold()


def needed(con, request):
    everybody = con.execute("SELECT * FROM people WHERE NOT gone").fetchall()
    given = [decision["step"] for decision in approvals(con, request["id"])]
    wanted = [("head", 1)]
    if request["cents"] > HEAD_ONLY:
        wanted.append(("treasurer", 1))
    if request["cents"] > WITHOUT_BOARD:
        wanted.append(("board", 2))
    steps = []
    for step, count in wanted:
        takers = sum(could_take(person, step, request) for person in everybody)
        steps += [step] * min(count, max(takers, given.count(step)))
    return steps or ["board"]


def approvals(con, number):
    return con.execute("SELECT d.*, p.name, f.name AS principal FROM decisions d JOIN people p ON p.id = d.person_id"
                       " LEFT JOIN people f ON f.id = d.for_id WHERE d.request_id = ? AND d.kind = 'approve' ORDER BY d.id",
                       (number,)).fetchall()


def state(con, request):
    left = list(approvals(con, request["id"]))
    found = []
    for step in needed(con, request):
        decision = next((decision for decision in left if decision["step"] == step), None)
        if decision is not None:
            left.remove(decision)
        found.append((step, decision))
    return found


def waiting(con, request):
    return next((step for step, decision in state(con, request) if decision is None), None)


def right(con, person, request):
    step = waiting(con, request)
    if request["status"] != "open" or step is None or person["id"] == request["person_id"]:
        return None
    if any(decision["person_id"] == person["id"] for decision in approvals(con, request["id"])):
        return None
    if could_take(person, step, request):
        return step, None
    for principal in deputies.stands_for(con, person):
        if could_take(principal, step, request):
            return step, principal
    return None


def who(decision):
    return f"{decision['name']} for {decision['principal']}" if decision["principal"] else decision["name"]


def counting(con, request):
    given = approvals(con, request["id"])
    if any(decision["step"] is None for decision in given):
        return given
    return sorted((decision for _, decision in state(con, request) if decision is not None), key=lambda d: d["id"])
