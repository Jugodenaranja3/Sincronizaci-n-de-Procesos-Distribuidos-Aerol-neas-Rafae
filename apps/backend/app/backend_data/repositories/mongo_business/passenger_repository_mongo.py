from __future__ import annotations

from typing import Any
import uuid

from pymongo.database import Database

from ...mongo_seed import COLL_PASSENGERS


class MongoPassengerRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def find_by_passport(self, passport_number: str) -> dict[str, Any] | None:
        return self.db[COLL_PASSENGERS].find_one(
            {"passportNumber": passport_number.strip()}
        )

    def create_passenger(
        self,
        *,
        passport_number: str,
        full_name: str,
        email: str | None,
    ) -> dict[str, Any]:
        doc = {
            "_id": str(uuid.uuid4()),
            "passportNumber": passport_number.strip(),
            "fullName": full_name.strip(),
            "email": email.strip() if email else None,
        }
        self.db[COLL_PASSENGERS].insert_one(doc)
        return doc