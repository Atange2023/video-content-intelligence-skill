from __future__ import annotations

import json
import tomllib
from pathlib import Path

from typer.testing import CliRunner

from video_content_intelligence.cli import _decode_batch_line, app
from video_content_intelligence.pipeline import VideoPipeline

runner = CliRunner()


def test_pyproject_declares_runtime_extras_dev_and_cli_install_contract() -> None:
    pyproject = tomllib.loads(
        (Path(__file__).parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    )

    project = pyproject["project"]
    dependencies = {item.split(">=", 1)[0].lower() for item in project["dependencies"]}
    assert dependencies == {"pydantic", "httpx", "typer", "pyyaml", "python-docx"}
    assert any(
        item.lower().startswith("faster-whisper>=")
        for item in project["optional-dependencies"]["transcription"]
    )
    dev = {
        item.split(">=", 1)[0].lower()
        for item in project["optional-dependencies"]["dev"]
    }
    assert dev == {"pytest", "pytest-cov", "ruff", "mypy", "types-pyyaml"}
    assert project["scripts"]["vci"] == "video_content_intelligence.cli:app"


def test_help_lists_the_supported_commands() -> None:
    result = runner.invoke(app, ["--help"])

    assert result.exit_code == 0
    for command in ("analyze", "batch", "from-media", "from-transcript", "doctor"):
        assert command in result.stdout


def test_from_transcript_completes_the_offline_chain_with_manifest(
    tmp_path: Path,
) -> None:
    transcript = tmp_path / "talk.txt"
    transcript.write_text(
        "第一，三个方法。研究数据证明有效。关注我。学习", encoding="utf-8"
    )
    output = tmp_path / "reports"

    result = runner.invoke(
        app,
        ["from-transcript", str(transcript), "--output-dir", str(output)],
    )

    assert result.exit_code == 0, result.stdout
    assert "succeeded" in result.stdout.lower()
    assert len(list(output.glob("*.json"))) == 2
    assert len(list(output.glob("*.md"))) == 2
    assert len(list(output.glob("*.docx"))) == 1
    manifest = json.loads((output / "batch-manifest.json").read_text("utf-8"))
    assert manifest["succeeded"] == 1


def test_cli_output_directory_overrides_environment_and_yaml(
    tmp_path: Path, monkeypatch: object
) -> None:
    transcript = tmp_path / "talk.txt"
    transcript.write_text("这是可验证的用户转录。", encoding="utf-8")
    config = tmp_path / "config.yaml"
    config.write_text("output_dir: yaml-output\n", encoding="utf-8")
    monkeypatch.setenv("VCI_OUTPUT_DIR", str(tmp_path / "env-output"))
    cli_output = tmp_path / "cli-output"

    result = runner.invoke(
        app,
        [
            "from-transcript",
            str(transcript),
            "--config",
            str(config),
            "--output-dir",
            str(cli_output),
        ],
    )

    assert result.exit_code == 0, result.stdout
    assert (cli_output / "batch-manifest.json").is_file()
    assert not (tmp_path / "env-output").exists()


def test_analyze_without_verified_host_candidate_fails_actionably() -> None:
    result = runner.invoke(app, ["analyze", "https://www.douyin.com/video/42"])

    assert result.exit_code != 0
    assert "transcript_unavailable" in result.stdout
    assert "host payload" in result.stdout.lower()


def test_doctor_marks_missing_optional_dependencies_without_printing_secrets(
    tmp_path: Path, monkeypatch: object
) -> None:
    monkeypatch.setenv("VCI_API_KEY", "sk-super-secret-value")
    monkeypatch.setattr(
        "video_content_intelligence.cli._module_available", lambda name: False
    )
    monkeypatch.setattr(
        "video_content_intelligence.cli._ffmpeg_available", lambda: False
    )

    result = runner.invoke(app, ["doctor", "--output-dir", str(tmp_path)])

    assert result.exit_code == 0
    assert "Python: available" in result.stdout
    assert "faster-whisper: unavailable" in result.stdout
    assert "FFmpeg: unavailable" in result.stdout
    assert "live-network: unavailable" in result.stdout
    assert "sk-super-secret-value" not in result.stdout


def test_analyze_uses_configured_host_name_to_reject_mismatched_payload(
    tmp_path: Path,
) -> None:
    output = tmp_path / "reports"
    config = tmp_path / "config.yaml"
    config.write_text(
        f"host_name: doubao\noutput_dir: {output.as_posix()}\n", encoding="utf-8"
    )
    payload = tmp_path / "payload.json"
    payload.write_text(
        json.dumps(
            {
                "host_name": "not-doubao",
                "transcript_candidates": [
                    {
                        "source_type": "host_subtitle",
                        "source_locator": "https://www.douyin.com/video/7123",
                        "text": "verified host transcript",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    result = runner.invoke(
        app,
        [
            "analyze",
            "https://www.douyin.com/video/7123",
            "--host-payload",
            str(payload),
            "--config",
            str(config),
        ],
    )

    assert result.exit_code != 0
    assert "provenance_mismatch" in result.stdout
    assert not list(output.glob("video-*.docx"))


def test_batch_isolates_malformed_json_line_and_continues_in_order(
    tmp_path: Path,
) -> None:
    output = tmp_path / "reports"
    batch_file = tmp_path / "batch.txt"
    private_bad_line = "{PRIVATE_BATCH_LINE_DO_NOT_LEAK"
    batch_file.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "url": "https://www.douyin.com/video/111",
                        "transcript_text": "first verified transcript",
                    }
                ),
                private_bad_line,
                json.dumps(
                    {
                        "url": "https://www.douyin.com/video/333",
                        "transcript_text": "third verified transcript",
                    }
                ),
            ]
        ),
        encoding="utf-8",
    )

    result = runner.invoke(
        app,
        ["batch", str(batch_file), "--output-dir", str(output)],
    )

    assert result.exit_code == 1
    manifest_text = (output / "batch-manifest.json").read_text(encoding="utf-8")
    manifest = json.loads(manifest_text)
    assert (manifest["total"], manifest["succeeded"], manifest["failed"]) == (3, 2, 1)
    assert [item["status"] for item in manifest["results"]] == [
        "succeeded",
        "failed",
        "succeeded",
    ]
    assert [item["canonical_url"] for item in manifest["results"]] == [
        "https://www.douyin.com/video/111",
        "batch://line/2",
        "https://www.douyin.com/video/333",
    ]
    assert manifest["results"][1]["error"]["code"] == "validation_error"
    assert private_bad_line not in manifest_text
    assert private_bad_line not in result.stdout


def test_malformed_batch_line_uses_a_redacted_stable_ref(tmp_path: Path) -> None:
    private_bad_line = "{PRIVATE_BATCH_LINE_DO_NOT_LEAK"
    item = _decode_batch_line(private_bad_line, 2)

    manifest = VideoPipeline(output_dir=tmp_path).run_batch([item])

    result = manifest.results[0]
    assert result.status.value == "failed"
    assert result.error is not None
    assert result.error.code.value == "validation_error"
    assert result.ref.original_url == "batch://line/2"
    assert result.ref.canonical_url == "batch://line/2"
    assert private_bad_line not in repr(result)
