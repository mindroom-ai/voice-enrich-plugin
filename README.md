# Voice Enrich

[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![CI](https://github.com/mindroom-ai/voice-enrich-plugin/actions/workflows/plugin-ci.yml/badge.svg)](https://github.com/mindroom-ai/voice-enrich-plugin/actions/workflows/plugin-ci.yml)
[![Docs](https://img.shields.io/badge/docs-plugins-blue)](https://docs.mindroom.chat/plugins/)
[![Hooks](https://img.shields.io/badge/docs-hooks-blue)](https://docs.mindroom.chat/hooks/)

<picture>
  <source media="(prefers-reduced-motion: no-preference)" srcset="https://raw.githubusercontent.com/mindroom-ai/mindroom/main/assets/logo/logo-mark-animated.svg" />
  <img src="https://raw.githubusercontent.com/mindroom-ai/mindroom/main/assets/logo/logo-mark.svg" alt="MindRoom Logo" align="right" width="120" />
</picture>

A [MindRoom](https://github.com/mindroom-ai/mindroom) hook plugin that quietly tells agents when part or all of a message was transcribed from voice audio, so they account for speech-to-text errors without changing the visible chat message.

- **Voice-only activation:** adds guidance only for transcripts confirmed by MindRoom, not for typed `🎤 ` text, audio captions, or attachment placeholders.
- **Invisible to chat:** adds guidance only for the model during reasoning; the Matrix message body shown to users stays unchanged.
- **Zero config, zero I/O:** hooks-only with no plugin settings, agent tools, or network calls.

For turns that include a voice transcript, the plugin attaches this note to the model's prompt context:

```text
Treat the parts of this message transcribed from audio as approximate.
Speech-to-text can confuse similar-sounding words, proper names, and technical terms.
Punctuation and casing in those parts may not reflect the speaker's intent.
If an uncertain term changes the meaning, ask for clarification.
```

## Quick start

```bash
mindroom plugins install voice-enrich-plugin
```

```yaml
plugins:
  - path: plugins/voice-enrich-plugin
```

No plugin settings or agent tools are required.

Update later with `mindroom plugins update voice-enrich-plugin` (updating replaces the installed plugin directory, so keep a copy of custom `NOTE_TEXT` edits or use a manual checkout).
Installation needs MindRoom v2026.11.180 or later (plugin API 1.0).
Enrichment needs a MindRoom host that provides `MessageEnvelope.voice_transcript` (plugin API 1.77 or later).
Earlier hosts, including v2026.12.788, can still load the plugin but will add no voice guidance.

<details>
<summary><b>How it works</b></summary>

1. After normalizing the incoming turn, MindRoom marks whether it includes a trusted voice transcript.
2. On `message:enrich`, the `voice-enrich` hook (200 ms timeout) adds `voice_transcription` metadata with a volatile cache policy only when MindRoom reports a transcript.
3. For a turn containing both typed and transcribed text, the guidance applies only to the transcribed parts.
4. MindRoom places the guidance in the model context without modifying the visible Matrix event body.

</details>

## Hooks

| Hook | Event | Purpose |
|------|-------|---------|
| `voice-enrich` | `message:enrich` | Add voice transcription guidance when MindRoom confirms that the turn includes a voice transcript |
