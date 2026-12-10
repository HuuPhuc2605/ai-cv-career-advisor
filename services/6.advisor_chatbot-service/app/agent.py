"""Bounded tool loop for advisor agent sessions.

The model may call read-only tools (see app.agent_tools) for at most MAX_STEPS rounds, then the
normal advice generation runs with the sources those tools returned. Citations are validated by
the same validate_reply contract as every other chat turn.
"""
import asyncio
import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor

from app.agent_tools import DECLARATIONS, AgentTools, available
from app.pipeline import OVERLOAD_BACKOFF_SECONDS, ProviderResponseError

logger = logging.getLogger('advisor.agent')

MAX_STEPS = 4
MAX_CALLS_PER_STEP = 4
# Leave room for the final structured answer (12 s provider timeout) inside the turn deadline.
FINAL_RESERVE_SECONDS = 13


async def gather_sources(llm, tools: AgentTools, binding: dict, question: str, recent: list,
                         language: str, deadline: float, extra: dict | None = None) -> None:
    """Run the tool loop; collected sources and steps stay on the tools object.

    extra (e.g. the interview plan) is shown to the model so it reads what the task needs.
    """
    contents = [{'role': 'user', 'parts': [{'text': json.dumps({
        'question': question, 'fallbackLanguage': language, 'recent': recent,
        'availableSources': available(binding), **(extra or {})}, ensure_ascii=False)}]}]
    for _ in range(MAX_STEPS):
        if deadline - time.monotonic() < FINAL_RESERVE_SECONDS:
            break
        try:
            content = await _step(llm, contents, deadline)
        except ProviderResponseError as error:
            # Once some sources were read, a slow or failing extra step should not sink the turn:
            # answer with what was gathered. Without any source the failure is reported.
            if not tools.sources or error.status in (400, 401, 403, 404, 429):
                raise
            logger.warning('agent_step_stopped reason=%s status=%s', error.reason, error.status)
            break
        calls = [part['functionCall'] for part in content['parts']
                 if isinstance(part.get('functionCall'), dict)][:MAX_CALLS_PER_STEP]
        if not calls:
            break
        contents.append(content)
        def run(call):
            name = call.get('name') if isinstance(call.get('name'), str) else ''
            return name, tools.call(name, call.get('args') or {})
        with ThreadPoolExecutor(max_workers=len(calls)) as pool:
            results = await asyncio.to_thread(lambda: list(pool.map(run, calls)))
        contents.append({'role': 'user', 'parts': [
            {'functionResponse': {'name': name, 'response': result}} for name, result in results]})


async def _step(llm, contents: list, deadline: float) -> dict:
    """One tool-calling request, retried with backoff while Gemini reports overload (5xx)."""
    for pause in (*OVERLOAD_BACKOFF_SECONDS, None):
        try:
            return await asyncio.to_thread(llm.generate_step, contents, DECLARATIONS)
        except ProviderResponseError as error:
            if pause is None or error.status not in (500, 502, 503, 504)                     or deadline - time.monotonic() - pause < FINAL_RESERVE_SECONDS:
                raise
            await asyncio.sleep(pause)


def final_payload(tools: AgentTools, question: str, recent: list, language: str, binding: dict) -> dict:
    return {'language': 'auto', 'fallbackLanguage': language, 'question': question, 'recent': recent,
            'availableSources': available(binding),
            'toolSteps': [{k: step[k] for k in ('tool', 'source', 'ok')} for step in tools.steps],
            'context': {'sources': tools.sources, 'truncated': any(not step['ok'] for step in tools.steps)}}


def prune_citations(value, sources: dict):
    """Drop citation keys the agent did not read this turn from advice/question blocks.

    The model sometimes repeats keys seen in earlier replies or invents a neighbouring key. Advice and
    questions need no source, so an unknown key there is removed instead of failing the whole turn;
    factual blocks keep strict validation (a missing source still rejects them).
    """
    if not isinstance(value, dict) or not isinstance(value.get('blocks'), list):
        return value
    blocks = []
    for block in value['blocks']:
        if isinstance(block, dict) and block.get('kind') in ('advice', 'question') and isinstance(block.get('citations'), list):
            block = {**block, 'citations': [key for key in block['citations'] if key in sources]}
        blocks.append(block)
    return {**value, 'blocks': blocks}


def public_steps(tools: AgentTools) -> list[dict]:
    """What the UI shows: tool, alias, a short label and how many passages were read. No content."""
    return [{'tool': step['tool'], 'source': step['source'], 'ok': step['ok'], 'sources': step['sources'],
             **({'label': str(step['label'])[:160]} if step.get('label') else {})} for step in tools.steps][:MAX_STEPS * MAX_CALLS_PER_STEP]
