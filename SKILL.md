---
name: video-content-intelligence
description: Use when an agent must extract and analyze verifiable video content from a transcript file, local media, a supported live URL with trusted host evidence, or a mixed batch without fabricating unavailable transcripts.
---

# Video Content Intelligence

Turn verified transcript evidence into structured analysis and publication-ready derivatives. Treat provenance as part of every result: page titles and descriptions are metadata, never transcripts.

## Establish the runtime first

Complete this gate before any content-processing command. `VCI_CMD` below means one verified absolute invocation, not an assumed bare command.

1. Locate the Skill root: the directory containing this `SKILL.md` and `pyproject.toml`.
2. If an absolute `vci` executable is already known, run `<absolute-vci> --help`. Use it only when verification succeeds.
3. Otherwise, if an absolute, already-verified Python 3.11+ interpreter exists, try the portable source route without installing or using the network:
   - Set `PYTHONPATH` to `<skill-root>/src` for the process.
   - Run `<absolute-python> -m video_content_intelligence.cli --help`.
   - If it succeeds, define `VCI_CMD` as that exact environment plus absolute Python/module command.
4. Only if neither route works, ask permission to create an isolated virtual environment in a user-approved temporary or output directory. From the Skill root, run editable install with the environment's Python: `python -m pip install -e <skill-root>` or an equivalent `uv` command.
5. Ask for authorization before any dependency download or network access. Do not imply that editable installation is offline, and do not install into an unrelated existing environment.
6. Verify the installed absolute executable with `--help`; define `VCI_CMD` as `<venv>\Scripts\vci.exe` on Windows or `<venv>/bin/vci` on POSIX.
7. Run `VCI_CMD doctor`. Continue only after both `--help` and `doctor` execute. Report the capability states narrowly.
8. If discovery, portable execution, environment creation, installation, `--help`, or `doctor` fails, report `DEPENDENCY_MISSING` with the failed stage and safe next action. Stop; do not claim any content was processed.
## Gate capabilities

1. Run `VCI_CMD doctor` and report only the capabilities it actually confirms.
2. Ask the user to confirm an output directory before processing. Pass it with `--output-dir`; do not silently rely on the default when working interactively.
3. Select exactly one supported route:
   - UTF-8 transcript: `VCI_CMD from-transcript <file> --output-dir <dir>`
   - Local audio/video with the optional transcription dependency: `VCI_CMD from-media <file> --output-dir <dir>`
   - Live URL plus a trusted host payload: `VCI_CMD analyze <url> --host-payload <json> --output-dir <dir>`
   - UTF-8 URL/JSON-lines batch: `VCI_CMD batch <file> --output-dir <dir>`
4. Use `VCI_CMD <command> --help` for current flags. Read [capabilities.md](references/capabilities.md) before choosing a live or media route.

## Preserve source truth

- Require a transcript candidate whose provenance is explicit. Reject a page title, description, summary, or model guess as transcript evidence.
- Route Doubao/豆包 browser or host results through `--host-payload`; do not claim the standalone CLI can control Doubao. In Codex or another host without a verified connector, request a transcript/local file or record the limitation.
- Disclose unverified account access, private content, login-wall access, and unsupported platforms. Never imply one working URL proves account-wide or multiplatform capability.
- On missing or untrusted transcript evidence, emit the structured failure and actionable next input; do not reconstruct the speech.
- In a batch, record each failed item and continue the remaining items in source order.

## Enforce the analysis contract

1. Classify content as exactly `专业主题报告` or `主题文章`; include the transcript evidence supporting the choice.
2. Fill all seven dimensions. For every dimension, attach a transcript quotation or precise transcript reference; otherwise write `无法判断` and explain what evidence is missing.
3. Keep source analysis and optional creative suggestions in separate labeled sections. Suggestions are proposals, not transcript facts, and must never be presented as the speaker's words.
4. Preserve input provenance, item order, failure state, and artifact paths in the result. Use [data-model.md](references/data-model.md) for the detailed record and output contracts.

## Host integration

Read [host-integration.md](references/host-integration.md) before accepting host-provided transcript candidates. Require configured `host_name` to match the payload. For URL routes, require `source_locator` to equal the canonical URL or use a trusted Douyin host with the same `video_id`; otherwise return `PROVENANCE_MISMATCH`. Disclose which host supplied the evidence.

## Failure contract

Return the attempted input, route, capability state, failure code/message, available metadata, and the next safe action. A truthful partial result is complete; invented transcript text is not.
