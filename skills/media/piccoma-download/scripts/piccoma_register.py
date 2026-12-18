#!/usr/bin/env python3
"""Register a new piccoma.com account over a JP proxy — two-stage CLI.

  python3 piccoma_register.py send   <email> <nick>
  python3 piccoma_register.py finish <email> <nick> <signature-link>

Why two stages: the email step only makes piccoma send the signature link
(回答 認証メールを送信しました); the link lands in the mailbox (Gmail connector, query
"from:piccoma", regex https://piccoma\.com/web/acc/email/signature/[0-9a-f]+) and the
agent fetches it between the two calls. The link is valid 180 minutes.

send   -> JP proxy pool -> GET /web/acc/register (csrf) -> POST
          /web/acc/email/register?registration=Y ; saves proxy+cookies to
          /tmp/picreg_<nick>_sess.json
finish -> open link with that session -> read `signature` + csrf -> POST
          /web/acc/profile/register_result with password `Piccoma2026<X>!`
          (X = A, B, C, ... by number of existing jars in ~/piccoma/accounts)
          and nickname <nick> -> GET /web/acc/profile must say is_authenticated: 'Y'
          -> writes Netscape jar ~/piccoma/accounts/<local-part>.txt (grab_next.py
          reads it) and /tmp/picreg_<nick>_account.json (fetch_viewer.py reads it).

Output: the jar path, the generated password, the account json path.
"""
import glob
import json
import os
import re
import subprocess
import sys

import requests

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
POOL = ["116.80.96.107:3172", "116.80.96.104:3172", "116.80.96.108:3172",
        "116.80.96.95:3172", "116.80.96.103:3172", "116.80.96.100:3172"]


def candidates():
    out = list(POOL)
    for url in ("https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/countries/JP/data.txt",
                "https://api.proxyscrape.com/v2/?request=getproxies&protocol=http&country=JP&timeout=10000&anonymity=all"):
        try:
            r = subprocess.run(["curl", "-sS", "--max-time", "15", url], capture_output=True, text=True)
            for ln in r.stdout.splitlines():
                ln = ln.strip().replace('\r', '').replace('http://', '')
                if ln and not ln.startswith(('socks', 'https')) and ln not in out:
                    out.append(ln)
        except Exception:
            pass
    return out


def sess_for(proxy):
    s = requests.Session()
    s.proxies = {'http': f'http://{proxy}', 'https': f'http://{proxy}'}
    s.headers.update({'User-Agent': UA, 'Accept-Language': 'ja,en;q=0.8'})
    return s


def password_for():
    n = len(glob.glob(os.path.expanduser('~/piccoma/accounts/*.txt')))
    return 'Piccoma2026' + chr(ord('A') + n) + '!'      # 1st account A!, 2nd B!, ...


def stage_send(email, nick):
    for p in candidates()[:25]:
        s = sess_for(p)
        try:
            r = s.get('https://piccoma.com/web/acc/register', timeout=25)
        except Exception as e:
            print('[proxy]', p, 'fail', type(e).__name__, flush=True)
            continue
        if r.status_code != 200 or 'csrfmiddlewaretoken' not in r.text:
            print('[proxy]', p, 'bad', r.status_code, flush=True)
            continue
        print('[proxy]', p, flush=True)
        tok = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', r.text).group(1)
        r2 = s.post('https://piccoma.com/web/acc/email/register?registration=Y',
                    data={'csrfmiddlewaretoken': tok, 'email': email, 'ebis_user_id': '', 'next_url': '/web/'},
                    headers={'Referer': 'https://piccoma.com/web/acc/register'}, timeout=40)
        print('[sent]', r2.status_code, '認証メール' in r2.text, '| len', len(r2.text), flush=True)
        if '認証メール' in r2.text:
            json.dump({'proxy': p, 'cookies': s.cookies.get_dict()}, open(f'/tmp/picreg_{nick}_sess.json', 'w'))
            print('saved session /tmp/picreg_%s_sess.json' % nick)
            return
    print('no working proxy / email rejected')


def stage_finish(email, nick, link):
    d = json.load(open(f'/tmp/picreg_{nick}_sess.json'))
    s = sess_for(d['proxy'])
    for k, v in d['cookies'].items():
        s.cookies.set(k, v, domain='piccoma.com')
    r = s.get(link, timeout=40)
    sig = re.search(r"signature: '([^']+)'", r.text)
    tok = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', r.text)
    print('[link page]', r.status_code, bool(sig), bool(tok), flush=True)
    if not (sig and tok):
        print(r.text[:400])
        return
    pw = password_for()
    r = s.post('https://piccoma.com/web/acc/profile/register_result',
               data={'signature': sig.group(1), 'password': pw, 'nickname': nick,
                     'birthday': '', 'gender': '', 'genre': ''},
               headers={'X-CSRFToken': tok.group(1), 'X-Requested-With': 'XMLHttpRequest', 'Referer': link,
                        'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8'}, timeout=40)
    print('[reg]', r.status_code, r.text[:200], flush=True)
    if not r.text.strip().startswith('{') or r.json().get('status') != 0:
        print('REGISTER FAILED')
        return
    r = s.get('https://piccoma.com/web/acc/profile', timeout=40)
    auth = re.search(r"is_authenticated: '([YN])'", r.text)
    nk = re.search(r"nickname: '([^']*)'", r.text)
    print('[verify]', auth.group(1) if auth else None, nk.group(1) if nk else None, flush=True)
    ck = s.cookies.get_dict()
    json.dump({'email': email, 'password': pw, 'nickname': nick, 'proxy': d['proxy'], 'cookies': ck},
              open(f'/tmp/picreg_{nick}_account.json', 'w'), indent=1)
    local = email.split('@')[0]
    lines = ['# Netscape HTTP Cookie File', '# https://curl.se/docs/http-cookies.html', '',
             '.piccoma.com\tTRUE\t/\tFALSE\t1893456000\tcsrftoken\t' + ck.get('csrftoken', ''),
             '#HttpOnly_.piccoma.com\tTRUE\t/\tTRUE\t1893456000\tpksid\t' + ck.get('pksid', ''),
             'piccoma.com\tFALSE\t/\tTRUE\t1893456000\tcsrftoken\t' + ck.get('csrftoken', ''),
             'piccoma.com\tFALSE\t/\tFALSE\t1893456000\tpksid\t' + ck.get('pksid', '')]
    open(f'/home/administrator/piccoma/accounts/{local}.txt', 'w').write('\n'.join(lines) + '\n')
    print('saved jar ~/piccoma/accounts/%s.txt ; pw=%s ; account json /tmp/picreg_%s_account.json' % (local, pw, nick))


if __name__ == '__main__':
    if sys.argv[1] == 'send':
        stage_send(sys.argv[2], sys.argv[3])
    elif sys.argv[1] == 'finish':
        stage_finish(sys.argv[2], sys.argv[3], sys.argv[4])
