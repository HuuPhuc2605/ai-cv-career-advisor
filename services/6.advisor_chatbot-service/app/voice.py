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
# Comfortable interview pace in words per minute (Vietnamese counts each spoken word "tiếng" as a word,
# as Vietnamese speaking guides do). Speed is judged only from this measured number, never by the model.
PACE_RANGE = {'vi': (120, 170), 'en': (110, 160)}
# Tips or reasons about speed would contradict the measured pace, so the model's are dropped.
SPEED_WORDS = re.compile(r'tốc độ|nhịp độ|nói (?:quá |hơi )?(?:nhanh|chậm)|nhanh quá|chậm quá|\b(?:pace|speed|fast|slow(?:ly)?|rushed|hurried)\b',
                         re.IGNORECASE)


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
            wpm = round(len(words) * 60000 / basis)
            low, high = PACE_RANGE[language]
            metrics['wordsPerMinute'] = wpm
            metrics['pace'] = {'label': 'slow' if wpm < low else 'good' if wpm <= high else 'fast' if wpm <= high + 40 else 'too_fast',
                               'low': low, 'high': high}
    return metrics


def pace_tip(metrics: dict, language: str) -> str | None:
    """A tip about speed built from the measured words per minute, or None when the pace is fine/unknown."""
    pace, wpm = metrics.get('pace'), metrics.get('wordsPerMinute')
    if not pace or pace['label'] == 'good':
        return None
    low, high = pace['low'], pace['high']
    if language == 'en':
        return (f'You spoke at {wpm} words per minute, slower than the comfortable {low}-{high}; keep the flow going '
                'and avoid long gaps between ideas.' if pace['label'] == 'slow' else
                f'You spoke at {wpm} words per minute, faster than the comfortable {low}-{high}; slow down and pause '
                'briefly after each key point.')
    return (f'Bạn nói {wpm} từ/phút, chậm hơn mức dễ nghe {low}–{high} từ/phút; hãy nói liền mạch hơn và bớt '
            'khoảng lặng giữa các ý.' if pace['label'] == 'slow' else
            f'Bạn nói {wpm} từ/phút, nhanh hơn mức dễ nghe {low}–{high} từ/phút; hãy chậm lại và ngắt nhẹ sau '
            'mỗi ý chính.')


def _without_speed(text: str) -> str:
    """Drop the clauses that talk about speed; what remains still explains the tone."""
    sentences = []
    for sentence in re.split(r'(?<=[.;!?])\s+', text.strip()):
        clauses = re.split(r',\s*|\s+(?:và|nhưng|song|and|but)\s+', sentence.strip().rstrip('.;!?'))
        kept = [c.strip() for c in clauses if c.strip() and not SPEED_WORDS.search(c)]
        if kept:
            clause = ', '.join(kept)
            sentences.append(clause[0].upper() + clause[1:] + '.')
    return ' '.join(sentences)


TONE_REASON = {
    'vi': {'confident': 'Giọng chắc, ít ngập ngừng.', 'calm': 'Giọng đều và bình tĩnh.',
           'hesitant': 'Có ngập ngừng và từ đệm khi chuyển ý.', 'monotone': 'Giọng ít nhấn nhá ở các ý chính.'},
    'en': {'confident': 'Steady voice with few hesitations.', 'calm': 'Even, composed voice.',
           'hesitant': 'Hesitations and fillers between ideas.', 'monotone': 'Little emphasis on the key points.'},
}


def _numbers(text: str) -> set[str]:
    return set(re.findall(r'\d+(?:[.,]\d+)?', text))


def check_delivery(raw, transcript: str, metrics: dict | None = None, language: str = 'vi') -> dict | None:
    """Validated delivery analysis, or None. Unsupported parts are dropped instead of failing the answer:
    vague phrases must occur in the transcript, the rewrite may not add numbers that were never said, and
    speed is only commented on from the measured pace (the model's own speed remarks are removed)."""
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
    tips = [t.strip() for t in value['tips'] if t.strip() and not SPEED_WORDS.search(t)]
    measured = pace_tip(metrics or {}, language)
    value['tips'] = ([measured] if measured else []) + tips[:4 - (1 if measured else 0)]
    if SPEED_WORDS.search(value['tone']['reason']) or value['tone']['label'] == 'rushed':
        # The model guessed the speed: keep its label only if the measurement agrees.
        pace = (metrics or {}).get('pace')
        if value['tone']['label'] == 'rushed' and not (pace and pace['label'] in ('fast', 'too_fast')):
            value['tone']['label'] = 'hesitant' if (metrics or {}).get('fillerCount') else 'calm'
        value['tone']['reason'] = _without_speed(value['tone']['reason']) or TONE_REASON[language][value['tone']['label']]
    rewrite = (value.get('rewrite') or '').strip()
    value['rewrite'] = rewrite if rewrite and _numbers(rewrite) <= _numbers(transcript) else None
    return value if value['tips'] else None
