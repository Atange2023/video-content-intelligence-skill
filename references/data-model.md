# Data and output contract

Use this logical contract when reading or explaining results. JSON field names may evolve; use the emitted JSON as the authoritative machine-readable schema for the installed version.

## Input record

Each item must preserve:

| Element | Requirement |
| --- | --- |
| Input identity | Original URL or file path and stable batch position. |
| Route | Transcript, media, trusted-host URL, or batch. |
| Metadata | Page/file metadata kept separate from transcript evidence. |
| Transcript candidate | Text or local subtitle/audio-derived text with source and provenance. |
| Host binding | Host name and requested URL when a host payload is used. |

## Result record

Each item is either a success or a disclosed failure.

A successful record contains:

1. Input identity, route, and provenance.
2. Verified and cleaned transcript content.
3. Classification: exactly `专业主题报告` or `主题文章`, plus supporting transcript evidence.
4. Seven-dimension analysis. Every dimension has a conclusion and transcript evidence/reference, or the conclusion `无法判断` with the missing-evidence reason.
5. Source analysis separated from an optional, explicitly labeled creative-suggestions section.
6. Paths to written artifacts.

A failure record contains:

1. Input identity and attempted route.
2. Capability state and failure code/message.
3. Available metadata, explicitly labeled as non-transcript.
4. The missing or rejected evidence.
5. A safe next action.

Never fill a transcript, classification rationale, or seven-dimension evidence slot with page description text.

## Seven-dimension rule

Use all seven dimensions: `hook`, `structure`, `value`, `proof`, `cta`, `emotion`, and `tags`. The invariant is structural:

```text
dimension:
  conclusion: <evidence-backed finding | 无法判断>
  evidence: <transcript quotation/reference | missing-evidence explanation>
```

Do not omit dimensions. Do not insert rewrite ideas into the evidence or conclusion slots. Put proposed hooks, CTAs, rearrangements, or phrasing only under `创作建议（可选）` or the equivalent explicitly labeled suggestions section.

## Batch contract

- Preserve source order and one result per input line.
- Isolate failures: one 404, malformed object, or missing transcript does not cancel later items.
- Write a manifest with per-item status/artifact references and a human-readable summary.
- Count success and failure independently; never report a partial batch as wholly successful.

## Artifact contract

- JSON is the machine-readable provenance and result record.
- Markdown is the readable report.
- Word output, when emitted, is a presentation of the same evidence and status.
- Batch manifest/summary aggregate item records without erasing failures.

Use the user-confirmed `--output-dir` for all artifacts and report the final paths.
