import csv
from pathlib import Path


def count_rows(path):
    with Path(path).open(encoding="utf-8", newline="") as f:
        return sum(1 for _ in csv.DictReader(f))


if __name__ == "__main__":
    base = Path("data")
    for name in [
        "users.csv",
        "genealogies.csv",
        "genealogy_collaborators.csv",
        "members.csv",
        "marriages.csv",
        "parent_child.csv",
    ]:
        print(f"{name}: {count_rows(base / name)}")
