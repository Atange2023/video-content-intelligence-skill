# Capability gates

Read this file before selecting an input route. A configured option is not proof that an executable or external service works.

## Runtime prerequisite

`command_not_installed` is a pre-route `unavailable` state. It applies when no absolute invocation passes both `--help` and `doctor`.

Recover in this order:

1. Locate the Skill root containing `pyproject.toml` and `src`.
2. Verify a known absolute `vci` executable with `--help`, then `doctor`.
3. If it is absent, use an already-verified absolute Python 3.11+ interpreter with process-local `PYTHONPATH=<skill-root>/src`; run `-m video_content_intelligence.cli --help`, then `doctor`. This portable route does not install packages or imply network access.
4. Only if portable execution fails, ask permission to create an isolated environment in a user-approved temporary or output directory. From the Skill root, install editable with that environment's Python: `python -m pip install -e <skill-root>` or an equivalent `uv` command.
5. Obtain authorization before any dependency download or network access.
6. Define `VCI_CMD` as the exact absolute executable or absolute Python/module invocation that passed both checks.

If discovery, installation, import, `--help`, or `doctor` fails, report `DEPENDENCY_MISSING`, identify the failed stage, and stop. Do not mark transcript, media, live, or batch routes available merely because source files exist.
| Route | Required evidence/capability | Command after runtime verification | If unavailable |
| --- | --- | --- | --- |
| Transcript file | Readable UTF-8 transcript supplied by the user | `VCI_CMD from-transcript <file> --output-dir <dir>` | Report the unreadable/empty input; request a valid transcript. |
| Local media | Readable local audio/video plus optional `faster-whisper` support | `VCI_CMD from-media <file> --output-dir <dir>` | Install the optional dependency or request a transcript. |
| Live URL | Requested URL plus transcript candidates from a trusted host payload | `VCI_CMD analyze <url> --host-payload <json> --output-dir <dir>` | Preserve any page metadata separately and report that no verified transcript is available. |
| Batch | UTF-8 lines containing URLs or JSON input objects | `VCI_CMD batch <file> --output-dir <dir>` | Record the line-level failure and continue. |

Only after `VCI_CMD --help` succeeds, run `VCI_CMD doctor`. Interpret its result narrowly: it reports local/configured capabilities without testing or guaranteeing any platform.

## Live-platform boundary

- Treat Doubao/豆包 as a host integration, not a built-in CLI platform adapter.
- Treat Codex or standalone execution the same way unless a verified host connector supplies a payload.
- Never infer account access, private-video access, login-wall bypass, or multiplatform support from configuration or from one successful URL.
- Disclose the exact unavailable capability and offer the safe fallback: transcript file, local media, or trusted host payload.
- Treat title, description, author name, thumbnail text, and page summary as metadata. None is a transcript.

## Capability report language

Use explicit states:

- `available`: verified locally for the present route.
- `unavailable`: checked and not present; includes `command_not_installed` before setup.
- `unverified`: configured or requested but not tested for this input.

Do not translate `unverified` into “supported.”
