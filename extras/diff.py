"""Read-only file-level diff between two committed snapshots."""
from core.repo import require

BAD = "Incorrect operands."


def run(repo, args):
    require(len(args) == 2, BAD)
    # Resolve both ids before printing anything: a failure here leaves the
    # output empty instead of showing a partial report.
    old = repo.resolve(args[0])
    new = repo.resolve(args[1])
    before, after = repo.snapshot(old), repo.snapshot(new)
    added = modified = deleted = 0
    for name in sorted(before.keys() | after.keys()):
        if name not in before:
            added += 1
            print("A " + name)
        elif name not in after:
            deleted += 1
            print("D " + name)
        elif before[name] != after[name]:
            modified += 1
            print("M " + name)
    print(f"A={added} M={modified} D={deleted}")
