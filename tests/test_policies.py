

def test_policy_needs_offered_groups_and_binding_proof(event_factory):
    from ca_hpde_tracker.policies.models import PolicyVersion, PolicyBinding
    from ca_hpde_tracker.policies.service import inherit_groups
    from ca_hpde_tracker.models import DrivingGroup

    event = event_factory()
    policy = PolicyVersion(
        organizer_id=event.organizer,
        url="https://example.com/groups",
        content_hash="one",
        groups=[DrivingGroup(name="Green", point_by="required")],
    )
    binding = PolicyBinding(event_id=event.event_id, policy_id=policy.policy_id)
    assert inherit_groups(event, policy, binding, []) == []
    binding.offered_groups = ["Green"]
    binding.event_url = "https://example.com/event"
    binding.link_quote = "Run group rules"
    binding.group_quotes = {"Green": "Green group offered"}
    assert inherit_groups(event, policy, binding, [])[0].point_by == "required"
    override = DrivingGroup(name="Green", point_by="not_required")
    assert inherit_groups(event, policy, binding, [override])[0].point_by == "not_required"
    policy.season = 2027
    assert inherit_groups(event, policy, binding, []) == []


def test_policy_store_reuses_version_and_keeps_event_bindings(tmp_path):
    from ca_hpde_tracker.storage import Database
    from ca_hpde_tracker.policies.models import PolicyVersion, PolicyBinding
    from ca_hpde_tracker.policies.store import PolicyStore

    store = PolicyStore(Database(tmp_path / "events.sqlite3"))
    policy = PolicyVersion(
        organizer_id="HOD", url="https://example.com/groups", content_hash="same"
    )
    store.put_version(policy)
    store.put_version(policy)
    for event in ["one", "two"]:
        store.put_binding(PolicyBinding(event_id=event, policy_id=policy.policy_id))
    assert len(store.versions()) == 1
    assert len(store.bindings_for_event("one")) == 1
