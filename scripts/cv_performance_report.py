"""Summarize privacy-safe request/stage_timing log records from stdin."""
import math
import re
import sys
from collections import defaultdict


DURATION = re.compile(r'\bduration_ms=([0-9]+(?:\.[0-9]+)?)')
ROUTE = re.compile(r'\brequest_timing(?: service=([^ ]+))? route=([^ ]+) method=([^ ]+) status=([^ ]+)')
STAGE = re.compile(r'\bstage_timing(?: service=([^ ]+))?(?: workflow_id=([^ ]+))? (?:job_id=([^ ]+) )?(?:attempt=([^ ]+) )?stage=([^ ]+)')
FLOW = re.compile(r'\bflow_timing(?: service=([^ ]+))? workflow_id=([^ ]+) stage=([^ ]+) start_ms=(\d+) end_ms=(\d+)')
RESULT = re.compile(r'\bworkflow_result(?: service=([^ ]+))? workflow_id=([^ ]+) outcome=([^ ]+)')


def percentile(values, fraction):
    values = sorted(values)
    return values[max(0, math.ceil(fraction * len(values)) - 1)]


def main():
    groups = defaultdict(list)
    spans = defaultdict(list)
    outcomes = {}
    for line in sys.stdin:
        line = line.strip()
        flow = FLOW.search(line)
        result = RESULT.search(line)
        if flow:
            _, workflow_id, stage_name, start_ms, end_ms = flow.groups()
            spans[workflow_id].append((int(start_ms), int(end_ms), stage_name))
        if result:
            outcomes[result.group(2)] = result.group(3)
        duration = DURATION.search(line)
        if not duration:
            continue
        route = ROUTE.search(line)
        stage = STAGE.search(line)
        if route:
            service = route.group(1) or 'unknown'
            key = f'route service={service} {route.group(3)} {route.group(2)} status={route.group(4)}'
        elif stage:
            key = f'stage service={stage.group(1) or "unknown"} {stage.group(5)}'
        else:
            continue
        groups[key].append(float(duration.group(1)))
    if not groups and not spans:
        print('No timing records found. Collect service logs after deploying instrumentation.')
        return 1
    if groups:
        print(f'{"metric":58} {"n":>6} {"p50 ms":>10} {"p95 ms":>10}')
        for key, values in sorted(groups.items()):
            print(f'{key:58} {len(values):6d} {percentile(values, .50):10.2f} {percentile(values, .95):10.2f}')
    totals=[]
    for workflow_id, values in spans.items():
        if outcomes.get(workflow_id) != 'success' or not values:
            continue
        start=min(value[0] for value in values)
        end=max(value[1] for value in values)
        totals.append((workflow_id,end-start))
    if totals:
        durations=[value[1] for value in totals]
        print(f'end-to-end successful workflows={len(durations)} p50={percentile(durations,.50):.0f}ms p95={percentile(durations,.95):.0f}ms over_30s={sum(x>30000 for x in durations)}')
    else:
        print('end-to-end: no successful workflow_result samples with a complete workflow_id')
    stage_totals = defaultdict(list)
    for workflow_id, values in spans.items():
        if outcomes.get(workflow_id) != 'success':
            continue
        for start, end, stage_name in values:
            stage_totals[stage_name].append(end - start)
    if stage_totals:
        print('critical-path stages:')
        for stage_name, values in sorted(stage_totals.items(), key=lambda item: max(item[1]), reverse=True):
            print(f'  {stage_name}: n={len(values)} p50={percentile(values,.50):.0f}ms p95={percentile(values,.95):.0f}ms')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
