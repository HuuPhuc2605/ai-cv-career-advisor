"""Mock interview mode for advisor agent sessions (wave 2).

The server, not the model, decides where the interview is: which question to ask next, whether the
current message is an answer to evaluate, and when to give the final summary. The model reads the
allowed CV/matching/GitHub sources with the same read-only tools, writes feedback and the next
question as Advice blocks, and scores the answer 1-5. Questions cite the sources they are based on.
"""
from app.pipeline import AGENT_RULES

INTERVIEW_RULES = AGENT_RULES + """
MOCK INTERVIEW MODE. You are a friendly but rigorous technical interviewer for an IT student/intern.
Follow payload.interview exactly; it tells you the step, the question number and the total:
- "ask": greet briefly (first question only) and ask question number questionNumber.
- "evaluate_and_ask": first evaluate the candidate's answer (the current question) to the previous
  question, then ask question number questionNumber.
- "evaluate_and_finish": evaluate the last answer, then give a final summary: overall strengths, what
  to practise, and 2-3 concrete next steps. Ask no new question.
Questions: read the sources with tools first. Mix (1) technology questions about skills listed in the
CV (concepts, trade-offs, when to use them), and (2) project questions about the candidate's real
repositories when GitHub sources exist: how a functional area works, why a technology (Redis,
RabbitMQ, JWT, MySQL...) was applied there, design decisions, testing, problems met. If a matching
source exists, prefer the target role's requirements and gaps. Ask ONE question at a time, never
repeat a question already in recent, vary topics, and keep each question short and specific.
Put the question in exactly one block of kind "question" placed LAST, citing the cv:/gh:/match: keys
it is based on. A skill marked "only declared/used" may be asked about as a concept, but never
claim the candidate implemented it.
Evaluation: judge correctness, depth, clarity and consistency with the evidence. Give "score" as an
integer 1-5 (1 wrong/empty, 3 acceptable, 5 excellent). Use "advice" blocks: what was good, what was
missing or wrong, and a short model answer outline. If the answer claims something the sources
contradict, say so politely. An empty, off-topic or "I don't know" answer gets score 1 with the
outline. Set "score" to null when step is "ask". Never put scores or numbers you invented into
cv_fact/match_fact blocks.
Output ONLY JSON {"score": null|1-5, "blocks":[...]}.
"""


def interview_plan(binding: dict, history_turns: list) -> dict | None:
    """Where the interview stands, from the completed turns of this session (oldest first)."""
    settings = binding.get('interview')
    if not isinstance(settings, dict):
        return None
    total = int(settings['questionCount'])
    states = [((t.get('reply') or {}).get('interview') or {}) for t in history_turns if t.get('state') == 'COMPLETED']
    states = [s for s in states if s]
    if any(s.get('final') for s in states):
        return {'step': 'finished', 'total': total}
    asked = len(states)
    if asked == 0:
        return {'step': 'ask', 'questionNumber': 1, 'total': total}
    if asked < total:
        return {'step': 'evaluate_and_ask', 'answeredQuestion': asked, 'questionNumber': asked + 1, 'total': total}
    return {'step': 'evaluate_and_finish', 'answeredQuestion': total, 'total': total}


def previous_scores(history_turns: list) -> list[int]:
    return [s['score'] for t in history_turns if t.get('state') == 'COMPLETED'
            for s in [((t.get('reply') or {}).get('interview') or {})] if isinstance(s.get('score'), int)]


def check_interview_reply(value: dict, reply: dict, plan: dict) -> dict:
    """Enforce the plan on a reply that already passed validate_reply; returns the stored interview state."""
    score = value.get('score') if isinstance(value, dict) else None
    evaluates = plan['step'] in ('evaluate_and_ask', 'evaluate_and_finish')
    if evaluates and not (isinstance(score, int) and not isinstance(score, bool) and 1 <= score <= 5):
        raise ValueError('Missing score')
    questions = [i for i, block in enumerate(reply['blocks']) if block['kind'] == 'question']
    if plan['step'] in ('ask', 'evaluate_and_ask'):
        if len(questions) != 1 or questions[0] != len(reply['blocks']) - 1:
            raise ValueError('Interview question missing')
    elif questions:
        raise ValueError('Final summary must not ask a new question')
    return {'step': plan['step'], 'total': plan['total'], 'final': plan['step'] == 'evaluate_and_finish',
            'questionNumber': plan.get('questionNumber'), 'answeredQuestion': plan.get('answeredQuestion'),
            'score': score if evaluates else None}
