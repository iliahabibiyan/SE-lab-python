"""The data file of the k6 test of transfer-check (session 11).

One line for each request, separated by tabs: the access token of the OWNER of the source account, the source Sheba and
the destination Sheba. S3 calls transfer-check with the token of the customer who pays, so every request needs the token
of another owner. The tokens are signed here with JWT_SECRET (a login would need a slow bcrypt check for every user).

It runs INSIDE the s1 container (it needs the code of the service and the database), see perf/README.md:

    docker compose run --rm -T -e PYTHONPATH=/app -e ACCESS_TOKEN_MINUTES=480 -v "$PWD/perf:/perf:ro" \
        s1 python /perf/make_pairs.py 5000 > perf/data/pairs.tsv

The destination is always another ACTIVE account of LabBank, so every request takes the heaviest path of the endpoint.
"""

import sys

from sqlalchemy import func, select

from app.database import SessionLocal
from app.iban import is_valid_sheba
from app.models import Account, User
from app.tokens import create_access_token


def main(count: int) -> None:
    with SessionLocal() as db:
        rows = db.execute(
            select(Account.sheba_number, Account.user_id, User.token_version)
            .join(User, User.id == Account.user_id)
            .where(Account.status == "ACTIVE", User.status == "ACTIVE")
            .order_by(func.random())
            .limit(count * 2)
        ).all()
    if len(rows) < count * 2:
        sys.exit(f"Only {len(rows)} active accounts, {count * 2} are needed. Did you run perf/seed.sql?")

    # the first half are the sources, the second half the destinations: a source is never its own destination
    for (source, owner_id, version), (destination, _, _) in zip(rows[:count], rows[count:], strict=True):
        if not (is_valid_sheba(source) and is_valid_sheba(destination)):
            sys.exit(f"{source} or {destination} is not a valid Sheba: check perf/seed.sql")
        print(f"{create_access_token(owner_id, version)}\t{source}\t{destination}")
    print(f"{count} lines written", file=sys.stderr)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 5000)
