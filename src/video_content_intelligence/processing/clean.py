"""Conservative transcript cleaning with an audit trail."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class CleanedTranscript:
    text: str
    transformations: list[str]


_FILLER_WORDS = ("\u90a3\u4e2a", "\u55ef", "\u5443", "\u989d")
_PUNCTUATION = "\uff0c\u3002\uff01\uff1f\uff1b\u3001,!?;"
_REPEATED_ORAL_FRAGMENT = re.compile(
    r"(?P<fragment>[\u4e00-\u9fff]{1,4})[\uff0c,](?P=fragment)"
    r"(?![\u4e00-\u9fff])"
)


def _remove_adjacent_repeats(text: str, transformations: list[str]) -> str:
    def replace(match: re.Match[str]) -> str:
        fragment = match.group("fragment")
        if fragment in _FILLER_WORDS and len(fragment) == 1:
            return match.group(0)
        transformations.append(f"removed adjacent repeated fragment: {fragment}")
        return fragment

    previous = None
    while text != previous:
        previous = text
        text = _REPEATED_ORAL_FRAGMENT.sub(replace, text)
    return text


def _remove_isolated_fillers(text: str, transformations: list[str]) -> str:
    for filler in _FILLER_WORDS:
        pattern = re.compile(
            rf"(?:(?<=^)|(?<=[\s{_PUNCTUATION}])){re.escape(filler)}"
            rf"(?=$|[\s{_PUNCTUATION}])(?:[ \t]*[\uff0c,])?"
        )
        if pattern.search(text):
            transformations.append(f"removed filler: {filler}")
            text = pattern.sub("", text)
    return text


def _normalize_whitespace(text: str) -> str:
    text = re.sub(r"[ \t\r\n]+", " ", text).strip()
    text = re.sub(r"\s+([\uff0c\u3002\uff01\uff1f\uff1b\u3001,!?;])", r"\1", text)
    text = re.sub(r"([\uff0c\u3002\uff01\uff1f\uff1b\u3001,!?;])\s+", r"\1", text)
    text = re.sub(r"([\uff0c,]){2,}", r"\1", text)
    return text


def clean_transcript(raw_text: str) -> CleanedTranscript:
    transformations: list[str] = []
    text = _normalize_whitespace(raw_text)
    text = _remove_adjacent_repeats(text, transformations)
    text = _remove_isolated_fillers(text, transformations)
    text = _normalize_whitespace(text)
    return CleanedTranscript(text=text, transformations=transformations)
