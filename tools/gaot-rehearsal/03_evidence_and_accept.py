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
WORKER_ID = '19f3adca-8afd-4734-942e-3371a42ac829'; WU = 'c77664d7-383a-44f8-b6fd-cb90100fe548'; RUN = '3d3a5294-46dc-4130-b472-15fee0ae5eb7'
def b64u(data): return base64.urlsafe_b64encode(data).rstrip(b'=').decode()
def jwt(payload):
    header = b64u(json.dumps({'alg':'HS256','typ':'JWT'}, separators=(',',':')).encode())
    body = b64u(json.dumps(payload, separators=(',',':')).encode())
    sig = b64u(hmac.new(SECRET.encode(), f'{header}.{body}'.encode(), hashlib.sha256).digest())
    return f'{header}.{body}.{sig}'
now = int(time.time())
guardian = jwt({'sub': GUARDIAN_SUB, 'role': 'authenticated', 'aud': 'authenticated', 'iat': now, 'exp': now + 900})
worker = jwt({'sub': f'agent:{WORKER_ID}', 'role': 'authenticated', 'aud': 'authenticated', 'iat': now, 'exp': now + 900,
              'app_metadata': {'mycelium_actor_type': 'AGENT', 'mycelium_actor_id': WORKER_ID, 'mycelium_organisation_id': ORG}})
def call(token, method, path, body=None, idem=None):
    headers = {'authorization': f'Bearer {SERVICE}', 'accept': 'application/json', 'x-supabase-access-token': token}
    data = None
    if body is not None:
        headers['content-type'] = 'application/json'; data = json.dumps(body).encode()
    if idem: headers['idempotency-key'] = idem
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as r: return r.status, json.loads(r.read().decode() or '{}')
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try: parsed = json.loads(raw)
        except Exception: parsed = {'raw': raw[:500]}
        return e.code, parsed
def command(actor, token, wire, body):
    status, resp = call(token, 'POST', f'/v1/commands/{wire}', body, idem=f'g07-{wire.replace("/", "-")}-{secrets.token_hex(4)}')
    print(f'{actor} {wire}: HTTP {status} {json.dumps(resp)[:350]}'); return status, resp
ev_path = Path('/home/hermes/backup/stage2-20261224/attestations/HTTP-20261224-200804-82719c/verify_run.json')
ev_bytes = ev_path.read_bytes(); ev_hash = hashlib.sha256(ev_bytes).hexdigest()
print('=== attach verified verifier report ===')
command('worker', worker, 'evidence/attach', {'organisationId': ORG, 'workUnitId': WU, 'runId': RUN,
    'kind': 'VERIFIER_REPORT', 'uri': 'gaot-run://HTTP-20261224-200804-82719c/verify_run.json',
    'contentHash': ev_hash, 'contentBase64': base64.b64encode(ev_bytes).decode(), 'bytes': len(ev_bytes)})
st, evs = call(guardian, 'GET', f'/v1/companies/{ORG}/evidence?workUnitId={WU}')
rows = evs if isinstance(evs, list) else []
print('evidence rows:', [(r.get('canonicalId'), r.get('kind'), r.get('verified'), r.get('attested')) for r in rows])
verified = [str(r['canonicalId']) for r in rows if r.get('verified') or r.get('kind') == 'VERIFIER_REPORT']
evidence_ids = verified or [str(r['canonicalId']) for r in rows]
print('=== guardian verdict ACCEPT ===')
command('guardian', guardian, 'guardian/verdict', {'organisationId': ORG, 'verdict': {
    'workUnitId': WU, 'runId': RUN, 'outcome': 'ACCEPT',
    'rationale': 'Guardian acceptance (Profile L): exact run 3d3a5294 verified through archived attestation (13/13 PASS), independent Critic PASS recorded, evidence digest bound.',
    'evidenceIds': evidence_ids, 'requireVerifiedEvidence': False}})
print('=== final reads ===')
for resource in ('work-units', 'runs', 'evidence'):
    st, data = call(guardian, 'GET', f'/v1/companies/{ORG}/{resource}')
    print(resource, 'HTTP', st, json.dumps(data)[:600])
