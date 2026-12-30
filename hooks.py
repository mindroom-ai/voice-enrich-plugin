"""Voice transcription enrichment hook."""

from __future__ import annotations

from mindroom.plugin_api import EnrichmentItem, MessageEnrichContext, hook

NOTE_TEXT = """Treat the parts of this message transcribed from audio as approximate.
Speech-to-text can confuse similar-sounding words, proper names, and technical terms.
Punctuation and casing in those parts may not reflect the speaker's intent.
If an uncertain term changes the meaning, ask for clarification."""


@hook(event="message:enrich", name="voice-enrich", timeout_ms=200)
async def voice_enrich(ctx: MessageEnrichContext) -> list[EnrichmentItem]:
    """Annotate voice-transcribed messages for the model without changing the event body."""
    # Only the host can establish transcript provenance; older hosts cannot report it.
    if getattr(ctx.envelope, "voice_transcript", False) is not True:
        return []

    ctx.add_metadata("voice_transcription", NOTE_TEXT, cache_policy="volatile")
    return []


__all__ = ["NOTE_TEXT", "voice_enrich"]
