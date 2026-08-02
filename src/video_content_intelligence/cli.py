"""Typer command-line interface for local, verifiable video analysis."""

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
from pathlib import Path
from typing import Annotated

import typer

from .config import AppConfig, load_config
from .errors import ErrorCode, PipelineError
from .models import BatchManifest, Status, VideoResult
from .pipeline import PipelineInput, VideoPipeline, _InvalidBatchLine

app = typer.Typer(no_args_is_help=True, help="Analyze verified video transcripts.")

ConfigOption = Annotated[Path | None, typer.Option("--config", help="YAML config file")]
OutputOption = Annotated[
    Path | None, typer.Option("--output-dir", help="Directory for reports")
]


@app.command()
def analyze(
    url: Annotated[str, typer.Argument(help="Live video URL")],
    host_payload: Annotated[
        Path | None,
        typer.Option("--host-payload", help="Trusted JSON payload from the host"),
    ] = None,
    config: ConfigOption = None,
    output_dir: OutputOption = None,
) -> None:
    """Analyze a URL only when a trusted host supplies transcript candidates."""
    context: dict[str, object] = {"url": url}
    if host_payload is not None:
        try:
            context["host_payload"] = json.loads(host_payload.read_text("utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            _fail(PipelineError(ErrorCode.VALIDATION_ERROR, "Host payload is invalid."))
            raise AssertionError("unreachable") from exc
    result = _pipeline(config, output_dir).run_one(context)
    _print_result(result)


@app.command("from-transcript")
def from_transcript(
    transcript_file: Annotated[Path, typer.Argument(help="UTF-8 transcript file")],
    config: ConfigOption = None,
    output_dir: OutputOption = None,
) -> None:
    """Run the complete offline path from a user-supplied transcript."""
    try:
        text = transcript_file.read_text(encoding="utf-8")
    except OSError:
        _fail(
            PipelineError(
                ErrorCode.TRANSCRIPT_UNAVAILABLE,
                "Transcript file could not be read; check the local path and encoding.",
            )
        )
    result = _pipeline(config, output_dir).run_one({"transcript_text": text})
    _print_result(result)


@app.command("from-media")
def from_media(
    media_file: Annotated[Path, typer.Argument(help="Local audio or video file")],
    config: ConfigOption = None,
    output_dir: OutputOption = None,
) -> None:
    """Transcribe a local media file through the optional faster-whisper boundary."""
    result = _pipeline(config, output_dir).run_one({"media_path": str(media_file)})
    _print_result(result)


@app.command()
def batch(
    input_file: Annotated[
        Path, typer.Argument(help="UTF-8 lines containing URLs or JSON input objects")
    ],
    config: ConfigOption = None,
    output_dir: OutputOption = None,
) -> None:
    """Process URL or JSON inputs independently in their original order."""
    try:
        lines = input_file.read_text("utf-8").splitlines()
    except OSError:
        _fail(
            PipelineError(
                ErrorCode.VALIDATION_ERROR,
                "Batch input could not be read.",
            )
        )
    items = [
        _decode_batch_line(line, line_number)
        for line_number, line in enumerate(lines, start=1)
        if line.strip()
    ]
    manifest = _pipeline(config, output_dir).run_batch(items)
    _print_manifest(manifest)
    if manifest.failed:
        raise typer.Exit(code=1)


@app.command()
def doctor(
    config: ConfigOption = None,
    output_dir: OutputOption = None,
) -> None:
    """Report local capabilities without attempting or claiming platform success."""
    try:
        settings = _settings(config, output_dir)
        writable = _directory_writable(settings.output_dir)
        config_status = "available"
    except ValueError:
        settings = AppConfig(output_dir=output_dir or Path("video-content-output"))
        writable = False
        config_status = "unavailable"
    checks = (
        ("Python", True, f"{sys.version_info.major}.{sys.version_info.minor}"),
        ("faster-whisper", _module_available("faster_whisper"), None),
        ("FFmpeg", _ffmpeg_available(), None),
        ("config", config_status == "available", None),
        ("output-writeability", writable, None),
        ("live-network", settings.live_network, None),
    )
    for label, available, detail in checks:
        suffix = f" ({detail})" if detail else ""
        typer.echo(f"{label}: {'available' if available else 'unavailable'}{suffix}")


def _settings(config: Path | None, output_dir: Path | None) -> AppConfig:
    return load_config(config, cli_overrides={"output_dir": output_dir})


def _pipeline(config: Path | None, output_dir: Path | None) -> VideoPipeline:
    try:
        settings = _settings(config, output_dir)
    except ValueError:
        _fail(PipelineError(ErrorCode.VALIDATION_ERROR, "Configuration is invalid."))
    return VideoPipeline(
        output_dir=settings.output_dir,
        host_name=settings.host_name,
        whisper_model=settings.whisper_model,
    )


def _print_result(result: VideoResult) -> None:
    if result.status is Status.SUCCEEDED:
        typer.echo(f"succeeded: {result.ref.canonical_url}")
        return
    assert result.error is not None
    _fail(result.error)


def _print_manifest(manifest: BatchManifest) -> None:
    typer.echo(
        f"total={manifest.total} succeeded={manifest.succeeded} "
        f"failed={manifest.failed}"
    )


def _fail(error: PipelineError) -> None:
    typer.echo(f"{error.code.value}: {error.message}")
    raise typer.Exit(code=1)


def _decode_batch_line(
    line: str, line_number: int
) -> PipelineInput | _InvalidBatchLine:
    stripped = line.strip()
    if stripped.startswith(("{", "[")):
        try:
            value = json.loads(stripped)
        except json.JSONDecodeError:
            return _InvalidBatchLine(f"batch://line/{line_number}")
        return (
            value
            if isinstance(value, dict)
            else _InvalidBatchLine(f"batch://line/{line_number}")
        )
    return stripped


def _module_available(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def _ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None


def _directory_writable(directory: Path) -> bool:
    try:
        directory.mkdir(parents=True, exist_ok=True)
        probe = directory / ".vci-write-check"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return True
    except OSError:
        return False


if __name__ == "__main__":
    app()
