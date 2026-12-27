def circles(jobs):
    left = {job.id: set(job.after) & {other.id for other in jobs} for job in jobs}
    while True:
        free = {name for name, after in left.items() if not after}
        if not free:
            return sorted(left)
        left = {name: after - free for name, after in left.items() if name not in free}


def problems(work):
    found, seen = [], set()
    known = {job.id for job in work.jobs}
    for job in work.jobs:
        if job.id in seen:
            found.append(f"job {job.id}: is there twice")
        seen.add(job.id)
        for other in job.after:
            if other not in known:
                found.append(f"job {job.id}: comes after {other}, which is not in the file")
        able = [person.name for person in work.crew if job.skill in person.skills]
        if not able:
            found.append(f"job {job.id}: nobody can do {job.skill}")
        elif len(able) < job.people:
            found.append(f"job {job.id}: needs {job.people} people, but only {len(able)} can do {job.skill}")
        if len(set(job.who)) > job.people:
            found.append(f"job {job.id}: names more people in who than it needs")
        for name in job.who:
            if name not in {person.name for person in work.crew}:
                found.append(f"job {job.id}: {name} is not in the crew")
            elif name not in able:
                found.append(f"job {job.id}: {name} can't do {job.skill}")
        if job.place and job.place not in work.places:
            found.append(f"job {job.id}: {job.place} is not in places")
    found += [f"job {name}: waits for itself" for name in circles(work.jobs)]
    return found
