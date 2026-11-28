from app.database import initialize_indexes


class RecordingCollection:
    def __init__(self):
        self.indexes = []

    def create_index(self, keys, **options):
        self.indexes.append((keys, options))
        return options.get("name")


class RecordingDatabase:
    def __init__(self):
        self.collections = {}

    def __getitem__(self, name):
        return self.collections.setdefault(name, RecordingCollection())

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return self[name]


def test_indexes_cover_simulation_id_and_chronological_queries():
    database = RecordingDatabase()

    initialize_indexes(database)

    simulations = database["simulations"].indexes
    assert any(
        keys == [("simulation_id", 1)]
        and options.get("unique") is True
        and options.get("name") == "simulation_id_unique"
        for keys, options in simulations
    )
    assert any(
        keys == [("created_at", -1)]
        and options.get("name") == "simulation_created_at_desc"
        for keys, options in simulations
    )
