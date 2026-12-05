-- Run manually as DBA in Supabase SQL Editor AFTER migrations; replace the UUID below.
-- No credentials, email, or public bootstrap endpoint. This script is deliberately one-shot.
BEGIN;
DO $$
DECLARE target uuid := '4020b899-c2e5-4edd-852e-036f8496d56b';
BEGIN
 PERFORM pg_advisory_xact_lock(190219,1);
 IF EXISTS(SELECT 1 FROM public.user_access_controls WHERE role='admin') THEN
  RAISE EXCEPTION 'An Admin already exists; use the authenticated Admin UI'; END IF;
 IF NOT EXISTS(SELECT 1 FROM auth.users WHERE id=target AND email_confirmed_at IS NOT NULL AND NOT coalesce(is_anonymous,false)) THEN
  RAISE EXCEPTION 'Replace target with the UUID of a verified, non-anonymous account'; END IF;
 INSERT INTO public.user_access_controls(user_id,role,blocked) VALUES(target,'admin',false)
 ON CONFLICT(user_id) DO UPDATE SET role='admin',blocked=false,version=public.user_access_controls.version+1,updated_at=now();
 INSERT INTO public.user_admin_audit(actor_id,action,target_id,changes)
 VALUES(target,'account.bootstrap',target::text,'{"role":"admin","blocked":false}');
END $$;
COMMIT;
