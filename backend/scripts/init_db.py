"""Create tables and (optionally) load sample vehicles.  Usage: python -m scripts.init_db [--seed] [--reset]"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from app.database import Base, SessionLocal, engine, init_db  # noqa: E402
from app.models import Vehicle  # noqa: E402

SAMPLE = Path(__file__).resolve().parent.parent / "app" / "data" / "sample_vehicles.json"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", action="store_true", help="insert sample vehicles if the table is empty")
    ap.add_argument("--reset", action="store_true", help="DROP all tables first (destroys data)")
    a = ap.parse_args()
    if a.reset:
        from app import models  # noqa: F401
        Base.metadata.drop_all(engine)
    init_db()
    print("Database initialised.")
    if a.seed:
        with SessionLocal() as db:
            if db.scalars(select(Vehicle)).first():
                print("Vehicles already exist; skipping seed.")
                return
            rows = json.loads(SAMPLE.read_text())
            db.add_all(Vehicle(**r) for r in rows)
            db.commit()
            print(f"Seeded {len(rows)} sample vehicles.")


if __name__ == "__main__":
    main()
