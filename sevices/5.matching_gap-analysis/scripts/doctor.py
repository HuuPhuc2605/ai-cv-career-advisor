"""Read-only startup preflight; prints status, never credentials/provider bodies."""
import asyncio
import json
from pathlib import Path
import sys
import aio_pika

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.core.runtime_config import RuntimeSettings
from app.services.e5_encoder import MODEL_REVISION
from cvision_runtime.backend import Backend, PersistenceError


async def main():
    settings=RuntimeSettings()
    result={}
    manifest=Path(settings.model_path)/'cvision-manifest.json'
    try:
        data=json.loads(manifest.read_text(encoding='utf-8'))
        result['modelArtifact']='PASS' if data['revision']==MODEL_REVISION else 'FAIL'
    except (OSError,ValueError,KeyError):
        result['modelArtifact']='MISSING'
    store=Backend(settings.supabase_url,settings.supabase_secret_key)
    try:
        health=store.rpc('matcher_jd_health')
        result['database']='PASS' if health.get('contractVersion')==2 else 'MIGRATION_REQUIRED'
    except PersistenceError as error:
        result['database']='BLOCKED'
        result['databaseHttpStatus']=error.status
        result['databaseCode']=error.code
    finally:
        store.http.close()
    connection=None
    try:
        connection=await aio_pika.connect(settings.rabbitmq_url,timeout=15)
        result['broker']='PASS'
    except Exception as error:
        result['broker']='BLOCKED'
        result['brokerErrorType']=type(error).__name__
    finally:
        if connection:
            await connection.close()
    print(json.dumps(result,indent=2))
    return 0 if all(result.get(k)=='PASS' for k in ['modelArtifact','database','broker']) else 1


if __name__=='__main__':
    raise SystemExit(asyncio.run(main()))
