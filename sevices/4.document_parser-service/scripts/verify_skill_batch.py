"""Read-only capability probe; does not apply migrations or print catalog data."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.supabase import get_supabase, SupabaseError


if __name__ == "__main__":
    try:
        result = get_supabase().request("POST", "rpc/parser_skills_lookup", {"p_names": ["python", "sql"]})
        print("batchRPC=AVAILABLE" if isinstance(result, dict) else "batchRPC=INVALID")
    except SupabaseError as exc:
        print(f"batchRPC=UNAVAILABLE status={exc.status} code={exc.code}")
        sys.exit(1)
