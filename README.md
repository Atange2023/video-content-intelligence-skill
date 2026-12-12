## 授权声明

- 代码与 Skill：Apache License 2.0（详见 [LICENSE](LICENSE)）。保留版权与许可声明，改动处标注；在权属清晰的前提下允许商用与闭源分发。
- 课程内容、讲义、案例卡、图示：CC BY-NC-SA 4.0（署名、非商业、相同方式共享），详见 [CONTENT_LICENSE.md](CONTENT_LICENSE.md)。
- 品牌名、头像、Logo 不在上述授权范围内，使用需另行书面许可。
- 第三方素材按原出处许可执行。

# Video Content Intelligence

Video Content Intelligence (`vci`) turns a verified transcript into structured analysis and exportable documents. It supports transcript files offline, local media when optional speech-to-text is installed, trusted host payloads for live URLs, and failure-tolerant batches.

It does not treat a web page title or description as spoken content, bypass login walls, or promise that any live platform is reachable.

## Requirements

- Python 3.11 or newer
- Base dependencies: Pydantic, HTTPX, Typer, PyYAML, and python-docx
- Optional local transcription: `faster-whisper`

Run from the Skill root, the directory containing `pyproject.toml`. First try the portable source route with an already-verified absolute Python 3.11+ interpreter; it requires no package installation and must not imply network access.

## Portable source execution (no install)

Windows PowerShell:

```powershell
$SkillRoot = (Resolve-Path .).Path
$VciPython = "C:\absolute\path\to\verified\python.exe"
$env:PYTHONPATH = Join-Path $SkillRoot "src"
& $VciPython -m video_content_intelligence.cli --help
& $VciPython -m video_content_intelligence.cli doctor --output-dir "C:\approved\output-directory"
```

POSIX shell:

```sh
SKILL_ROOT="$(pwd)"
VCI_PYTHON="/absolute/path/to/verified/python3"
PYTHONPATH="$SKILL_ROOT/src" "$VCI_PYTHON" -m video_content_intelligence.cli --help
PYTHONPATH="$SKILL_ROOT/src" "$VCI_PYTHON" -m video_content_intelligence.cli doctor --output-dir "/approved/output-directory"
```

If both commands succeed, use the same absolute Python, module, and `PYTHONPATH` combination as `VCI_CMD`. If imports are missing, do not download automatically; use the authorized isolated-install fallback below.

## Isolated-install fallback: Windows PowerShell

```powershell
$SkillRoot = (Resolve-Path .).Path
$VciVenv = "C:\approved\temporary-or-output-directory\vci-venv"
python -m venv $VciVenv
& "$VciVenv\Scripts\python.exe" -m pip install -e $SkillRoot
$VCI_CMD = "$VciVenv\Scripts\vci.exe"
& $VCI_CMD --help
```

Install optional local transcription support only when needed:

```powershell
& "$VciVenv\Scripts\python.exe" -m pip install -e "$SkillRoot[transcription]"
& $VCI_CMD --help
```

For development checks, use `"$SkillRoot[dev]"` instead.

## Isolated-install fallback: POSIX shell

```sh
SKILL_ROOT="$(pwd)"
VCI_VENV="/approved/temporary-or-output-directory/vci-venv"
python3 -m venv "$VCI_VENV"
"$VCI_VENV/bin/python" -m pip install -e "$SKILL_ROOT"
VCI_CMD="$VCI_VENV/bin/vci"
"$VCI_CMD" --help
```

Install optional local transcription support only when needed:

```sh
"$VCI_VENV/bin/python" -m pip install -e "${SKILL_ROOT}[transcription]"
"$VCI_CMD" --help
```

To reuse a candidate found on `PATH`, first resolve it to an absolute application path, assign that path to `VCI_CMD`, and invoke only the absolute path:

```powershell
$VCI_CMD = (Get-Command vci -CommandType Application -ErrorAction Stop).Source
if (-not [IO.Path]::IsPathFullyQualified($VCI_CMD)) { throw "VCI_CMD is not absolute" }
& $VCI_CMD --help
& $VCI_CMD doctor --output-dir "C:\approved\output-directory"
```

```sh
VCI_CMD="$(command -v vci)"
case "$VCI_CMD" in /*) ;; *) echo "VCI_CMD is not absolute" >&2; exit 1 ;; esac
"$VCI_CMD" --help
"$VCI_CMD" doctor --output-dir "/approved/output-directory"
```

If absolute resolution, verification, or isolated installation fails, stop and report `DEPENDENCY_MISSING`; do not claim any content was processed.

## Configure

Copy `config.example.yaml` and edit the copy:

```yaml
output_dir: video-content-output
whisper_model: base
host_name: local
live_network: false
```

Configuration precedence is: built-in defaults, YAML, `VCI_*` environment variables, then CLI options. `live_network: true` is only a capability flag; it does not prove that a platform, account, or URL can be accessed.

In an interactive run, confirm the destination with the user and pass `--output-dir` explicitly.

## Run

`VCI_CMD` below stands for the exact invocation that passed both `--help` and `doctor`. For an installed Windows executable use `& $VCI_CMD`; for portable Windows use `& $VciPython -m video_content_intelligence.cli` with the same `PYTHONPATH`; for POSIX use the corresponding quoted absolute command.

First inspect local capabilities:

```powershell
& $VCI_CMD doctor --config .\config.yaml --output-dir .\video-content-output
```

Analyze the bundled UTF-8 transcript example:

```powershell
& $VCI_CMD from-transcript .\examples\transcript.txt --output-dir .\video-content-output
```

Analyze local media after installing the optional dependency:

```powershell
& $VCI_CMD from-media .\recording.mp4 --output-dir .\video-content-output
```

Analyze a live URL only with trusted host evidence:

```powershell
& $VCI_CMD analyze "https://www.douyin.com/video/123" --host-payload .\examples\host-payload.example.json --config .\config.doubao.yaml --output-dir .\video-content-output
```

Set `host_name: doubao` in `config.doubao.yaml` so it matches the payload. For URL inputs, the candidate locator must be the exact canonical URL or a trusted Douyin URL with the same `video_id`; mismatches return `PROVENANCE_MISMATCH`. The sample ID and payload text are schema examples only and make no claim of live-platform success.

Run a batch of URL or JSON lines:

```powershell
& $VCI_CMD batch .\examples\links.txt --output-dir .\video-content-output
```

One bad item is recorded without stopping later items. Run `& $VCI_CMD <command> --help` for the current command surface.

## Doubao/豆包 and Codex hosts

The CLI does not operate Doubao or any browser by itself. A capable host may retrieve transcript candidates and write a trusted JSON payload; pass that file to the verified executable's `analyze --host-payload` route. Codex and standalone runs use the same boundary: if no verified host connector supplies transcript evidence, use a user-provided transcript/local media file or return a disclosed failure. See [host integration](references/host-integration.md).

## Outputs

Successful items preserve source/provenance data, cleaned transcript text, an exact two-category classification (`专业主题报告` or `主题文章`), seven evidence-backed dimensions, and separately labeled creative suggestions. Batch runs also write a manifest and summary while retaining input order and per-item failures.

The chosen directory may contain Markdown, JSON, and Word artifacts according to the completed route. Treat JSON as the machine-readable record and the other formats as views of the same evidence. See [data model](references/data-model.md).

## Limitations and privacy

- Live URL success depends on a trusted host and evidence actually available for that URL.
- Account-wide collection, private content, login-wall bypass, and multiplatform access are not verified capabilities.
- Local media transcription requires the optional dependency and a locally available model.
- Model-generated analysis can only be as strong as the transcript evidence; unsupported dimensions must remain `无法判断`.
- Transcripts, media, payloads, and reports may contain sensitive material. Store them in an approved directory, minimize retention, and do not place credentials, cookies, tokens, or unnecessary personal data in payloads or logs.

## Troubleshooting

| Symptom | Safe response |
| --- | --- |
| `vci` is not recognized or not found | Complete the isolated setup above, verify the absolute executable with `--help`, and use that path. |
| Editable install or `--help` fails | Report `DEPENDENCY_MISSING` with the failed stage; request authorization if missing packages require download. |
| URL returns only a title/description | Record metadata separately; request a transcript, local media, or trusted host payload. |
| Host payload does not match the requested URL | Reject it and regenerate a payload bound to that URL. |
| Local media route is unavailable | Install the `transcription` extra, verify the executable, then rerun `doctor`. |
| One batch item fails | Inspect its failure record; allow the batch to continue. |
| Output location is unexpected | Rerun with a user-confirmed absolute or relative `--output-dir`. |
| A dimension lacks transcript support | Mark it `无法判断`; do not infer it from page metadata. |

## Next live test input

For the next controlled live test, provide:

1. One public video URL that is expected to remain available.
2. The host name and whether it can return transcript/subtitle candidates.
3. A trusted payload shaped like `examples/host-payload.example.json`, with no credentials or cookies.
4. A user-approved output directory.
5. The expected disclosure when transcript evidence is unavailable.

Do not include account credentials, session tokens, or private URLs.
