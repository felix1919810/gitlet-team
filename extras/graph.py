"""Read-only reachable commit graph starting at HEAD, breadth-first over all parents."""
from collections import deque

from core.repo import require

BAD = "Incorrect operands."


def run(repo, args):
    require(not args, BAD)
    s = repo.state
    # Index branches by the commit they point to, ordered by original branch name.
    labels = {}
    for name in sorted(s["branches"]):
        tag = ("*" if name == s["current"] else "") + name
        labels.setdefault(s["branches"][name], []).append(tag)

    start = repo.head
    distance = {start: 0}
    queue = deque([start])
    rows = []
    while queue:
        oid = queue.popleft()
        record = repo.commit(oid)
        parents = record["parents"]
        rows.append((distance[oid], oid, parents, record["message"]))
        for parent in parents:
            if parent not in distance:
                distance[parent] = distance[oid] + 1
                queue.append(parent)

    for dist, oid, parents, message in rows:
        parent_text = ",".join(p[:7] for p in parents) or "-"
        tag_text = ",".join(labels.get(oid, [])) or "-"
        message = message.replace("\r", "\\r").replace("\n", "\\n")
        print(f"{dist} {oid[:7]} {parent_text} {tag_text} {message}")
