"""Read-only job diagnostics. Never print document data, owners, secrets or URLs."""
from pathlib import Path
import json
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.supabase import get_supabase, SupabaseError


def main():
    client = get_supabase()
    print(json.dumps({"rpcHealth": client.rpc("health", {})}))
    jobs = client.rows("parser_jobs", select="id,task_id,state,failures,attempt,created_at,lease_until",
                       order="created_at.desc", limit="20")
    for job in jobs:
        workflows = client.rows("workflows", select="current_state,retry_count,started_at,last_error_code",
                                 id="eq." + job["task_id"], limit="1")
        job["workflow"] = workflows[0] if workflows else None
        print(json.dumps(job))
    history = client.rows("workflow_histories", select="task_id,from_state,to_state,error_code,created_at",
                          order="created_at.desc", limit="12")
    print(json.dumps({"recentTransitions": history}))


if __name__ == "__main__":
    try:
        main()
    except SupabaseError as exc:
        print(json.dumps({"status": exc.status, "code": exc.code}))
        sys.exit(1)
