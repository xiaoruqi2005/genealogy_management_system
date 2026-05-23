import argparse
import csv
import hashlib
import secrets
import random
from datetime import datetime
from pathlib import Path

try:
    from werkzeug.security import generate_password_hash
except ImportError:
    generate_password_hash = None


SURNAMES = ["Li", "Wang", "Zhang", "Liu", "Chen", "Yang", "Zhao", "Huang", "Zhou", "Wu"]
GIVEN_A = ["An", "Bo", "Chen", "Da", "En", "Feng", "Guang", "Hao", "Jia", "Kai"]
GIVEN_B = ["ming", "hua", "lin", "yuan", "qing", "xuan", "ning", "ran", "wen", "zhen"]


def distribute_even(total, buckets):
    if total < buckets * 2:
        raise ValueError("total must allow at least two members per generation")
    base = total // buckets
    base -= base % 2
    sizes = [base for _ in range(buckets)]
    remainder = total - sum(sizes)
    i = 0
    while remainder > 0:
        sizes[i % buckets] += 2
        remainder -= 2
        i += 1
    return sizes


def genealogy_sizes(total, count, large_size):
    if total % 2 or large_size % 2:
        raise ValueError("total and large_size must be even")
    if count < 2:
        raise ValueError("count must be at least 2")
    remaining = total - large_size
    if remaining < (count - 1) * 60:
        raise ValueError("remaining size is too small for 30 generations")
    base = remaining // (count - 1)
    base -= base % 2
    sizes = [large_size] + [base for _ in range(count - 1)]
    remainder = total - sum(sizes)
    i = 1
    while remainder > 0:
        sizes[i] += 2
        remainder -= 2
        i += 1
        if i == count:
            i = 1
    return sizes


def write_csv(path, headers, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        writer.writerows(rows)


def password_hash(password):
    if generate_password_hash:
        return generate_password_hash(password)
    salt = secrets.token_hex(8)
    iterations = 1_000_000
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations)
    return f"pbkdf2:sha256:{iterations}${salt}${digest.hex()}"


def build(args):
    random.seed(args.seed)
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    now = datetime.now().isoformat(timespec="seconds")

    users = []
    default_hash = password_hash(args.default_password)
    for i in range(1, 21):
        users.append([i, f"user{i}", default_hash, now])

    genealogies = []
    collaborators = []
    members = []
    marriages = []
    parent_child = []

    member_id = 1
    marriage_id = 1
    relation_id = 1
    sizes = genealogy_sizes(args.total, args.genealogies, args.large_size)

    for genealogy_id, size in enumerate(sizes, start=1):
        surname = SURNAMES[(genealogy_id - 1) % len(SURNAMES)]
        owner_id = ((genealogy_id - 1) % 10) + 1
        genealogies.append([
            genealogy_id,
            f"{surname} Family Genealogy",
            surname,
            f"{2020 + genealogy_id % 6}-05-01",
            owner_id,
            now,
            now,
        ])
        collaborators.append([genealogy_id, owner_id + 10, "editor", now])

        generation_sizes = distribute_even(size, args.generations)
        previous_couples = []

        for generation, generation_size in enumerate(generation_sizes, start=1):
            current_members = []
            birth_base = 1200 + (generation - 1) * 25 + genealogy_id

            for j in range(generation_size):
                gender = "M" if j % 2 == 0 else "F"
                name = f"{surname} {GIVEN_A[(j + generation) % len(GIVEN_A)]}{GIVEN_B[(j + genealogy_id) % len(GIVEN_B)]}{member_id}"
                birth_year = birth_base + random.randint(-3, 3)
                death_year = ""
                if birth_year <= 1970 and random.random() < 0.88:
                    death_year = birth_year + random.randint(55, 92)
                members.append([
                    member_id,
                    genealogy_id,
                    name,
                    gender,
                    birth_year,
                    death_year,
                    generation,
                    f"Generated biography for generation {generation}.",
                    now,
                    now,
                ])
                current_members.append((member_id, gender, birth_year))
                member_id += 1

            current_couples = []
            for pair_start in range(0, len(current_members), 2):
                husband = current_members[pair_start]
                wife = current_members[pair_start + 1]
                current_couples.append((husband[0], wife[0], husband[2], wife[2]))
                marriages.append([
                    marriage_id,
                    genealogy_id,
                    husband[0],
                    wife[0],
                    max(husband[2], wife[2]) + random.randint(18, 28),
                    "",
                    now,
                ])
                marriage_id += 1

            if generation > 1:
                for idx, child in enumerate(current_members):
                    father_id, mother_id, _, _ = previous_couples[idx % len(previous_couples)]
                    parent_child.append([relation_id, genealogy_id, father_id, child[0], "father", now])
                    relation_id += 1
                    parent_child.append([relation_id, genealogy_id, mother_id, child[0], "mother", now])
                    relation_id += 1

            previous_couples = current_couples

    write_csv(out / "users.csv", ["id", "username", "password_hash", "created_at"], users)
    write_csv(out / "genealogies.csv", ["id", "title", "surname", "revision_time", "owner_user_id", "created_at", "updated_at"], genealogies)
    write_csv(out / "genealogy_collaborators.csv", ["genealogy_id", "user_id", "role", "invited_at"], collaborators)
    write_csv(out / "members.csv", ["id", "genealogy_id", "name", "gender", "birth_year", "death_year", "generation", "biography", "created_at", "updated_at"], members)
    write_csv(out / "marriages.csv", ["id", "genealogy_id", "husband_id", "wife_id", "marriage_year", "divorce_year", "created_at"], marriages)
    write_csv(out / "parent_child.csv", ["id", "genealogy_id", "parent_id", "child_id", "relation_type", "created_at"], parent_child)

    print(f"Generated {len(genealogies)} genealogies")
    print(f"Generated {len(members)} members")
    print(f"Generated {len(parent_child)} parent-child rows")
    print(f"Generated {len(marriages)} marriages")
    print(f"Seed users: user1..user20, password: {args.default_password}")


def main():
    parser = argparse.ArgumentParser(description="Generate simulated genealogy CSV data.")
    parser.add_argument("--output", default="data", help="CSV output directory")
    parser.add_argument("--total", type=int, default=100000, help="total member count")
    parser.add_argument("--genealogies", type=int, default=10, help="genealogy count")
    parser.add_argument("--large-size", type=int, default=50000, help="member count of the largest genealogy")
    parser.add_argument("--generations", type=int, default=30, help="generation count per genealogy")
    parser.add_argument("--seed", type=int, default=20260521)
    parser.add_argument("--default-password", default="123456")
    args = parser.parse_args()
    build(args)


if __name__ == "__main__":
    main()
