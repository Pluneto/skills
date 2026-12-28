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
        if not any(job.skill in person.skills for person in work.crew):
            found.append(f"job {job.id}: nobody can do {job.skill}")
    found += [f"job {name}: waits for itself" for name in circles(work.jobs)]
    return found
