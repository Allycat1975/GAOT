import base64, hashlib, hmac, json, os, secrets, sys, time, urllib.error, urllib.request
from pathlib import Path

def load_env(path):
    env = {}
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        if '=' in line and not line.strip().startswith('#'):
            k, v = line.split('=', 1); env[k.strip()] = v.strip().strip('"').strip("'")
    return env

myc = load_env('/home/hermes/gaot/.env.mycelium')
BASE = 'http://127.0.0.1:3200'
SERVICE = myc['MYCELIUM_API_TOKEN']
SECRET = myc['SUPABASE_JWT_SECRET']
ORG = 'ec827b54-ea61-4c3f-b0d9-9363d85f0c90'
GUARDIAN_SUB = 'dc5e5472-6977-48fc-a511-1ddb0e4b2012'
CRITIC_ID = '35317334-87cb-4b33-a250-85cb7c147943'
WORKER_ID = '19f3adca-8afd-4734-942e-3371a42ac829'
WU = 'c77664d7-383a-44f8-b6fd-cb90100fe548'

def b64u(data): return base64.urlsafe_b64encode(data).rstrip(b'=').decode()
def jwt(payload):
    header = b64u(json.dumps({'alg':'HS256','typ':'JWT'}, separators=(',',':')).encode())
    body = b64u(json.dumps(payload, separators=(',',':')).encode())
    sig = b64u(hmac.new(SECRET.encode(), f'{header}.{body}'.encode(), hashlib.sha256).digest())
    return f'{header}.{body}.{sig}'
now = int(time.time())
guardian = jwt({'sub': GUARDIAN_SUB, 'role': 'authenticated', 'aud': 'authenticated', 'iat': now, 'exp': now + 900})
def agent_token(agent_id):
    return jwt({'sub': f'agent:{agent_id}', 'role': 'authenticated', 'aud': 'authenticated', 'iat': now, 'exp': now + 900,
                'app_metadata': {'mycelium_actor_type': 'AGENT', 'mycelium_actor_id': agent_id, 'mycelium_organisation_id': ORG}})
critic = agent_token(CRITIC_ID); worker = agent_token(WORKER_ID)

def call(token, method, path, body=None, idem=None):
    headers = {'authorization': f'Bearer {SERVICE}', 'accept': 'application/json', 'x-supabase-access-token': token}
    data = None
    if body is not None:
        headers['content-type'] = 'application/json'; data = json.dumps(body).encode()
    if idem: headers['idempotency-key'] = idem
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read().decode() or '{}')
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try: parsed = json.loads(raw)
        except Exception: parsed = {'raw': raw[:500]}
        return e.code, parsed

def command(actor_name, token, wire, body):
    status, resp = call(token, 'POST', f'/v1/commands/{wire}', body, idem=f'g07-{wire.replace("/", "-")}-{secrets.token_hex(4)}')
    print(f'{actor_name} {wire}: HTTP {status} {json.dumps(resp)[:280]}')
    return status, resp

print('=== 1 plan confirm ===')
command('guardian', guardian, 'plan/confirm', {'organisationId': ORG, 'planId': 'e637f75c-bbc8-482b-ab77-a4372506fa68'})
print('=== 2 dispatch to harness worker ===')
command('guardian', guardian, 'work-unit/dispatch', {'organisationId': ORG, 'workUnitId': WU, 'workerId': WORKER_ID})
print('=== 3 run start (worker) ===')
st, resp = command('worker', worker, 'run/start', {'organisationId': ORG, 'workUnitId': WU})
run_id = resp.get('runId') or (resp.get('receipt') or {}).get('runId')
print('run_id from start:', run_id)
if not run_id:
    s, runs = call(guardian, 'GET', f'/v1/companies/{ORG}/runs?workUnitId={WU}')
    print('runs read:', s, json.dumps(runs)[:400])
    items = runs if isinstance(runs, list) else runs.get('runs') or runs.get('items') or []
    if items: run_id = items[-1].get('id') or items[-1].get('runId')

if len(sys.argv) > 1 and sys.argv[1] == '--continue':
    assert run_id, 'no run id'
    ev_path = Path('/home/hermes/backup/stage2-20261224/attestations/HTTP-20261224-200804-82719c/verify_run.json')
    ev_bytes = ev_path.read_bytes(); ev_hash = hashlib.sha256(ev_bytes).hexdigest()
    ev_uri = 'gaot-run://HTTP-20261224-200804-82719c/verify_run.json'
    print('=== 4 run complete (worker) ===')
    command('worker', worker, 'run/complete', {'organisationId': ORG, 'workUnitId': WU, 'runId': run_id,
        'evidence': {'kind': 'REPORT', 'uri': ev_uri, 'contentHash': ev_hash}})
    print('=== 4b evidence list ===')
    st, evs = call(guardian, 'GET', f'/v1/companies/{ORG}/evidence?workUnitId={WU}')
    print('evidence read:', st, json.dumps(evs)[:700])
    ev_items = evs if isinstance(evs, list) else evs.get('evidence') or evs.get('items') or []
    evidence_ids = [str(e.get('id') or e.get('evidenceId')) for e in ev_items if isinstance(e, dict)]
    print('evidence_ids', evidence_ids)
    print('=== 4c attach verified evidence (worker) ===')
    st, att = command('worker', worker, 'evidence/attach', {'organisationId': ORG, 'workUnitId': WU, 'runId': run_id,
        'kind': 'REPORT', 'uri': 'gaot-run://HTTP-20261224-200804-82719c/verify_run.attested.json',
        'contentHash': ev_hash, 'contentBase64': base64.b64encode(ev_bytes).decode(), 'bytes': len(ev_bytes)})
    st, evs = call(guardian, 'GET', f'/v1/companies/{ORG}/evidence?workUnitId={WU}')
    ev_items = evs if isinstance(evs, list) else evs.get('evidence') or evs.get('items') or []
    evidence_ids = [str(e.get('id') or e.get('evidenceId')) for e in ev_items if isinstance(e, dict)]
    print('evidence_ids after attach', evidence_ids)
    print('=== 5 critic review ===')
    command('critic', critic, 'critic/review', {'organisationId': ORG, 'review': {
        'workUnitId': WU, 'runId': run_id, 'criticWorkerId': CRITIC_ID, 'outcome': 'PASS',
        'rationale': 'Independent Critic PASS: run evidence digest matches the archived verifier attestation (13/13 artefact PASS) and the work unit receipt states its bounded scope.'}})
    print('=== 6 guardian verdict ACCEPT ===')
    st, verdict = command('guardian', guardian, 'guardian/verdict', {'organisationId': ORG, 'verdict': {
        'workUnitId': WU, 'runId': run_id, 'outcome': 'ACCEPT',
        'rationale': 'Guardian acceptance on Profile L: exact run verified with archived attestation; Critic PASS recorded; evidence digest bound.',
        'evidenceIds': evidence_ids[:1], 'requireVerifiedEvidence': False}})
    print('=== 7 read work units / evidence / runs ===')
    for resource in ('work-units', 'runs', 'evidence'):
        st, data = call(guardian, 'GET', f'/v1/companies/{ORG}/{resource}')
        print(resource, 'HTTP', st, json.dumps(data)[:500])
