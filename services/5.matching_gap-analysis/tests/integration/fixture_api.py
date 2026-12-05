"""Local-only signed synthetic identity, with real DB/broker/model components.

Never expose this fixture service publicly or route production users to it.
Production uses app.jd_main with Supabase JWKS and its own approved migration.
"""
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import uuid
import subprocess
from fastapi import Header, HTTPException
import jwt
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from verify_v2 import ROOT, Backend, LocalTransport, setup_database, document
from app.jd_main import create_app
from app.services.e5_encoder import E5Encoder
from app.services.jd_matcher import JdMatcher
from app.services.job_processor import JobProcessor
from app.core.runtime_config import RuntimeSettings
from app.runtime import MatcherRuntime

FIXTURE_DIR=Path(os.getenv('CVISION_FIXTURE_DIR',str(ROOT/".local/matcher/fixture")))


def prepare():
    FIXTURE_DIR.mkdir(parents=True,exist_ok=True)
    psql=setup_database()
    identity=uuid.uuid4().hex
    owner="fixture_"+identity
    cv=document('cv','Built Python API services and React projects.',['Python','React'])
    jd=document('jd','Python\nReact',['Python','React'],['Python','React'])
    def literal(value):
        return "'"+value.replace("'","''")+"'"
    sql=(f"INSERT INTO cvs(id,user_id) VALUES('cv_{identity}','{owner}'),('jd_{identity}','{owner}');"
        f"INSERT INTO parser_revisions VALUES('cvr_{identity}','cv_{identity}','{owner}',NULL,true,{literal(json.dumps(cv))}::jsonb),"
        f"('jdr_{identity}','jd_{identity}','{owner}',NULL,true,{literal(json.dumps(jd))}::jsonb);")
    subprocess.run(psql,input=sql,text=True,capture_output=True,check=True)
    store=Backend('https://matcher-test.invalid','sb_secret_fixture',transport=LocalTransport())
    store.rpc('workflow_jd_create',p_task_id='task_fixture_'+identity,p_user_id=owner,
              p_cv_revision_id='cvr_'+identity,p_jd_revision_id='jdr_'+identity)
    store.http.close()
    key=ec.generate_private_key(ec.SECP256R1())
    public=key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo)
    (FIXTURE_DIR/'public.pem').write_bytes(public)
    token=jwt.encode({'sub':owner,'exp':datetime.now(timezone.utc)+timedelta(hours=8),
        'iss':'https://matcher-test.invalid/auth/v1','aud':'authenticated'},key,algorithm='ES256')
    (FIXTURE_DIR/'token.txt').write_text(token,encoding='utf-8')
    (FIXTURE_DIR/'request.json').write_text(json.dumps({'taskId':'task_fixture_'+identity,
        'baseUrl':'http://127.0.0.1:18005','notice':'Synthetic fixture only; not cloud E2E'}),encoding='utf-8')
    print('Fixture prepared; request.json/token.txt are in .local/matcher/fixture (synthetic credentials only).')


def identity(authorization: str | None = Header(default=None)) -> str:
    if not authorization or not authorization.startswith('Bearer '):
        raise HTTPException(401,'Synthetic fixture token required')
    try:
        return jwt.decode(authorization[7:],(FIXTURE_DIR/'public.pem').read_bytes(),algorithms=['ES256'],
            issuer='https://matcher-test.invalid/auth/v1',audience='authenticated',
            options={'require':['sub','exp','iss','aud']})['sub']
    except (jwt.PyJWTError,OSError):
        raise HTTPException(401,'Invalid fixture token') from None


def runtime():
    settings=RuntimeSettings(_env_file=None,supabase_url='https://matcher-test.invalid',
        supabase_secret_key='sb_secret_fixture',
        rabbitmq_url=os.getenv('CVISION_FIXTURE_AMQP_URL','amqp://guest:guest@127.0.0.1:5675/%2F'),
        model_path=os.getenv('MODEL_PATH',str(ROOT/'.local/models/multilingual-e5-small')))
    store=Backend(settings.supabase_url,settings.supabase_secret_key,transport=LocalTransport())
    encoder=E5Encoder(settings.model_path)
    return MatcherRuntime(settings,store,JobProcessor(store,JdMatcher(encoder)),encoder)


app=create_app(runtime,identity=identity)


if __name__=='__main__':
    prepare()
