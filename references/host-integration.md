# Trusted host integration

Use a host payload when a browser-capable or platform-capable host, such as a Doubao/豆包 workflow, can supply transcript or subtitle evidence that the standalone CLI cannot retrieve itself. Use only the verified absolute invocation defined as `VCI_CMD` by the runtime gate.

## Boundary

The host retrieves evidence; `VCI_CMD` validates and analyzes it. The payload is not a credential transport and must not contain cookies, passwords, API keys, bearer tokens, or session data.

The standalone CLI and Codex without a verified connector cannot claim Doubao control, account access, private-content access, login-wall bypass, or general platform coverage.

## Payload shape

Use `examples/host-payload.example.json` as the safe template:

```json
{
  "host_name": "doubao",
  "transcript_candidates": [
    {
      "source_type": "host_subtitle",
      "source_locator": "https://www.douyin.com/video/123",
      "text": "示例字幕文本，仅用于展示字段结构。"
    }
  ],
  "title": "示例标题（不是字幕）",
  "description": "示例描述（不是字幕）"
}
```

Set `host_name: doubao` in YAML when the payload declares `host_name: doubao`. The configured and payload host names must match; otherwise record `PROVENANCE_MISMATCH` and reject the candidate.

Each candidate needs a verified `source_type`, a non-empty `source_locator`, and either non-empty `text` or a trusted local `media_path`. For host-supplied subtitle text, use `host_subtitle`.

For a URL route, accept `source_locator` only when it either:

- equals the requested canonical URL exactly; or
- is a URL on a trusted Douyin host recognized by the adapter and carries the same `video_id` as the requested canonical URL.

Any other host, missing/different `video_id`, or unrelated locator is `PROVENANCE_MISMATCH`. Reject it rather than analyzing the text.

Keep title and description at payload metadata level. They may be exported as metadata but never accepted as transcript text.

## Route

1. Complete the runtime gate and retain the exact verified absolute `VCI_CMD` invocation.
2. Ask the host for transcript/subtitle evidence for one exact public URL.
3. Remove secrets and unnecessary personal information.
4. Save the payload as valid UTF-8 JSON.
5. Set the matching trusted `host_name` in YAML.
6. Run `VCI_CMD analyze <exact-url> --host-payload <payload.json> --config <config.yaml> --output-dir <confirmed-dir>` using the verified absolute invocation.
7. Confirm the result preserves `host_name`, `source_type`, and `source_locator`, and that URL provenance passed the canonical/same-video gate.
8. If host identity or URL provenance fails, report `PROVENANCE_MISMATCH`. If no candidate survives validation, report the returned failure and request a transcript/local file. Do not substitute title or description.

## Batch payloads

For `VCI_CMD batch <input-file> --output-dir <confirmed-dir>`, place one URL or one complete JSON input object on each UTF-8 line. A host-backed object has `url` plus a `host_payload` containing the same fields above. Preserve order; a malformed, mismatched, or unavailable item becomes a per-item failure while later lines continue.
