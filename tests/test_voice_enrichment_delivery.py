# ruff: noqa: INP001
"""Exercise the installed hook at the host's enrichment boundary."""

from __future__ import annotations

from dataclasses import replace
from inspect import signature
from pathlib import Path
from unittest.mock import Mock

import pytest
from mindroom.config.main import Config
from mindroom.constants import resolve_runtime_paths
from mindroom.conversation_resolver import MessageContext
from mindroom.hooks.context import HookBindings, HookContextSupport
from mindroom.hooks.ingress import IngressHookRunner
from mindroom.hooks.registry import HookRegistryState
from mindroom.inbound_turn_normalizer import DispatchPayload
from mindroom.plugin_api import MessageEnvelope, MessageTarget, SenderKind, TurnIntent, TurnOrigin, TurnTrust
from mindroom.tool_system.plugins import ConfigPlugins, staged_plugins
from mindroom.turn_policy import PreparedDispatch


@pytest.fixture
def runner(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> IngressHookRunner:
    """Load the manifest and use real hook bindings without a live Matrix bot."""
    plugin_path = Path(__file__).resolve().parents[1]
    config = Config.model_validate({"plugins": [{"path": str(plugin_path), "required": True}]})
    paths = resolve_runtime_paths(config_path=tmp_path / "config.yaml", storage_path=tmp_path, process_env={})
    with staged_plugins(config, paths) as generation:
        registry = ConfigPlugins.of(generation, config, paths).hooks
    [registered] = registry.hooks_for("message:enrich")
    assert (registered.hook_name, registered.timeout_ms) == ("voice-enrich", 200)
    state = HookRegistryState(registry)
    bindings = HookBindings(registry=registry, registry_state=state)
    monkeypatch.setattr(HookContextSupport, "bindings", lambda _self: bindings)
    support = HookContextSupport(Mock(config=config), paths, "helper", state, Mock(), Mock())
    return IngressHookRunner(support)


def _envelope(body: str) -> MessageEnvelope:
    sender = "@example:localhost"
    origin = TurnOrigin(
        transport_sender_id=sender,
        requester_id=sender,
        sender_entity_name=None,
        requester_entity_name=None,
        sender_kind=SenderKind.USER,
        requester_kind=SenderKind.USER,
        intent=TurnIntent.USER_MESSAGE,
        source_kind="message",
        trust=TurnTrust.EXTERNAL,
    )
    target = MessageTarget.resolve("!room:localhost", None, "$message")
    return MessageEnvelope("$message", target, body, (), (), "helper", origin=origin)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("body", "is_transcript"),
    [
        pytest.param("ordinary text", False, id="ordinary"),
        pytest.param("🎤 typed text", False, id="typed-prefix"),
        pytest.param("🎤 spoken text", True, id="voice-transcript"),
        pytest.param("typed context\n🎤 spoken text", True, id="mixed-transcript"),
    ],
)
async def test_registered_hook_only_adds_model_context_for_trusted_transcripts(
    runner: IngressHookRunner,
    capsys: pytest.CaptureFixture[str],
    body: str,
    *,
    is_transcript: bool,
) -> None:
    """Only the host's transcript field controls enrichment, on either host generation."""
    envelope = _envelope(body)
    supports_transcripts = hasattr(envelope, "voice_transcript")
    if supports_transcripts and is_transcript:
        envelope = replace(envelope, voice_transcript=True)
    context = MessageContext(
        am_i_mentioned=False,
        is_thread=False,
        thread_id=None,
        thread_history=(),
        mentioned_agents=[],
        has_non_agent_mentions=False,
    )
    dispatch = PreparedDispatch(envelope.requester_id, context, envelope.target, "test", envelope)
    payload = DispatchPayload(prompt=body, model_prompt=f"Context:\n{body}")
    # Newer runners require a turn ID; the installation-floor runner has no such parameter.
    enrich = runner.apply_message_enrichment
    turn = {"turn_id": "test-turn"} if "turn_id" in signature(enrich).parameters else {}
    result = await enrich(
        dispatch,
        payload,
        target_entity_name="helper",
        target_member_names=None,
        **turn,
    )

    assert "Hook execution succeeded" in capsys.readouterr().out
    assert result.envelope == envelope
    assert result.payload.prompt == body
    # The floor host predates transient enrichment; newer hosts must return none.
    assert not getattr(result, "transient_enrichment_items", ())
    if supports_transcripts and is_transcript:
        assert result.payload.model_prompt is not None
        assert result.payload.model_prompt.startswith(f"{payload.model_prompt}\n\n<mindroom_message_context>\n")
        assert result.payload.model_prompt.count('<item key="voice_transcription" cache_policy="volatile">') == 1
    else:
        assert result.payload.model_prompt == payload.model_prompt
