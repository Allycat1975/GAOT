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
CRITIC_ID = '35317334-87cb-4b33-a250-85cb7c147943'; WU = 'c77664d7-383a-44f8-b6fd-cb90100fe548'; RUN = '3d3a5294-46dc-4130-b472-15fee0ae5eb7'
EV = '8cc80952-ec31-4cc3-add2-bf13b586a6f6'
def b64u(data): return base64.urlsafe_b64encode(data).rstrip(b'=').decode()
def jwt(payload):
    header = b64u(json.dumps({'alg':'HS256','typ':'JWT'}, separators=(',',':')).encode())
    body = b64u(json.dumps(payload, separators=(',',':')).encode())
    sig = b64u(hmac.new(SECRET.encode(), f'{header}.{body}'.encode(), hashlib.sha256).digest())
    return f'{header}.{body}.{sig}'
now = int(time.time())
guardian = jwt({'sub': GUARDIAN_SUB, 'role': 'authenticated', 'aud': 'authenticated', 'iat': now, 'exp': now + 900})
critic = jwt({'sub': f'agent:{CRITIC_ID}', 'role': 'authenticated', 'aud': 'authenticated', 'iat': now, 'exp': now + 900,
              'app_metadata': {'mycelium_actor_type': 'AGENT', 'mycelium_actor_id': CRITIC_ID, 'mycelium_organisation_id': ORG}})
def command(token, wire, body):
    headers = {'authorization': f'Bearer {SERVICE}', 'accept': 'application/json', 'content-type': 'application/json',
               'x-supabase-access-token': token, 'idempotency-key': f'neg-{wire.replace("/", "-")}-{secrets.token_hex(4)}'}
    req = urllib.request.Request(BASE + '/v1/commands/' + wire, data=json.dumps(body).encode(), headers=headers, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=30) as r: return r.status, json.loads(r.read().decode() or '{}')
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try: return e.code, json.loads(raw)
        except Exception: return e.code, {'raw': raw[:300]}
cases = {}
def record(name, token, wire, body):
    status, resp = command(token, wire, body); cases[name] = {'status': status, 'response': resp}
    print(name, '->', status, json.dumps(resp)[:220])
base_verdict = {'organisationId': ORG, 'verdict': {'workUnitId': WU, 'runId': RUN, 'outcome': 'ACCEPT', 'rationale': 'duplicate acceptance attempt', 'evidenceIds': [EV], 'requireVerifiedEvidence': True}}
record('duplicate_accept', guardian, 'guardian/verdict', base_verdict)
bad_run = json.loads(json.dumps(base_verdict)); bad_run['verdict']['runId'] = '00000000-0000-0000-0000-000000000000'
record('wrong_run', guardian, 'guardian/verdict', bad_run)
bad_ev = json.loads(json.dumps(base_verdict)); bad_ev['verdict']['evidenceIds'] = ['00000000-0000-0000-0000-000000000000']
record('wrong_evidence_require_verified', guardian, 'guardian/verdict', bad_ev)
record('guardian_cannot_critic_review', guardian, 'critic/review', {'organisationId': ORG, 'review': {'workUnitId': WU, 'runId': RUN, 'criticWorkerId': CRITIC_ID, 'outcome': 'PASS', 'rationale': 'guardian trying to review'}})
record('critic_cannot_guardian_verdict', critic, 'guardian/verdict', {'organisationId': ORG, 'verdict': {'workUnitId': WU, 'runId': RUN, 'outcome': 'ACCEPT', 'rationale': 'critic trying to accept', 'evidenceIds': [EV]}})
record('empty_rationale', guardian, 'guardian/verdict', {'organisationId': ORG, 'verdict': {'workUnitId': WU, 'runId': RUN, 'outcome': 'ACCEPT', 'rationale': '   ', 'evidenceIds': [EV]}})
Path('/home/hermes/backup/stage2-20261224/canonical-negative-checks.json').write_text(json.dumps(cases, indent=2), encoding='utf-8')
