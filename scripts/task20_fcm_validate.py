"""Only validates a single consented operator-owned FCM test device; never sends."""
import getpass,sys,json
from backend.app.integrations.fcm_test import validate_test_message
if __name__=='__main__':
    if not sys.stdin.isatty():raise SystemExit('Interactive console required.')
    consent=input('I own this isolated test device and consent to validation. Type VALIDATE: ')=='VALIDATE'
    if not consent:raise SystemExit(2)
    print(json.dumps(validate_test_message(getpass.getpass('FCM token: '),getpass.getpass('Short-lived FCM OAuth bearer: '),consent=True)))
