from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.database import Database


def create_mongo_client(uri: str) -> MongoClient:
    return MongoClient(
        uri,
        serverSelectionTimeoutMS=3000,
        connectTimeoutMS=3000,
        appname="city-disaster-digital-twin",
        tz_aware=True,
    )


def initialize_indexes(database: Database) -> None:
    database.scenarios.create_index(
        [("created_at", ASCENDING)], name="scenario_created_at"
    )
    database.simulations.create_index(
        [("simulation_id", ASCENDING)], unique=True, name="simulation_id_unique"
    )
    database.simulations.create_index(
        [("created_at", DESCENDING)], name="simulation_created_at_desc"
    )
