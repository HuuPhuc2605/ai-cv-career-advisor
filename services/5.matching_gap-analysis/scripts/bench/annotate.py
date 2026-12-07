"""Blind terminal labeling: one annotator, one JSONL file, resumable.

python scripts/bench/annotate.py --cases benchmark/data/dev.cases.json --annotator A1
Single-annotator retest (>= 7 days later, without opening the first file):
python scripts/bench/annotate.py --cases benchmark/data/dev.cases.json --annotator A1R --sample 20 --seed 2
Guideline: docs/benchmark-labeling-guideline.md
"""
import argparse
import json
import random
from datetime import datetime, timezone
from pathlib import Path

from common import configure_stdout, load_cases, read_annotations

KEYS = {'m': 'met', 'p': 'partial', 'n': 'not_evidenced'}


def default_output(cases_path: Path, annotator: str) -> Path:
    stem = cases_path.name.removesuffix('.cases.json').removesuffix('.json')
    return cases_path.parent / 'annotations' / f'{stem}.{annotator}.jsonl'


def ask_label(case, index, description, ask=input, say=print):
    """Returns a label dict, 'skip' or 'quit'."""
    say('\n' + '=' * 72)
    say(f'Case {case.id} | {case.language} | {case.domain} | requirement #{index + 1}')
    say(f'JD REQUIREMENT: {description}')
    say('-' * 72)
    for number, (line_id, _, text) in enumerate(case.lines, 1):
        say(f'{number:>3}  {text}')
    say('-' * 72)
    while True:
        key = ask('Outcome [m]et [p]artial [n]ot_evidenced | [s]kip [q]uit: ').strip().lower()
        if key in ('s', 'q'):
            return 'skip' if key == 's' else 'quit'
        if key in KEYS:
            break
    outcome, evidence, basis = KEYS[key], [], None
    while outcome != 'not_evidenced':
        raw = ask('Evidence line numbers (e.g. 2,5): ').replace(' ', '')
        try:
            numbers = sorted({int(part) for part in raw.split(',') if part})
        except ValueError:
            continue
        if numbers and all(1 <= n <= len(case.lines) for n in numbers):
            evidence = [case.lines[n - 1][0] for n in numbers]
            break
        say('Need at least one valid line number.')
    if outcome == 'met':
        basis = 'implied' if ask('Stated directly in the CV? [Y/n]: ').strip().lower() == 'n' else 'explicit'
    note = ask('Note (optional): ').strip()
    return {'outcome': outcome, 'evidence': evidence, 'basis': basis, 'note': note}


def sample_keys(cases, size: int, sample_seed: int) -> set[str]:
    """Fixed random subset (same size and seed -> same items, so a retest can resume)."""
    keys = [key for case in cases for key, _, _ in case.items()]
    if not 0 < size <= len(keys):
        raise ValueError(f'--sample must be between 1 and {len(keys)}')
    return set(random.Random(sample_seed).sample(keys, size))


def run(cases_path: Path, annotator: str, output: Path, seed: int | None, only: set[str] | None,
        ask=input, say=print, sample: int | None = None, sample_seed: int = 7) -> int:
    _, cases = load_cases(cases_path)
    done = read_annotations(output)
    subset = sample_keys(cases, sample, sample_seed) if sample else None
    queue = [(case, index, description, key) for case in cases for key, index, description in case.items()
             if (key in only if only else key not in done and (subset is None or key in subset))]
    if seed is not None:
        random.Random(seed).shuffle(queue)  # reduce order effects between annotators
    output.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    for position, (case, index, description, key) in enumerate(queue, 1):
        say(f'\n[{position}/{len(queue)}] labeled so far: {len(done) + written}')
        label = ask_label(case, index, description, ask, say)
        if label == 'quit':
            break
        if label == 'skip':
            continue
        record = {'item': key, 'annotator': annotator, 'requirement': description, **label,
                  'labeledAt': datetime.now(timezone.utc).isoformat(timespec='seconds')}
        with output.open('a', encoding='utf-8') as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + '\n')
        written += 1
    say(f'\nSaved {written} label(s) to {output}')
    return written


if __name__ == '__main__':
    configure_stdout()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--cases', type=Path, required=True)
    parser.add_argument('--annotator', required=True, help='Pseudonymous ID such as A1; no real names')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--seed', type=int, help='Shuffle order; use a different seed per annotator')
    parser.add_argument('--only', help='Comma-separated item keys (caseId:index) to re-label')
    parser.add_argument('--sample', type=int, help='Label only a fixed random subset of N items (retest)')
    parser.add_argument('--sample-seed', type=int, default=7, help='Keep fixed so the subset is stable')
    args = parser.parse_args()
    run(args.cases, args.annotator, args.output or default_output(args.cases, args.annotator),
        args.seed, set(args.only.split(',')) if args.only else None,
        sample=args.sample, sample_seed=args.sample_seed)
