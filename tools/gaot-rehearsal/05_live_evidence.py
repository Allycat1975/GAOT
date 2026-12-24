import base64, hashlib, hmac, http.cookiejar, json, os, secrets, subprocess, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

OUT = Path('/home/hermes/backup/stage4-20261224/a1-a9-live-evidence.json')
def load_env(path):
    env = {}
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        if '=' in line and not line.strip().startswith('#'):
            k, v = line.split('=', 1); env[k.strip()] = v.strip().strip('"').strip("'")
    return env
console_env = load_env('/home/hermes/gaot/.env'); myc = load_env('/home/hermes/gaot/.env.mycelium'); harn = load_env('/home/hermes/gaot/.env.harness')
CONSOLE = 'http://127.0.0.1:3100'; OPERATOR = 'http://127.0.0.1:3214'; CANON = 'http://127.0.0.1:3200'
CANON_ORG = 'ec827b54-ea61-4c3f-b0d9-9363d85f0c90'; PROJECTION_COMPANY = '11111111-1111-4111-8111-111111111111'
ISSUE = '22222222-2222-4222-8222-222222222222'; GUARDIAN_SUB = 'dc5e5472-6977-48fc-a511-1ddb0e4b2012'
accounts = json.load(open('/home/hermes/backup/stage0-20261224/test-accounts.json'))
results = {}

def psql_console(sql):
    proc = subprocess.run(['psql', console_env['DATABASE_URL'], '-Atc', sql], text=True, capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError('console query failed: ' + proc.stderr[:200])
    return proc.stdout.strip()

def psql_myc(sql):
    proc = subprocess.run(['psql', myc['DATABASE_URL'], '-Atc', sql], text=True, capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError('canonical query failed: ' + proc.stderr[:200])
    return proc.stdout.strip()

def counts():
    return {name: int(psql_myc(f'select count(*) from {table}')) for name, table in {
        'work_units': 'mycelium.work_units', 'runs': 'mycelium.runs', 'evidence': 'mycelium.evidence',
        'critic_reviews': 'mycelium.critic_reviews', 'guardian_decisions': 'mycelium.guardian_decisions',
        'escalations': 'mycelium.escalations'}.items()}

jar = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
def req(op, method, url, body=None, headers=None, token=None):
    h = {'accept': 'application/json'}; h.update(headers or {})
    data = None
    if body is not None:
        h['content-type'] = 'application/json'; data = json.dumps(body).encode()
    r = urllib.request.Request(url, data=data, headers=h, method=method)
    try:
        with op.open(r, timeout=20) as resp:
            raw = resp.read().decode(); ctype = resp.headers.get('content-type','')
            try: return resp.status, json.loads(raw) if 'json' in ctype else raw[:500]
            except Exception: return resp.status, raw[:500]
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try: return e.code, json.loads(raw)
        except Exception: return e.code, raw[:500]

# console sign-in
st, body = req(opener, 'POST', CONSOLE + '/api/auth/sign-in/email', {'email': accounts['email'], 'password': accounts['password']})
print('signin', st)
# mint tokens
def b64u(data): return base64.urlsafe_b64encode(data).rstrip(b'=').decode()
def jwt(payload, secret=None):
    secret = secret or myc['SUPABASE_JWT_SECRET']
    header = b64u(json.dumps({'alg':'HS256','typ':'JWT'}, separators=(',',':')).encode())
    body = b64u(json.dumps(payload, separators=(',',':')).encode())
    sig = b64u(hmac.new(secret.encode(), f'{header}.{body}'.encode(), hashlib.sha256).digest())
    return f'{header}.{body}.{sig}'
now = int(time.time())
guardian = jwt({'sub': GUARDIAN_SUB, 'role': 'authenticated', 'aud': 'authenticated', 'iat': now, 'exp': now + 600})
expired = jwt({'sub': GUARDIAN_SUB, 'role': 'authenticated', 'aud': 'authenticated', 'iat': now - 1000, 'exp': now - 10})
def canon_cmd(token, wire, body):
    h = {'authorization': f'Bearer {myc["MYCELIUM_API_TOKEN"]}', 'idempotency-key': f'ev-{secrets.token_hex(6)}'}
    if token is not None: h['x-supabase-access-token'] = token
    return req(urllib.request.build_opener(), 'POST', f'{CANON}/v1/commands/{wire}', body, h)

# ---- A3: bound WorkUnit read works; mutations refused; row unchanged ----
before_issue = psql_console(f"select title || '|' || status || '|' || updated_at from issues where id = '{ISSUE}'")
st, issue = req(opener, 'GET', f'{CONSOLE}/api/issues/{ISSUE}')
a3 = {'read': {'status': st, 'title': issue.get('title') if isinstance(issue, dict) else None}}
for label, method, path, body in [
    ('patch', 'PATCH', f'/api/issues/{ISSUE}', {'title': 'MUTATION ATTEMPT MUST BE REFUSED'}),
    ('checkout', 'POST', f'/api/issues/{ISSUE}/checkout', {}),
    ('comment', 'POST', f'/api/issues/{ISSUE}/comments', {'body': 'must be refused'}),
    ('document', 'POST', f'/api/issues/{ISSUE}/documents', {'title': 'x', 'body': 'must be refused'}),
    ('attachment', 'POST', f'/api/issues/{ISSUE}/attachments', {}),
]:
    s, b = req(opener, method, CONSOLE + path, body, headers={'origin': 'http://127.0.0.1:3100'})
    a3[label] = {'status': s, 'error': b.get('error') if isinstance(b, dict) else str(b)[:120]}
after_issue = psql_console(f"select title || '|' || status || '|' || updated_at from issues where id = '{ISSUE}'")
a3['row_unchanged'] = before_issue == after_issue
a3['row_before'] = before_issue; a3['row_after'] = after_issue
results['A3'] = a3; print('A3', json.dumps(a3))

# ---- A4: bound worker readable; demoted donor commands 404; claim denied ----
st, workers = req(opener, 'GET', f'{CONSOLE}/api/mycelium/companies/{PROJECTION_COMPANY}/workers')
a4 = {'canonical_workers_read': {'status': st, 'count': len(workers) if isinstance(workers, list) else None}}
for label, method, path, body in [
    ('heartbeat_demoted', 'POST', f'/api/agents/19f3adca-8afd-4734-942e-3371a42ac829/heartbeat', {}),
    ('claim_denied', 'POST', CANON + '/v1/commands/work-unit/claim', {'organisationId': CANON_ORG, 'workUnitId': 'c77664d7-383a-44f8-b6fd-cb90100fe548'}),
]:
    if label == 'claim_denied':
        s, b = canon_cmd(guardian, 'work-unit/claim', body)
    else:
        s, b = req(opener, method, CONSOLE + path, body, headers={'origin': 'http://127.0.0.1:3100'})
    a4[label] = {'status': s, 'error': b.get('error') if isinstance(b, dict) else str(b)[:120], 'reason': b.get('reason') if isinstance(b, dict) else None}
results['A4'] = a4; print('A4', json.dumps(a4))

# ---- A9: actor token checks ----
a9 = {}
s, b = req(urllib.request.build_opener(), 'GET', f'{CANON}/v1/companies/{CANON_ORG}/work-units', headers={'authorization': f'Bearer {myc["MYCELIUM_API_TOKEN"]}', 'x-supabase-access-token': guardian}); a9['valid_actor_read'] = {'status': s, 'count': len(b) if isinstance(b, list) else None}
s, b = canon_cmd(None, 'intent', {'organisationId': CANON_ORG, 'text': 'no token'}); a9['absent_token'] = {'status': s, 'error': b.get('error')}
s, b = canon_cmd(expired, 'intent', {'organisationId': CANON_ORG, 'text': 'expired token'}); a9['expired_token'] = {'status': s, 'error': b.get('error')}
s, b = canon_cmd(guardian, 'intent', {'organisationId': '00000000-0000-4000-8000-000000000000', 'text': 'cross tenant'}); a9['cross_tenant'] = {'status': s, 'error': b.get('error'), 'reason': b.get('reason')}
bogus = jwt({'sub': '00000000-0000-4000-8000-000000000000', 'role': 'authenticated', 'aud': 'authenticated', 'iat': now, 'exp': now + 600})
s, b = canon_cmd(bogus, 'intent', {'organisationId': CANON_ORG, 'text': 'unknown actor'}); a9['unknown_actor'] = {'status': s, 'error': b.get('error')}
s, b = canon_cmd(guardian, 'guardian/verdict', {'organisationId': CANON_ORG, 'verdict': {'workUnitId': 'c77664d7-383a-44f8-b6fd-cb90100fe548', 'runId': '3d3a5294-46dc-4130-b472-15fee0ae5eb7', 'outcome': 'ACCEPT', 'rationale': 'valid token but duplicate', 'evidenceIds': ['8cc80952-ec31-4cc3-add2-bf13b586a6f6']}})
a9['valid_guardian_authorised_command_reaches_precondition'] = {'status': s, 'error': b.get('error'), 'reason': b.get('reason')}
results['A9'] = a9; print('A9', json.dumps(a9))

# ---- A6 negative: wrong evidence on REVISE (non-accept) ----
s, b = canon_cmd(guardian, 'guardian/verdict', {'organisationId': CANON_ORG, 'verdict': {'workUnitId': 'c77664d7-383a-44f8-b6fd-cb90100fe548', 'runId': '3d3a5294-46dc-4130-b472-15fee0ae5eb7', 'outcome': 'REVISE', 'rationale': 'wrong evidence id attempt', 'evidenceIds': ['00000000-0000-4000-8000-000000000000']}})
results['A6_wrong_evidence'] = {'status': s, 'error': b.get('error'), 'reason': b.get('reason')}
print('A6 wrong evidence', json.dumps(results['A6_wrong_evidence']))

# ---- A1: Mycelium outage ----
before = counts()
s, up = req(opener, 'GET', f'{CONSOLE}/api/mycelium/companies/{PROJECTION_COMPANY}/work-units')
a1 = {'before_counts': before, 'online_read': {'status': s, 'rows': len(up) if isinstance(up, list) else None}}
subprocess.run(['systemctl', '--user', 'stop', 'mycelium-api.service'], check=True)
time.sleep(1.5)
try:
    s, last = req(opener, 'GET', f'{CONSOLE}/api/mycelium/companies/{PROJECTION_COMPANY}/work-units')
    a1['outage_read'] = {'status': s, 'body': last}
    # operator command that reaches canonical while it is down -> fails closed
    op2 = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    form = urllib.parse.urlencode({'workUnitId': 'c77664d7-383a-44f8-b6fd-cb90100fe548', 'runId': '3d3a5294-46dc-4130-b472-15fee0ae5eb7', 'outcome': 'REVISE', 'evidenceIds': '8cc80952-ec31-4cc3-add2-bf13b586a6f6', 'rationale': 'A1 outage fail-closed probe'}).encode()
    r = urllib.request.Request(OPERATOR + '/verdict', data=form, headers={'accept': 'application/json', 'content-type': 'application/x-www-form-urlencoded'}, method='POST')
    try:
        with op2.open(r, timeout=15) as resp: a1['outage_command'] = {'status': resp.status, 'body': resp.read().decode()[:300]}
    except urllib.error.HTTPError as e: a1['outage_command'] = {'status': e.code, 'body': e.read().decode()[:300]}
finally:
    subprocess.run(['systemctl', '--user', 'start', 'mycelium-api.service'], check=True)
    time.sleep(2)
after = counts()
a1['after_counts'] = after; a1['counts_unchanged'] = before == after
results['A1'] = a1; print('A1', json.dumps(a1))

# ---- A2: GAOT restart retains canonical state; GAOT cannot mutate canonical directly ----
before2 = counts()
subprocess.run(['systemctl', '--user', 'restart', 'gaot-harness.service', 'gaot-operator.service'], check=True)
time.sleep(3)
op3 = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
s, h = req(op3, 'GET', f'http://127.0.0.1:3230/v1/health', headers={'authorization': f'Bearer {harn["GAOT_HARNESS_TOKEN"]}'})
s2, units = req(op3, 'GET', f'{CONSOLE}/api/mycelium/companies/{PROJECTION_COMPANY}/work-units')
after2 = counts()
a2 = {'restarted': ['gaot-harness.service', 'gaot-operator.service'], 'harness_health': {'status': s, 'ok': h.get('status') if isinstance(h, dict) else None},
      'canonical_read_after_restart': {'status': s2, 'rows': len(units) if isinstance(units, list) else None},
      'before_counts': before2, 'after_counts': after2, 'counts_unchanged': before2 == after2}
results['A2'] = a2; print('A2', json.dumps(a2))

OUT.write_text(json.dumps(results, indent=2, default=str), encoding='utf-8')
print('wrote', OUT)
