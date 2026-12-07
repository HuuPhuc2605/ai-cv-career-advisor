"""Bounded tool loop for advisor agent sessions.

The model may call read-only tools (see app.agent_tools) for at most MAX_STEPS rounds, then the
normal advice generation runs with the sources those tools returned. Citations are validated by
the same validate_reply contract as every other chat turn.
"""
import asyncio
import json
import time
from concurrent.futures import ThreadPoolExecutor

from app.agent_tools import DECLARATIONS, AgentTools, available

MAX_STEPS = 4
MAX_CALLS_PER_STEP = 4
# Leave room for the final structured answer (12 s provider timeout) inside the turn deadline.
FINAL_RESERVE_SECONDS = 13


async def gather_sources(llm, tools: AgentTools, binding: dict, question: str, recent: list,
                         language: str, deadline: float) -> None:
    """Run the tool loop; collected sources and steps stay on the tools object."""
    contents = [{'role': 'user', 'parts': [{'text': json.dumps({
        'question': question, 'fallbackLanguage': language, 'recent': recent,
        'availableSources': available(binding)}, ensure_ascii=False)}]}]
    for _ in range(MAX_STEPS):
        if deadline - time.monotonic() < FINAL_RESERVE_SECONDS:
            break
        content = await asyncio.to_thread(llm.generate_step, contents, DECLARATIONS)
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


def final_payload(tools: AgentTools, question: str, recent: list, language: str, binding: dict) -> dict:
    return {'language': 'auto', 'fallbackLanguage': language, 'question': question, 'recent': recent,
            'availableSources': available(binding),
            'toolSteps': [{k: step[k] for k in ('tool', 'source', 'ok')} for step in tools.steps],
            'context': {'sources': tools.sources, 'truncated': any(not step['ok'] for step in tools.steps)}}


def public_steps(tools: AgentTools) -> list[dict]:
    """What the UI shows: tool, alias, a short label and how many passages were read. No content."""
    return [{'tool': step['tool'], 'source': step['source'], 'ok': step['ok'], 'sources': step['sources'],
             **({'label': str(step['label'])[:160]} if step.get('label') else {})} for step in tools.steps][:MAX_STEPS * MAX_CALLS_PER_STEP]
