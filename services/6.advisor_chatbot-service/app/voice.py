"""Delivery analysis of a recorded interview answer (voice wave 3).

Objective numbers come from two places: the browser measures timing (duration, speaking time, pauses)
while recording, and the server counts words, filler words and repetitions in the transcript. Gemini
listens to the same audio and judges tone, clarity, fluency and structure; its output is validated
here so that it can only quote what was said and never invent numbers.
"""
import re
import unicodedata
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

# Filler words and phrases, matched on whole tokens. Common words that are fillers only sometimes
# ("thì", "là", "kiểu", "like") are left out on purpose: the count must not punish normal speech.
FILLERS = {
    # Vietnamese speakers also say the English hesitation sounds.
    'vi': ['ờ', 'ơ', 'ờm', 'ừm', 'ưm', 'ừ', 'à', 'ừ thì', 'thì là', 'kiểu như', 'nói chung là', 'đại loại là', 'đại khái là',
           'uh', 'um', 'uhm', 'erm', 'hmm'],
    'en': ['uh', 'um', 'uhm', 'erm', 'er', 'hmm', 'you know', 'i mean', 'sort of', 'kind of', 'basically'],
}
MAX_DURATION_MS = 130_000


class BrowserMetrics(BaseModel):
    """Timing measured by the browser while recording; bounded, and never trusted beyond display."""
    model_config = ConfigDict(extra='forbid')
    durationMs: int = Field(ge=0, le=MAX_DURATION_MS)
    speakingMs: int = Field(ge=0, le=MAX_DURATION_MS)
    pauses: int = Field(ge=0, le=500)
    longestPauseMs: int = Field(ge=0, le=MAX_DURATION_MS)


class Tone(BaseModel):
    model_config = ConfigDict(extra='forbid')
    label: Literal['confident', 'calm', 'hesitant', 'rushed', 'monotone']
    reason: str = Field(min_length=1, max_length=300)


class Structure(BaseModel):
    model_config = ConfigDict(extra='forbid')
    label: Literal['direct', 'star', 'rambling', 'unclear']
    note: str = Field(min_length=1, max_length=300)


class Delivery(BaseModel):
    """What Gemini hears in the recording, separate from the technical score of the answer."""
    model_config = ConfigDict(extra='forbid')
    tone: Tone
    clarity: int = Field(ge=1, le=5)
    fluency: int = Field(ge=1, le=5)
    structure: Structure
    vaguePhrases: list[str] = Field(default_factory=list, max_length=5)
    tips: list[str] = Field(min_length=1, max_length=4)
    rewrite: str | None = Field(None, max_length=1200)


class Transcription(BaseModel):
    model_config = ConfigDict(extra='forbid')
    text: str
    delivery: Delivery | None = None


def tokens(text: str) -> list[str]:
    return re.findall(r'\w+', unicodedata.normalize('NFC', text).lower())


def filler_counts(words: list[str], language: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for phrase in FILLERS[language]:
        parts = phrase.split()
        n = sum(1 for i in range(len(words) - len(parts) + 1) if words[i:i + len(parts)] == parts)
        if n:
            counts[phrase] = n
    return counts


def answer_metrics(text: str, language: str, browser: BrowserMetrics | None) -> dict:
    """Numbers shown under a voice answer. Words are Vietnamese syllables or English words."""
    words = tokens(text)
    fillers = filler_counts(words, language)
    filler_words = {w for phrase in FILLERS[language] for w in phrase.split()}
    repeats = sum(1 for a, b in zip(words, words[1:]) if a == b and a not in filler_words)
    metrics: dict = {'wordCount': len(words), 'fillerCount': sum(fillers.values()),
                     'fillers': dict(sorted(fillers.items(), key=lambda kv: -kv[1])[:5]), 'repeatCount': repeats}
    if browser is not None:
        duration = browser.durationMs
        speaking = min(browser.speakingMs, duration)
        metrics.update(durationSeconds=round(duration / 1000, 1), speakingSeconds=round(speaking / 1000, 1),
                       pauseCount=browser.pauses, longestPauseSeconds=round(min(browser.longestPauseMs, duration) / 1000, 1))
        # Speaking time below 3 s is too short (or mis-measured) for a meaningful rate.
        basis = speaking if speaking >= 3000 else duration
        if basis >= 3000 and words:
            metrics['wordsPerMinute'] = round(len(words) * 60000 / basis)
    return metrics


def _numbers(text: str) -> set[str]:
    return set(re.findall(r'\d+(?:[.,]\d+)?', text))


def check_delivery(raw, transcript: str) -> dict | None:
    """Validated delivery analysis, or None. Unsupported parts are dropped instead of failing the answer:
    vague phrases must occur in the transcript, and the rewrite may not add numbers that were never said."""
    if raw is None:
        return None
    try:
        delivery = Delivery.model_validate(raw)
    except ValidationError:
        return None
    said = unicodedata.normalize('NFC', transcript).lower()
    value = delivery.model_dump()
    value['vaguePhrases'] = [p.strip() for p in value['vaguePhrases']
                             if p.strip() and unicodedata.normalize('NFC', p.strip()).lower() in said]
    value['tips'] = [t.strip() for t in value['tips'] if t.strip()][:4]
    rewrite = (value.get('rewrite') or '').strip()
    value['rewrite'] = rewrite if rewrite and _numbers(rewrite) <= _numbers(transcript) else None
    return value if value['tips'] else None
