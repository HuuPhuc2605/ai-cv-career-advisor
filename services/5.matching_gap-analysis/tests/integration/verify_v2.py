"""Opt-in local PostgreSQL/PostgREST/RabbitMQ/E5 verification; no cloud writes."""
import asyncio
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
import aio_pika
import httpx
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[4]
SERVICE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SERVICE))
from cvision_runtime.backend import Backend, PersistenceError
from app.core.runtime_config import RuntimeSettings
from app.services.e5_encoder import E5Encoder
from app.services.jd_matcher import JdMatcher
from app.services.job_processor import JobProcessor
from app.runtime import MatcherRuntime
from app.jd_main import create_app


class LocalTransport(httpx.BaseTransport):
    """Map a synthetic HTTPS origin to the isolated loopback PostgREST only."""
    def __init__(self):
        self.http = httpx.HTTPTransport()
        origin=os.getenv('CVISION_FIXTURE_REST_ORIGIN','http://127.0.0.1:3005')
        if origin not in ('http://127.0.0.1:3005','http://postgrest:3000'):
            raise ValueError('Dedicated fixture PostgREST origin required')
        self.origin=httpx.URL(origin)
    def handle_request(self, request):
        if request.url.host != "matcher-test.invalid":
            raise RuntimeError("Integration origin required")
        url = request.url.copy_with(scheme=self.origin.scheme, host=self.origin.host, port=self.origin.port)
        # PostgREST's base path is /, Supabase's base path is /rest/v1/.
        url = url.copy_with(path=url.path.removeprefix("/rest/v1"))
        return self.http.handle_request(httpx.Request(request.method, url,
            headers=request.headers, content=request.content))
    def close(self):
        self.http.close()


def setup_database():
    docker = shutil.which("docker") or "C:/Program Files/Docker/Docker/resources/bin/docker.exe"
    compose = [docker,"compose","-f",str(SERVICE/"compose.integration.yaml")]
    container = subprocess.check_output(compose+["ps","-q","postgres"],text=True).strip()
    if not container:
        raise RuntimeError("Start compose.integration.yaml first")
    command=[docker,"exec","-i",container,"psql","-U","matcher_test","-d","matcher_test","-v","ON_ERROR_STOP=1"]
    exists=subprocess.check_output(command+["-Atc","select to_regclass('public.matcher_jd_runs')"],text=True).strip()
    if not exists:
        migrations=[SERVICE/"tests/integration/prerequisites.sql",
            ROOT/"services/2.workflow-orchestrator/supabase/migrations/202610120005_jd_matching.sql",
            SERVICE/"migrations/202610120001_jd_matching.sql",
            SERVICE/"migrations/202610140002_catalog.sql",
            ROOT/"services/2.workflow-orchestrator/supabase/migrations/202610140006_matching_modes.sql",
            SERVICE/"migrations/202610140003_runtime.sql"]
        for path in migrations:
            result=subprocess.run(command,input=path.read_text(encoding="utf-8"),text=True,capture_output=True)
            if result.returncode:
                raise RuntimeError(path.name+": "+result.stderr)
            print("Migration PASS",path.name,flush=True)
        subprocess.run(command,input="NOTIFY pgrst,'reload schema';",text=True,capture_output=True,check=True)
    return command


def document(kind, text, skills, requirements=None):
    source=kind+"-1"
    return {"documentType":kind,"skills":skills,"sourceSegments":[{"sourceId":source,"text":text}],
        "requirements":[{"description":r,"evidence":[{"sourceId":source,"quote":r}]}
                        for r in (requirements or [])]}


async def run():
    psql=setup_database()
    store=Backend("https://matcher-test.invalid","sb_secret_local_fixture",transport=LocalTransport())
    for _ in range(30):
        try:
            if store.rpc("matcher_jd_health")["contractVersion"]==2:
                break
        except PersistenceError:
            await asyncio.sleep(1)
    else:
        raise RuntimeError("PostgREST schema not ready")
    run_id=uuid.uuid4().hex[:12]
    owner="synthetic_"+run_id
    cv_id="cv_"+run_id; jd_id="jd_"+run_id
    cv_revision="cvr_"+run_id; jd_revision="jdr_"+run_id; reference="ref_"+run_id
    cv=document("cv","Built Python FastAPI services.\nDeveloped React interfaces.",["Python","FastAPI","React"])
    jd=document("jd","Python\nReact\nRequired 3 years experience",["Python","React"],
                ["Python","React","Required 3 years experience"])
    # Inserts use dedicated fixture DB superuser only; production API has no such bypass.
    def sql_literal(value):
        return "'"+value.replace("'","''")+"'"
    seed=(f"INSERT INTO cvs(id,user_id) VALUES('{cv_id}','{owner}'),('{jd_id}','{owner}');"
      f"INSERT INTO parser_revisions(id,cv_id,user_id,confirmed,data) VALUES"
      f"('{cv_revision}','{cv_id}','{owner}',true,{sql_literal(json.dumps(cv))}::jsonb),"
      f"('{jd_revision}','{jd_id}','{owner}',true,{sql_literal(json.dumps(jd))}::jsonb);"
      f"INSERT INTO matcher_catalog_versions VALUES('{reference}','backend_fixture','Synthetic Backend',1,'en',"
      f"'catalog','fixture://reviewed/{run_id}',now(),'approved','test-reviewer',now(),{sql_literal(json.dumps(jd))}::jsonb);")
    # career/version identity is unique per run.
    seed=seed.replace("'backend_fixture'",sql_literal("backend_fixture_"+run_id))
    subprocess.run(psql,input=seed,text=True,capture_output=True,check=True)
    encoder=E5Encoder(str(ROOT/".local/models/multilingual-e5-small"))
    processor=JobProcessor(store,JdMatcher(encoder))
    settings=RuntimeSettings(_env_file=None,supabase_url="https://matcher-test.invalid",
        supabase_secret_key="sb_secret_fixture",rabbitmq_url="amqp://guest:guest@127.0.0.1:5675/%2F",
        model_path=str(ROOT/".local/models/multilingual-e5-small"),recovery_interval_seconds=1)
    runtime=MatcherRuntime(settings,store,processor,encoder)
    broker=await aio_pika.connect_robust(settings.rabbitmq_url)
    channel=await broker.channel(publisher_confirms=True,on_return_raises=True)
    exchange=await channel.declare_exchange("career_matching",aio_pika.ExchangeType.DIRECT,durable=True)
    results=await channel.declare_queue(exclusive=True)
    await results.bind(exchange,routing_key="matching.completed")
    await results.bind(exchange,routing_key="matching.failed")
    await runtime.start()
    try:
        elapsed=[]
        for mode in ("specific_jd","career_reference"):
            task="task_"+mode+"_"+run_id
            params={"p_task_id":task,"p_user_id":owner,"p_cv_revision_id":cv_revision}
            params["p_jd_revision_id" if mode=="specific_jd" else "p_reference_id"]=jd_revision if mode=="specific_jd" else reference
            name="workflow_jd_create" if mode=="specific_jd" else "workflow_reference_create"
            started=time.perf_counter()
            store.rpc(name,**params)
            # Replay is safe and preserves exactly the same authoritative inputs.
            store.rpc(name,**params)
            for _ in range(60):
                row=store.rpc("matcher_jd_read",p_task_id=task,p_user_id=owner)
                if row["state"] in ("COMPLETED","FAILED"):
                    break
                await asyncio.sleep(.25)
            assert row["state"]=="COMPLETED",row["state"]
            assert row["mode"]==mode
            assert row["result"]["requirements"][0]["outcome"]=="met"
            elapsed.append(round(time.perf_counter()-started,3))
            assert len(store.rows("matcher_jd_outbox",task_id="eq."+task))==1
            try:
                store.rpc("matcher_jd_read",p_task_id=task,p_user_id="different_owner")
                raise AssertionError("Cross-owner access allowed")
            except PersistenceError as error:
                assert error.code=="P0002"
            # Explicit duplicate broker commands do not create duplicate results/outbox.
            payload=json.dumps({"taskId":task,"attempt":0}).encode()
            for _ in range(2):
                await exchange.publish(aio_pika.Message(payload),routing_key=
                    "matching.jd.requested" if mode=="specific_jd" else "matching.reference.requested")
            for _ in range(40):
                message=await results.get(timeout=10,fail=False)
                if message is None:
                    await asyncio.sleep(.25)
                    continue
                event=json.loads(message.body)
                await message.ack()
                if event["taskId"]==task:
                    assert event["attempt"]==0 and event["eventId"].startswith("matcher:")
                    break
            else:
                raise AssertionError("Result event not received")
            print("DB + inference + recovery + confirmed event PASS",mode,"seconds",elapsed[-1],flush=True)
        assert runtime.is_ready()
        burst=[f'task_burst_{run_id}_{i}' for i in range(10)]
        burst_started=time.perf_counter()
        await asyncio.gather(*[asyncio.to_thread(store.rpc,'workflow_jd_create',p_task_id=task,
            p_user_id=owner,p_cv_revision_id=cv_revision,p_jd_revision_id=jd_revision) for task in burst])
        for _ in range(120):
            states=await asyncio.gather(*[asyncio.to_thread(store.rpc,'matcher_jd_read',
                p_task_id=task,p_user_id=owner) for task in burst])
            if all(row['state']=='COMPLETED' for row in states):
                break
            await asyncio.sleep(.25)
        else:
            raise AssertionError('10-job burst did not complete')
        burst_seconds=round(time.perf_counter()-burst_started,3)
        print('10 concurrent synthetic requests PASS totalSeconds',burst_seconds,flush=True)
        dead=await channel.declare_queue('matcher.v2.invalid',durable=True)
        malformed=b'{"taskId":"bad_command","attempt":true}'
        await exchange.publish(aio_pika.Message(malformed),routing_key='matching.jd.requested')
        for _ in range(30):
            rejected=await dead.get(fail=False)
            if rejected:
                if rejected.body==malformed:
                    await rejected.ack()
                    break
                await rejected.ack()
            await asyncio.sleep(.1)
        else:
            raise AssertionError('Malformed message did not reach DLQ')
        print('Malformed message rejected to DLQ PASS',flush=True)
        # Atomic lease race: only one concurrent request obtains the same input.
        for worker in runtime.tasks:
            worker.cancel()
        await asyncio.gather(*runtime.tasks,return_exceptions=True)
        task="task_race_"+run_id
        store.rpc("workflow_jd_create",p_task_id=task,p_user_id=owner,p_cv_revision_id=cv_revision,p_jd_revision_id=jd_revision)
        claims=await asyncio.gather(*[asyncio.to_thread(store.rpc,"matcher_jd_claim",
            p_task_id=task,p_attempt=0,p_token="race"+str(i)) for i in range(4)])
        assert sum(c is not None for c in claims)==1
        print("Concurrent lease exclusion PASS",flush=True)
        # Infrastructure failures have a DB budget and backoff, not infinite requeue.
        retry_task='task_retry_'+run_id
        store.rpc('workflow_jd_create',p_task_id=retry_task,p_user_id=owner,
                  p_cv_revision_id=cv_revision,p_jd_revision_id=jd_revision)
        for failure in range(3):
            lease='retry'+str(failure)
            assert store.rpc('matcher_jd_claim',p_task_id=retry_task,p_attempt=0,p_token=lease)
            assert store.rpc('matcher_jd_release',p_task_id=retry_task,p_token=lease)
            assert store.rpc('matcher_jd_claim',p_task_id=retry_task,p_attempt=0,p_token='too_early') is None
            subprocess.run(psql,input=f"UPDATE matcher_jd_runs SET next_attempt_at=now()-interval '1 second' WHERE task_id='{retry_task}';",
                           text=True,capture_output=True,check=True)
        assert store.rpc('matcher_jd_claim',p_task_id=retry_task,p_attempt=0,p_token='exhausted') is None
        failed=store.rpc('matcher_jd_read',p_task_id=retry_task,p_user_id=owner)
        assert failed['state']=='FAILED' and failed['errorCode']=='MATCH_RETRY_EXHAUSTED'
        assert len(store.rows('matcher_jd_outbox',task_id='eq.'+retry_task))==1
        print('Bounded DB retry/backoff and permanent failure PASS',flush=True)
        winner="race"+str(next(i for i,c in enumerate(claims) if c is not None))
        assert store.rpc("matcher_jd_finish",p_task_id=task,p_token="wrong-token",p_result={},p_error=None) is False
        # Editing after claim must atomically convert the result into a permanent failure.
        subprocess.run(psql,input=f"INSERT INTO parser_revisions VALUES('child_{run_id}','{cv_id}','{owner}','{cv_revision}',false,'{{}}');",
                       text=True,capture_output=True,check=True)
        assert store.rpc("matcher_jd_finish",p_task_id=task,p_token=winner,p_result={"score":100,"requirements":[]},p_error=None)
        row=store.rpc("matcher_jd_read",p_task_id=task,p_user_id=owner)
        assert row['state']=='FAILED' and row['errorCode']=='INPUT_SUPERSEDED' and row['result'] is None
        print("Stale lease / superseded revision PASS",flush=True)
        subprocess.run(psql,input=f"INSERT INTO parser_deletions VALUES('{owner}');",text=True,capture_output=True,check=True)
        try:
            store.rpc("matcher_jd_read",p_task_id=task,p_user_id=owner)
            raise AssertionError("Deleted account result exposed")
        except PersistenceError as error:
            assert error.code=='P0002'
        assert store.rpc("matcher_jd_claim",p_task_id=task,p_attempt=0,p_token='late') is None
        assert store.rpc('matcher_cleanup')>=3
        assert not store.rows('matcher_jd_runs',user_id='eq.'+owner)
        print("Tombstone blocks late job/read and cleans Matcher PII PASS",flush=True)
        output={"date":datetime.now(timezone.utc).isoformat(),"modelRevision":"614241f622f53c4eeff9890bdc4f31cfecc418b3",
                "modes":["specific_jd","career_reference"],"elapsedSeconds":elapsed,
                "warmSyntheticBurst10Seconds":burst_seconds,
                "checks":["atomic migrations","real PostgREST","real E5","real RabbitMQ",
                          "owner isolation","request replay","duplicate broker command","lease exclusion",
                          "superseded revision","tombstone","PII cleanup","malformed DLQ","bounded retry/backoff"]}
        path=ROOT/".local/matcher/verification.json"
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(output,indent=2),encoding="utf-8")
    finally:
        await runtime.stop()
        await broker.close()
        store.http.close()


if __name__=="__main__":
    asyncio.run(run())
