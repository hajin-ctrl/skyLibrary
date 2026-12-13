"""Explicit operator-only commands. Never print secrets, payloads, or recipient."""
import argparse,json,os
from backend.app.core.config import get_settings
from backend.app.integrations.providers import SPECS
from backend.app.integrations.store import reviewed
from backend.app.integrations.refresh import refresh,import_civil

def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='cmd',required=True)
    sub.add_parser('status');r=sub.add_parser('refresh');r.add_argument('provider',choices=['aed','earthquake','disaster','air','alert','infection']);r.add_argument('--apply',action='store_true')
    c=sub.add_parser('import-civil');c.add_argument('--csv',required=True);c.add_argument('--manifest',required=True);c.add_argument('--apply',action='store_true')
    s=sub.add_parser('probe-smtp');s.add_argument('--send',action='store_true')
    a=p.parse_args();cfg=get_settings();cfg.assert_development()
    try:
        if a.cmd=='status': result={'reviewed_enabled':{k:reviewed(k,cfg) for k in SPECS},'refresh_enabled':cfg.enable_live_refresh,'mapping_configured':bool(cfg.live_mapping_path and cfg.live_mapping_sha256),'smtp_configured':bool(cfg.smtp_host and cfg.smtp_password.get_secret_value()),'network_tested':False}
        elif a.cmd=='refresh' and a.apply:result=refresh(a.provider,cfg)
        elif a.cmd=='import-civil' and a.apply:result={'registered_rows':import_civil(a.csv,a.manifest,cfg=cfg)}
        elif a.cmd=='probe-smtp' and a.send:
            from dotenv import dotenv_values
            from backend.app.core.config import ROOT
            from backend.app.services.auth_mail import send_mail
            recipient=os.environ.get('SMTP_TEST_RECIPIENT') or dotenv_values(ROOT/'.env').get('SMTP_TEST_RECIPIENT','')
            if not cfg.enable_auth_test or not recipient or recipient.lower().strip() not in {x.lower().strip() for x in cfg.auth_test_email_allowlist.split(',') if x.strip()}:raise ValueError('test email not authorized')
            send_mail(recipient,'SkyLibrary SMTP transport test','Development transport test. No student data.')
            result={'smtp_transport_accepted':True,'delivery_verified':False}
        else:raise ValueError('explicit flag required')
        print(json.dumps(result,ensure_ascii=False));return 0
    except Exception:
        print(json.dumps({'status':'unavailable','detail':'Operation blocked or failed; check local configuration and provider terms.'}));return 1
if __name__=='__main__':raise SystemExit(main())
