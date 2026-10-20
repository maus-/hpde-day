from .models import PolicyVersion, PolicyBinding


class PolicyStore:
    def __init__(self, database):
        self.database = database

    def put_version(self, policy, *, connection=None):
        if connection is None:
            with self.database.transaction() as db:
                self.put_version(policy, connection=db)
            return
        connection.execute(
            "INSERT OR REPLACE INTO policy_versions VALUES (?,?)",
            (policy.policy_id, policy.model_dump_json()),
        )

    def put_binding(self, binding, *, connection=None):
        if connection is None:
            with self.database.transaction() as db:
                self.put_binding(binding, connection=db)
            return
        connection.execute(
            "INSERT OR REPLACE INTO policy_bindings VALUES (?,?,?)",
            (
                binding.event_id + ":" + binding.policy_id,
                binding.event_id,
                binding.model_dump_json(),
            ),
        )

    def versions(self):
        with self.database.connection() as db:
            return [
                PolicyVersion.model_validate_json(r[0])
                for r in db.execute("SELECT payload FROM policy_versions")
            ]

    def bindings_for_event(self, event_id):
        with self.database.connection() as db:
            return [
                PolicyBinding.model_validate_json(r[0])
                for r in db.execute(
                    "SELECT payload FROM policy_bindings WHERE event_id=?", (event_id,)
                )
            ]
