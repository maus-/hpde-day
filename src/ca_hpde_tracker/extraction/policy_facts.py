from .event_facts import ExtractionBundle, extract_event_facts


async def extract_policy_facts(bundle: ExtractionBundle, *, extractor):
    return await extract_event_facts(
        bundle.model_copy(update={"policy": True}), extractor=extractor
    )
