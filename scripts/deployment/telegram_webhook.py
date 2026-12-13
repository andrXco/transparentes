#!/usr/bin/env python3
"""Check bot and webhook; --register explicitly sets the deployed webhook.
Run locally with authorized gcloud session. Never logs tokens or raw responses.
"""
import argparse, base64, subprocess, sys
import requests
PROJECT='archivo-nacion'
REGION='us-east1'
SERVICE='transparentes-telegram'
def gcloud(*args):
    return subprocess.check_output(['gcloud',*args],text=True).strip()
def secret(name):
    encoded=gcloud('secrets','versions','access','latest',f'--secret={name}',f'--project={PROJECT}','--format=get(payload.data)')
    return base64.urlsafe_b64decode(encoded+'='*(-len(encoded)%4)).decode()
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--register',action='store_true');args=parser.parse_args()
    token=secret('transparentes-telegram-token')
    def api(method,payload=None):
        try:
            r=requests.post(f'https://api.telegram.org/bot{token}/{method}',json=payload or {},timeout=(10,25))
            d=r.json()
        except (requests.RequestException,ValueError):
            raise SystemExit(f'Telegram {method}: request failed (details suppressed to protect token)') from None
        if not r.ok or not d.get('ok'):
            raise SystemExit(f'Telegram {method}: HTTP {r.status_code}; Telegram error {d.get("error_code", "unknown")}')
        return d['result']
    me=api('getMe');print('Bot:', '@'+me['username'])
    if args.register:
        base=gcloud('run','services','describe',SERVICE,f'--project={PROJECT}',f'--region={REGION}','--format=value(status.url)')
        if not base.startswith('https://') or not base.endswith('.run.app'): raise SystemExit('Unexpected Cloud Run URL')
        url=base.rstrip('/')+'/telegram/webhook'
        webhook_secret=secret('transparentes-telegram-webhook-secret')
        if not api('setWebhook',{'url':url,'secret_token':webhook_secret,'allowed_updates':['message','callback_query'],'max_connections':4,'drop_pending_updates':False}): raise SystemExit('Webhook not registered')
        print('Webhook registered:',url)
    status=api('getWebhookInfo')
    # Report known safe fields only, not a raw error string or URL containing secrets.
    print('Webhook configured:',bool(status.get('url')))
    print('Pending updates:',status.get('pending_update_count'))
    print('Last error timestamp:',status.get('last_error_date'))
if __name__=='__main__': main()
