"""Report logical and deduplicated file sizes across reachable snapshots."""
from core.repo import Repo, require


def run(repo: Repo, args: list[str]) -> None:
    require(not args, "Incorrect operands.")

    seen = set(repo.state["branches"].values())
    pending = list(seen)
    sizes = {}
    entries = logical_bytes = 0

    while pending:
        oid = pending.pop()
        for parent in repo.commit(oid)["parents"]:
            if parent not in seen:
                seen.add(parent)
                pending.append(parent)

        snapshot = repo.snapshot(oid)
        entries += len(snapshot)
        for blob in snapshot.values():
            if blob not in sizes:
                sizes[blob] = len(repo.blob(blob))
            logical_bytes += sizes[blob]

    print(f"commits={len(seen)}")
    print(f"entries={entries}")
    print(f"blobs={len(sizes)}")
    print(f"logical_bytes={logical_bytes}")
    print(f"unique_bytes={sum(sizes.values())}")
