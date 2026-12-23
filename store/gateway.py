"""Razorpay server API. Credentials are read from environment only."""
import base64, hashlib, hmac, json, re
from urllib.request import Request, urlopen
from django.conf import settings

class GatewayError(Exception): pass

def api(path, data=None):
    if not settings.PAYMENTS_ENABLED: raise GatewayError('Online payments are not configured.')
    auth=base64.b64encode(f'{settings.RAZORPAY_KEY_ID}:{settings.RAZORPAY_KEY_SECRET}'.encode()).decode()
    req=Request('https://api.razorpay.com/v1/'+path,data=json.dumps(data).encode() if data else None, headers={'Authorization':'Basic '+auth,'Content-Type':'application/json','Accept':'application/json'},method='POST' if data else 'GET')
    try:
        with urlopen(req,timeout=12) as response: return json.load(response)
    except (OSError,ValueError) as error: raise GatewayError('Unable to verify payment with the gateway. Please retry.') from error

def create_order(order):
    return api('orders',{'amount':int(order.total*100),'currency':'INR','receipt':f'quickkart-{order.pk}'})

def valid_signature(order_id,payment_id,signature):
    expected=hmac.new(settings.RAZORPAY_KEY_SECRET.encode(),f'{order_id}|{payment_id}'.encode(),hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected,signature)

def fetch_payment(payment_id):
    if not re.fullmatch(r'pay_[A-Za-z0-9]+',payment_id): raise GatewayError('Invalid payment ID.')
    return api('payments/'+payment_id)

def fetch_order_payments(order_id):
    if not re.fullmatch(r'order_[A-Za-z0-9]+',order_id): raise GatewayError('Invalid gateway order.')
    return api('orders/'+order_id+'/payments').get('items',[])
