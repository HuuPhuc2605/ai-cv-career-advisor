const { loadEnv } = require('../src/config/env');
async function main() {
  const config = loadEnv();
  let ready = true;
  async function read(path, key = false) {
    const response = await fetch(`${config.supabaseUrl}${path}`, { headers: key ? { apikey: config.publishableKey } : {}, signal: AbortSignal.timeout(config.timeoutMs) });
    let data; try { data = await response.json(); } catch { data = {}; }
    return { status: response.status, data };
  }
  const jwks = await read('/auth/v1/.well-known/jwks.json');
  const supported = jwks.status === 200 && jwks.data.keys?.some((key) => ['ES256', 'RS256'].includes(key.alg));
  console.log(supported ? 'OK: JWKS ES256/RS256.' : 'MISSING: Configure asymmetric JWT signing keys.');
  ready &&= Boolean(supported);
  const settings = await read('/auth/v1/settings', true);
  if (settings.status !== 200) { console.log('MISSING: Check Supabase URL/publishable key.'); ready = false; }
  else {
    console.log('OK: Supabase Auth endpoint reachable.');
    if (settings.data.mailer_autoconfirm === true) { console.log('MISSING: Enable Confirm email in Supabase Auth.'); ready = false; }
    if (settings.data.external?.email === false) { console.log('MISSING: Enable email/password sign-in.'); ready = false; }
  }
  for (const name of ['profiles', 'training_consents']) {
    const response = await read(`/rest/v1/${name}?select=*&limit=0`, true);
    if (response.status === 404) { console.log(`MISSING: ${name}. Run supabase/migrations/202610020001_profiles_consents.sql in SQL Editor.`); ready = false; }
    else if (response.status === 401 || response.status === 403) { console.log(`OK: ${name} blocks anonymous access (authenticated RLS still needs verification).`); }
    else { console.log(`CHECK: ${name} status ${response.status}. Review schema/grants.`); ready = false; }
  }
  console.log('MANUAL: Confirm signup/Reset password templates must contain {{ .Token }}; configure SMTP and test delivery.');
  process.exitCode = ready ? 0 : 1;
}
main().catch(() => { console.error('Unable to check Supabase. Check .env and network; no secrets printed.'); process.exitCode = 1; });
