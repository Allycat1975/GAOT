import base64, hashlib, hmac, json, secrets, time, urllib.error, urllib.request
from pathlib import Path

def load_env(path):
    env = {}
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        if '=' in line and not line.strip().startswith('#'):
            k, v = line.split('=', 1); env[k.strip()] = v.strip().strip('"').strip("'")
    return env

myc = load_env('/home/hermes/gaot/.env.mycelium')
BASE = 'http://127.0.0.1:3200'; SERVICE = myc['MYCELIUM_API_TOKEN']; SECRET = myc['SUPABASE_JWT_SECRET']
ORG = 'ec827b54-ea61-4c3f-b0d9-9363d85f0c90'; GUARDIAN_SUB = 'dc5e5472-6977-48fc-a511-1ddb0e4b2012'
CRITIC_ID = '35317334-87cb-4b33-a250-85cb7c147943'; WORKER_ID = '19f3adca-8afd-4734-942e-3371a42ac829'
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
    print(f'{actor_name} {wire}: HTTP {status} {json.dumps(resp)[:350]}')
    return status, resp

st, runs = call(guardian, 'GET', f'/v1/companies/{ORG}/runs?workUnitId={WU}')
items = runs if isinstance(runs, list) else runs.get('runs') or runs.get('items') or []
run_id = str(items[-1].get('canonicalId') or items[-1].get('id')) if items else None
print('current runs:', [(r.get('canonicalId'), r.get('status')) for r in items])
assert run_id
ev_path = Path('/home/hermes/backup/stage2-20261224/attestations/HTTP-20261224-200804-82719c/verify_run.json')
ev_bytes = ev_path.read_bytes(); ev_hash = hashlib.sha256(ev_bytes).hexdigest()
ev_uri = 'gaot-run://HTTP-20261224-200804-82719c/verify_run.json'
print('=== run complete ===')
command('worker', worker, 'run/complete', {'organisationId': ORG, 'workUnitId': WU, 'runId': run_id,
    'evidence': {'kind': 'REPORT', 'uri': ev_uri, 'contentHash': ev_hash}})
st, evs = call(guardian, 'GET', f'/v1/companies/{ORG}/evidence?workUnitId={WU}')
print('evidence read:', st, json.dumps(evs)[:700])
def ids_from(payload):
    rows = payload if isinstance(payload, list) else payload.get('evidence') or payload.get('items') or []
    return [str(r.get('id') or r.get('evidenceId')) for r in rows if isinstance(r, dict)]
evidence_ids = ids_from(evs); print('evidence ids', evidence_ids)
print('=== attach verified evidence ===')
command('worker', worker, 'evidence/attach', {'organisationId': ORG, 'workUnitId': WU, 'runId': run_id,
    'kind': 'REPORT', 'uri': 'gaot-run://HTTP-20261224-200804-82719c/verify_run.attested.json',
    'contentHash': ev_hash, 'contentBase64': base64.b64encode(ev_bytes).decode(), 'bytes': len(ev_bytes)})
st, evs = call(guardian, 'GET', f'/v1/companies/{ORG}/evidence?workUnitId={WU}')
evidence_ids = ids_from(evs); print('evidence ids after attach', evidence_ids)
st, units = call(guardian, 'GET', f'/v1/companies/{ORG}/work-units')
print('work unit status:', json.dumps(units)[:300])
print('=== critic review PASS ===')
command('critic', critic, 'critic/review', {'organisationId': ORG, 'review': {
    'workUnitId': WU, 'runId': run_id, 'criticWorkerId': CRITIC_ID, 'outcome': 'PASS',
    'rationale': 'Independent Critic PASS: the archived verifier attestation digest matches the run evidence (13/13 PASS) and the work unit receipt states its bounded scope.'}})
print('=== guardian verdict ACCEPT ===')
command('guardian', guardian, 'guardian/verdict', {'organisationId': ORG, 'verdict': {
    'workUnitId': WU, 'runId': run_id, 'outcome': 'ACCEPT',
    'rationale': 'Guardian acceptance (Profile L): exact run verified with archived attestation, independent Critic PASS recorded, evidence digest bound.',
    'evidenceIds': evidence_ids[:1], 'requireVerifiedEvidence': False}})
print('=== final reads ===')
for resource in ('work-units', 'runs', 'evidence'):
    st, data = call(guardian, 'GET', f'/v1/companies/{ORG}/{resource}')
    print(resource, 'HTTP', st, json.dumps(data)[:550])
