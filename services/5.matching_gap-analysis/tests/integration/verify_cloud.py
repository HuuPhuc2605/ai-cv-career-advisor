"""Opt-in synthetic cloud matching smoke; creates and cleans only owned test IDs.

Uses real Supabase Auth/JWKS, S3 metadata/files, Workflow API, Matcher API/broker.
Structured extraction is a confirmed upstream fixture: no Gemini call, no real CV.
"""
import hashlib
import io
import os
import json
from pathlib import Path
import secrets
import sys
import time
import uuid
from datetime import datetime, timezone
import boto3
import httpx
from dotenv import dotenv_values
from docx import Document as Docx

ROOT=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from cvision_runtime.backend import Backend, PersistenceError


def main():
    run=uuid.uuid4().hex
    config=dotenv_values(ROOT/'services/5.matching_gap-analysis/.env')
    parser=dotenv_values(ROOT/'services/4.document_parser-service/.env')
    url=config['SUPABASE_URL'].rstrip('/')
    secret=config['SUPABASE_SECRET_KEY']
    backend=Backend(url,secret)
    client=httpx.Client(timeout=20)
    for _ in range(90):
        try:
            probe=client.get('http://127.0.0.1:8002/internal/workflows/matches')
            if probe.status_code in (401,403,405):
                break
        except httpx.HTTPError:
            pass
        time.sleep(1)
    else:
        raise RuntimeError('Workflow API not started')
    auth_headers={'apikey':secret}
    if secret.startswith('eyJ'):
        auth_headers['Authorization']='Bearer '+secret
    owners=[]; objects=[]; cvs=[]; revisions=[]; tasks=[]; reference='smoke_ref_'+run
    bucket=parser['S3_BUCKET']
    s3=boto3.client('s3',aws_access_key_id=parser['S3_ACCESS_KEY'],
        aws_secret_access_key=parser['S3_SECRET_KEY'],region_name=parser.get('S3_REGION','us-east-1'))
    def create_identity(index):
        email=f'matcher-smoke-{run}-{index}@example.invalid'
        password=secrets.token_urlsafe(24)
        reply=client.post(url+'/auth/v1/admin/users',headers=auth_headers,
                          json={'email':email,'password':password,'email_confirm':True})
        reply.raise_for_status(); owner=reply.json()['id'];owners.append(owner)
        reply=client.post(url+'/auth/v1/token?grant_type=password',headers={'apikey':config['SUPABASE_PUBLISHABLE_KEY']},
                          json={'email':email,'password':password})
        reply.raise_for_status()
        return owner,reply.json()['access_token']
    try:
        owner,token=create_identity(1)
        _,other_token=create_identity(2)
        headers={'Authorization':'Bearer '+token}
        docs=[]
        for kind,text in [('cv','Built Python services and React projects.'),('jd','Python\nReact')]:
            document=Docx();document.add_paragraph(text);stream=io.BytesIO();document.save(stream);content=stream.getvalue()
            identity=uuid.uuid4().hex;cv_id='cv_'+identity
            key=f'cv/{owner}/matcher-smoke-{run}/{kind}.docx'
            s3.put_object(Bucket=bucket,Key=key,Body=content,
                ContentType='application/vnd.openxmlformats-officedocument.wordprocessingml.document')
            objects.append(key)
            registered=backend.rpc('parser_register_document',p_cv_id=cv_id,p_user_id=owner,
                p_file_url=f's3://{bucket}/{key}',p_file_type='DOCX',
                p_file_hash=hashlib.sha256(content).hexdigest(),p_document_type=kind)
            cvs.append(registered['id'])
            data={'documentType':kind,'skills':['Python','React'],'education':[],'experience':[],'projects':[],
                  'sourceSegments':[{'sourceId':kind+'-source','text':text}],
                  'requirements':[{'description':r,'evidence':[{'sourceId':'jd-source','quote':r}]} for r in ['Python','React']] if kind=='jd' else []}
            revision=identity
            # Explicit upstream fixture. This bypasses extraction only, not Matcher owner/JWT/lease checks.
            backend.request('POST','parser_revisions',{'id':revision,'cv_id':registered['id'],'user_id':owner,
                'parent_id':hashlib.sha256(('synthetic_source_'+identity).encode()).hexdigest()[:32],
                'data':data,'confirmed':True,'created_at':datetime.now(timezone.utc).isoformat()})
            revisions.append(revision);docs.append(data)
        backend.request('POST','matcher_catalog_versions',{'id':reference,'career_id':'smoke_career_'+run,
            'title':'[SYNTHETIC TEST] Backend','version':1,'language':'en','source_kind':'catalog',
            'source_uri':'fixture://matcher-smoke/'+run,'collected_at':datetime.now(timezone.utc).isoformat(),
            'review_status':'approved','reviewed_by':'synthetic-smoke-reviewer',
            'reviewed_at':datetime.now(timezone.utc).isoformat(),'data':docs[1]})
        report=[]
        for mode in ['specific_jd','career_reference']:
            body={'requestId':str(uuid.uuid4()),'cvRevisionId':revisions[0]}
            body['jdRevisionId' if mode=='specific_jd' else 'referenceId']=revisions[1] if mode=='specific_jd' else os.environ.get('MATCHER_SMOKE_REFERENCE', reference)
            started=time.perf_counter()
            reply=client.post('http://127.0.0.1:8002/internal/workflows/matches',headers=headers,json=body)
            if reply.status_code!=201:
                raise RuntimeError(f'Workflow create HTTP{reply.status_code}')
            task=reply.json()['data']['taskId'];tasks.append(task)
            replay=client.post('http://127.0.0.1:8002/internal/workflows/matches',headers=headers,json=body)
            assert replay.status_code==201 and replay.json()['data']['taskId']==task
            for _ in range(90):
                reply=client.get('http://127.0.0.1:8005/matches/'+task,headers=headers)
                assert reply.status_code==200
                result=reply.json()
                if result['state'] in ['COMPLETED','FAILED']:
                    break
                time.sleep(.5)
            assert result['state']=='COMPLETED',result.get('errorCode')
            print('Cloud Matcher result PASS',mode,flush=True)
            assert result['mode']==mode
            if mode == 'career_reference' and os.environ.get('MATCHER_SMOKE_REFERENCE'):
                catalog=backend.rows('matcher_catalog_versions',id='eq.'+os.environ['MATCHER_SMOKE_REFERENCE'],select='data')[0]['data']
                assert len(result['result']['requirements']) == len(catalog['requirements'])
                print('Real ESCO criteria scored:', len(result['result']['requirements']), flush=True)
            else:
                assert all(r['outcome']=='met' for r in result['result']['requirements'])
            assert client.get('http://127.0.0.1:8005/matches/'+task).status_code==401
            assert client.get('http://127.0.0.1:8005/matches/'+task,
                headers={'Authorization':'Bearer '+other_token}).status_code==404
            for poll in range(30):
                workflow=backend.rows('workflows',id='eq.'+task,select='current_state,retry_count')
                outbox=backend.rows('matcher_jd_outbox',task_id='eq.'+task,select='published_at')
                if poll in (0,10,20):
                    print('Cloud delivery',mode,'state',workflow[0]['current_state'],
                          'outboxRows',len(outbox),'published',bool(outbox and outbox[0]['published_at']),flush=True)
                if workflow[0]['current_state']=='COMPLETED' and outbox[0]['published_at']:
                    break
                time.sleep(.5)
            assert workflow[0]['current_state']=='COMPLETED',workflow[0]['current_state']
            assert workflow[0]['retry_count']==0 and len(outbox)==1 and outbox[0]['published_at']
            history=backend.rows('workflow_histories',task_id='eq.'+task,select='event,to_state')
            assert any(h['event']=='MATCH_SUCCESS' for h in history)
            assert any(h['event']=='GAP_SUCCESS' for h in history)
            report.append({'mode':mode,'seconds':round(time.perf_counter()-started,3),
                'workflow':'COMPLETED','ownerIsolation':'PASS','jwt':'PASS','outbox':'CONFIRMED'})
            print('CLOUD PASS',json.dumps(report[-1]),flush=True)
        path=ROOT/'.local/matcher/cloud-verification.json'
        path.write_text(json.dumps({'date':'2026-10-14','cases':report,
            'scope':'Synthetic confirmed extraction fixture; no Gemini/real CV/frontend',
            'cleanup':'see final script output'},indent=2),encoding='utf-8')
    except PersistenceError as error:
        print('Cloud persistence failure HTTP',error.status,'code',error.code,flush=True)
        raise
    finally:
        # Every filter is an exact UUID-derived test ID captured from this run.
        cleanup_errors=[]
        for task in tasks:
            try:
                for table in ['workflow_histories','workflow_retries','workflow_outbox','matcher_jd_outbox','matcher_jd_runs','workflow_jd_inputs']:
                    backend.request('DELETE',table,params={'task_id':'eq.'+task})
                jobs=backend.rows('parser_jobs',task_id='eq.'+task,select='id')
                for job in jobs:
                    backend.request('DELETE','parser_outbox',params={'job_id':'eq.'+job['id']})
                backend.request('DELETE','parser_jobs',params={'task_id':'eq.'+task})
                backend.request('DELETE','notifications',params={'task_id':'eq.'+task})
                backend.request('DELETE','workflows',params={'id':'eq.'+task})
            except Exception: cleanup_errors.append('workflow')
        for revision in revisions:
            try: backend.request('DELETE','parser_revisions',params={'id':'eq.'+revision})
            except Exception: cleanup_errors.append('revision')
        for cv_id in cvs:
            try: backend.request('DELETE','cvs',params={'id':'eq.'+cv_id})
            except Exception: cleanup_errors.append('document')
        try: backend.request('DELETE','matcher_catalog_versions',params={'id':'eq.'+reference})
        except Exception: cleanup_errors.append('catalog')
        for key in objects:
            try: s3.delete_object(Bucket=bucket,Key=key)
            except Exception: cleanup_errors.append('object')
        for owner in owners:
            try:
                reply=client.delete(url+'/auth/v1/admin/users/'+owner,headers=auth_headers)
                reply.raise_for_status()
            except Exception: cleanup_errors.append('auth')
        backend.http.close();client.close()
        print('Synthetic cloud cleanup', 'PASS' if not cleanup_errors else cleanup_errors,flush=True)
        report_path=ROOT/'.local/matcher/cloud-verification.json'
        if report_path.exists():
            saved=json.loads(report_path.read_text(encoding='utf-8'))
            saved['cleanup']='PASS' if not cleanup_errors else 'PENDING'
            report_path.write_text(json.dumps(saved,indent=2),encoding='utf-8')
        if cleanup_errors:
            (ROOT/'.local/matcher/cloud-cleanup-pending.json').write_text(json.dumps({
                'owners':owners,'tasks':tasks,'cvs':cvs,'revisions':revisions,'reference':reference,
                'objectKeys':objects,'bucket':bucket,'errors':cleanup_errors}),encoding='utf-8')


if __name__=='__main__':
    main()
