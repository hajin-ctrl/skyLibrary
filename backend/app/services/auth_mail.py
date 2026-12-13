"""Explicit real SMTP TLS transport; no console OTP, no simulated success."""
import smtplib, ssl
from email.message import EmailMessage
from backend.app.core.config import get_settings
from backend.app.core.errors import ServiceError

def send_mail(recipient, subject, body):
    s=get_settings()
    if not (s.smtp_host and s.smtp_from and s.smtp_username and s.smtp_password.get_secret_value() and s.smtp_tls_mode in ('starttls','ssl')):
        raise ServiceError(503,'UPSTREAM_UNAVAILABLE','메일 발송 설정을 확인하세요.',True)
    msg=EmailMessage(); msg['From']=s.smtp_from; msg['To']=recipient; msg['Subject']=subject; msg.set_content(body)
    ctx=ssl.create_default_context()
    try:
        if s.smtp_tls_mode=='ssl':
            conn=smtplib.SMTP_SSL(s.smtp_host,s.smtp_port,timeout=8,context=ctx)
        else:
            conn=smtplib.SMTP(s.smtp_host,s.smtp_port,timeout=8)
        with conn:
            if s.smtp_tls_mode=='starttls': conn.ehlo(); conn.starttls(context=ctx); conn.ehlo()
            conn.login(s.smtp_username,s.smtp_password.get_secret_value()); conn.send_message(msg)
    except (OSError,smtplib.SMTPException): raise ServiceError(503,'UPSTREAM_UNAVAILABLE','메일을 발송할 수 없습니다.',True) from None
