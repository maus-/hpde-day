def test_structured_output_has_no_open_ended_mapping():
    from openai.lib._pydantic import to_strict_json_schema
    from ca_hpde_tracker.extraction.event_facts import EventProposal

    schema = to_strict_json_schema(EventProposal)

    def check(node):
        if isinstance(node, dict):
            assert not isinstance(node.get("additionalProperties"), dict), (
                "Responses strict schema cannot describe arbitrary mappings"
            )
            for value in node.values():
                check(value)
        elif isinstance(node, list):
            for value in node:
                check(value)

    check(schema)
