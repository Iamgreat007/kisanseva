import base64
import hashlib
import hmac
import json
import os
import secrets
import time
import urllib.parse
import urllib.request

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from django.conf import settings
from django.core.cache import cache
from django.middleware.csrf import get_token as get_csrf_token
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView


SESSION_TTL_SECONDS = getattr(settings, 'SESSION_COOKIE_AGE', 900)
REPLAY_WINDOW_SECONDS = 120


def _signing_secret() -> bytes:
    return hashlib.sha256(
        f"ks-msp-token-v1:{settings.SECRET_KEY}".encode('utf-8')
    ).digest()


def _client_ua_hash(request) -> str:
    ua = request.META.get('HTTP_USER_AGENT', 'unknown')
    return hashlib.sha256(ua.encode('utf-8')).hexdigest()[:24]


def verify_msp_recaptcha(recaptcha_response: str) -> bool:
    """
    Verifies Google reCAPTCHA v2 token against Google's siteverify endpoint.
    Matches FasalSetu's verify_recaptcha() security protocol.
    """
    if not recaptcha_response:
        return False
    token = str(recaptcha_response).strip()
    # Allow explicit offline fallback token ONLY in DEBUG/testing environments
    if getattr(settings, 'DEBUG', False) and token == 'local-offline-recaptcha-verified':
        return True
    secret = os.environ.get('RECAPTCHA_SECRET_KEY', '6LeIxAcTAAAAAGG-vFI1TnRWxMZNFuojJ4WifJWe')
    data = urllib.parse.urlencode({
        'secret': secret,
        'response': token,
    }).encode('utf-8')
    try:
        req = urllib.request.Request('https://www.google.com/recaptcha/api/siteverify', data=data)
        with urllib.request.urlopen(req, timeout=5) as response:
            result = json.loads(response.read().decode('utf-8'))
            return bool(result.get('success'))
    except Exception:
        return False


def get_or_create_session_cipher_key(request) -> tuple[str, bytes]:
    """
    Generates and persists a per-session 256-bit ephemeral AES-GCM key bound to
    the authenticated Django session and client User-Agent fingerprint.
    """
    if not request.session.session_key:
        request.session.save()

    key_b64 = request.session.get('_msp_aes_key_b64')
    kid = request.session.get('_msp_aes_kid')
    ua_hash = _client_ua_hash(request)

    if not key_b64 or not kid or request.session.get('_msp_aes_ua') != ua_hash:
        raw_key = os.urandom(32)
        key_b64 = base64.b64encode(raw_key).decode('ascii')
        kid = secrets.token_hex(8)
        request.session['_msp_aes_key_b64'] = key_b64
        request.session['_msp_aes_kid'] = kid
        request.session['_msp_aes_ua'] = ua_hash
        request.session.save()
        return kid, raw_key

    return kid, base64.b64decode(key_b64)


def issue_msp_auth_session(request, actor_type: str, actor_id: str, extra: dict | None = None) -> str:
    """
    Rotates the Django session key (prevents Session Fixation CWE-384),
    binds a single active session nonce in distributed cache (prevents hijacking),
    and returns an HMAC-SHA256 signed bearer token bound to the client fingerprint.
    """
    # Preserve ephemeral AES-GCM transport key across session key rotation
    prev_aes_key = request.session.get('_msp_aes_key_b64')
    prev_aes_kid = request.session.get('_msp_aes_kid')
    prev_aes_ua = request.session.get('_msp_aes_ua')

    request.session.cycle_key()
    if prev_aes_key and prev_aes_kid:
        request.session['_msp_aes_key_b64'] = prev_aes_key
        request.session['_msp_aes_kid'] = prev_aes_kid
        request.session['_msp_aes_ua'] = prev_aes_ua

    session_nonce = secrets.token_hex(16)
    now_ts = int(time.time())
    exp_ts = now_ts + SESSION_TTL_SECONDS
    ua_hash = _client_ua_hash(request)

    auth_record = {
        'actor_type': actor_type,
        'actor_id': str(actor_id),
        'session_nonce': session_nonce,
        'ua_hash': ua_hash,
        'iat': now_ts,
        'exp': exp_ts,
    }
    if extra:
        auth_record.update(extra)

    request.session['msp_auth'] = auth_record
    request.session.save()

    # Enforce single active session per (actor_type, actor_id) in shared cache
    cache.set(f"msp_active_session:{actor_type}:{actor_id}", session_nonce, SESSION_TTL_SECONDS)

    payload_bytes = json.dumps(auth_record, separators=(',', ':'), sort_keys=True).encode('utf-8')
    b64_payload = base64.urlsafe_b64encode(payload_bytes).decode('ascii')
    sig = hmac.new(_signing_secret(), b64_payload.encode('ascii'), hashlib.sha256).hexdigest()
    return f"v1.{b64_payload}.{sig}"


def verify_msp_auth(request, allowed_roles: set[str] | None = None) -> tuple[dict | None, str | None]:
    """
    Verifies both the HMAC-SHA256 Bearer token and/or HttpOnly Django session,
    enforcing expiration, User-Agent fingerprint binding, and single-active-session integrity.
    """
    ua_hash = _client_ua_hash(request)
    auth_header = request.META.get('HTTP_AUTHORIZATION', '')
    record = None

    if auth_header.startswith('Bearer '):
        token = auth_header[7:].strip()
        parts = token.split('.')
        if len(parts) != 3 or parts[0] != 'v1':
            return None, 'Malformed authentication token.'
        _, b64_payload, sig = parts
        expected_sig = hmac.new(_signing_secret(), b64_payload.encode('ascii'), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected_sig):
            return None, 'Invalid authentication signature.'
        try:
            record = json.loads(base64.urlsafe_b64decode(b64_payload.encode('ascii')).decode('utf-8'))
        except Exception:
            return None, 'Corrupted authentication token.'
    else:
        record = request.session.get('msp_auth')

    if not record:
        return None, 'Authentication required. Please log in.'

    if int(time.time()) > int(record.get('exp', 0)):
        return None, 'Session expired. Please log in again.'

    if not hmac.compare_digest(str(record.get('ua_hash', '')), ua_hash):
        return None, 'Session fingerprint mismatch detected. Please re-authenticate.'

    actor_type = record.get('actor_type')
    actor_id = record.get('actor_id')
    session_nonce = record.get('session_nonce')

    # Verify single active session nonce (if cache still holds it)
    active_nonce = cache.get(f"msp_active_session:{actor_type}:{actor_id}")
    if active_nonce and not hmac.compare_digest(str(active_nonce), str(session_nonce)):
        return None, 'Session invalidated because this account logged in from another device.'

    if allowed_roles and actor_type not in allowed_roles:
        return None, 'Forbidden: insufficient role permissions for this endpoint.'

    # Refresh sliding TTL in cache
    cache.set(f"msp_active_session:{actor_type}:{actor_id}", session_nonce, SESSION_TTL_SECONDS)
    return record, None


def decrypt_request_envelope(request) -> tuple[dict | None, str | None]:
    """
    Decrypts an AES-256-GCM encrypted API request envelope with AAD binding
    (METHOD|PATH|TIMESTAMP|NONCE) and replay-window verification.
    """
    if request.META.get('HTTP_X_KS_ENCRYPTED') != 'AES-256-GCM':
        return None, None

    ts_header = request.META.get('HTTP_X_KS_TIMESTAMP', '').strip()
    nonce = request.META.get('HTTP_X_KS_NONCE', '').strip()
    kid = request.META.get('HTTP_X_KS_KID', '').strip()

    if not ts_header or not nonce or not kid:
        return None, 'Missing transport encryption headers.'

    try:
        req_ts = int(ts_header)
    except ValueError:
        return None, 'Invalid encryption timestamp.'

    if abs(int(time.time()) - req_ts) > REPLAY_WINDOW_SECONDS:
        return None, 'Request expired (replay protection window exceeded).'

    replay_key = f"ks_nonce:{kid}:{nonce}"
    if cache.get(replay_key):
        return None, 'Replay attack detected: duplicate request nonce rejected.'
    cache.set(replay_key, 1, REPLAY_WINDOW_SECONDS * 2)

    session_kid = request.session.get('_msp_aes_kid')
    key_b64 = request.session.get('_msp_aes_key_b64')
    if not session_kid or not key_b64 or not hmac.compare_digest(session_kid, kid):
        return None, 'Encryption handshake expired. Re-establish security handshake.'

    if request.method in ('GET', 'HEAD', 'DELETE') and not request.body:
        return {}, None

    try:
        envelope = request.data if isinstance(request.data, dict) else json.loads(request.body.decode('utf-8'))
        iv = base64.b64decode(envelope['iv'])
        ciphertext = base64.b64decode(envelope['ciphertext'])
        aad = f"{request.method}|{request.path}|{ts_header}|{nonce}".encode('utf-8')
        aesgcm = AESGCM(base64.b64decode(key_b64))
        plaintext = aesgcm.decrypt(iv, ciphertext, aad)
        return json.loads(plaintext.decode('utf-8')), None
    except Exception:
        return None, 'Payload decryption or integrity verification failed (possible interception/tampering).'


def encrypt_response_if_negotiated(request, response: Response) -> Response:
    """
    Encrypts outgoing JSON response payload with AES-256-GCM when the client
    negotiated an encrypted channel via X-KS-Accept-Encrypted: AES-256-GCM.
    """
    if request.META.get('HTTP_X_KS_ACCEPT_ENCRYPTED') != 'AES-256-GCM':
        return response

    key_b64 = request.session.get('_msp_aes_key_b64')
    kid = request.session.get('_msp_aes_kid')
    if not key_b64 or not kid:
        return response

    try:
        iv = os.urandom(12)
        ts_str = str(int(time.time()))
        nonce = secrets.token_hex(12)
        aad = f"RESP|{request.path}|{ts_str}|{nonce}".encode('utf-8')
        raw_json = json.dumps(response.data, default=str).encode('utf-8')
        aesgcm = AESGCM(base64.b64decode(key_b64))
        ciphertext = aesgcm.encrypt(iv, raw_json, aad)
        response.data = {
            'iv': base64.b64encode(iv).decode('ascii'),
            'ciphertext': base64.b64encode(ciphertext).decode('ascii'),
        }
        response['X-KS-Encrypted'] = 'AES-256-GCM'
        response['X-KS-KID'] = kid
        response['X-KS-Timestamp'] = ts_str
        response['X-KS-Nonce'] = nonce
    except Exception:
        pass
    return response


class _SecurityAbortException(Exception):
    def __init__(self, response: Response):
        self.response = response


class MSPSecureAPIView(APIView):
    """
    Base APIView for all KisanSeva (FasalSetu + MSP) secure endpoints:
    - Enforces authenticated RBAC when `required_roles` is set.
    - When `require_encrypted = True`, strictly requires the session AES-256-GCM
      handshake (`X-KS-Encrypted: AES-256-GCM` & `X-KS-Accept-Encrypted: AES-256-GCM`)
      and rejects plaintext requests.
    - Transparently decrypts AES-256-GCM request payloads and encrypts responses.
    - Enforces replay protection via timestamp + nonce checks.
    """
    required_roles: set[str] | None = None
    require_encrypted: bool = False

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.msp_auth = None
        self.decrypted_payload = None

        enc_header = request.META.get('HTTP_X_KS_ENCRYPTED')
        accept_enc_header = request.META.get('HTTP_X_KS_ACCEPT_ENCRYPTED')

        if self.require_encrypted:
            if enc_header != 'AES-256-GCM' or accept_enc_header != 'AES-256-GCM':
                raise _SecurityAbortException(Response(
                    {
                        'error': 'End-to-end AES-256-GCM session encryption is mandatory. Complete /api/security/handshake/ first.',
                        'code': 'ENCRYPTION_HANDSHAKE_REQUIRED',
                    },
                    status=status.HTTP_403_FORBIDDEN,
                ))

        if enc_header == 'AES-256-GCM':
            decrypted, enc_err = decrypt_request_envelope(request)
            if enc_err:
                raise _SecurityAbortException(Response(
                    {'error': enc_err, 'code': 'ENCRYPTION_HANDSHAKE_REQUIRED'},
                    status=status.HTTP_403_FORBIDDEN,
                ))
            self.decrypted_payload = decrypted

        if self.required_roles is not None:
            record, auth_err = verify_msp_auth(request, self.required_roles)
            if auth_err:
                raise _SecurityAbortException(Response(
                    {'error': auth_err, 'code': 'AUTHENTICATION_REQUIRED'},
                    status=status.HTTP_403_FORBIDDEN if 'Forbidden' in auth_err else status.HTTP_401_UNAUTHORIZED,
                ))
            self.msp_auth = record

    def get_payload(self, request) -> dict:
        if getattr(self, 'decrypted_payload', None) is not None:
            return self.decrypted_payload
        return request.data if isinstance(request.data, dict) else {}

    def finalize_response(self, request, response, *args, **kwargs):
        response = encrypt_response_if_negotiated(request, response)
        return super().finalize_response(request, response, *args, **kwargs)

    def handle_exception(self, exc):
        if isinstance(exc, _SecurityAbortException):
            return exc.response
        return super().handle_exception(exc)


class SecurityHandshakeView(APIView):
    """
    Establishes an authenticated session + ephemeral AES-256-GCM transport key
    and CSRF token before sensitive API data is transmitted.
    """
    def get(self, request):
        kid, raw_key = get_or_create_session_cipher_key(request)
        csrf_token = get_csrf_token(request)
        auth_record = request.session.get('msp_auth')
        return Response({
            'kid': kid,
            'key_b64': base64.b64encode(raw_key).decode('ascii'),
            'csrf_token': csrf_token,
            'cipher': 'AES-256-GCM',
            'server_time': int(time.time()),
            'session_timeout_seconds': SESSION_TTL_SECONDS,
            'authenticated': bool(auth_record and int(time.time()) <= int(auth_record.get('exp', 0))),
            'actor_type': auth_record.get('actor_type') if auth_record else None,
        })


class MSPAuthLogoutView(APIView):
    """
    Terminates ONLY the MSP session and revokes its active token in distributed cache,
    leaving independent FasalSetu sessions and the user's chosen language untouched.
    """
    def post(self, request):
        record = request.session.get('msp_auth')
        if record:
            cache.delete(f"msp_active_session:{record.get('actor_type')}:{record.get('actor_id')}")
        request.session.pop('msp_auth', None)
        request.session.pop('msp_pending_farmer_id', None)
        request.session.save()
        return Response({'message': 'Logged out securely.'})
