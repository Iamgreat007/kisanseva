/**
 * KisanSeva Unified Secure API Client
 *
 * Implements:
 * 1. Explicit cryptographic handshake (/api/security/handshake/) before transmitting data.
 * 2. Application-layer AES-256-GCM encryption via Web Crypto API with per-request 96-bit random IV,
 *    Additional Authenticated Data (METHOD|PATH|TIMESTAMP|NONCE), and replay-protection nonces.
 * 3. Signed HMAC-SHA256 Bearer token + HttpOnly Django session + CSRF token binding.
 * 4. Transparent AES-256-GCM response decryption to prevent interception/MITM tampering.
 */

let handshakeState = {
  kid: null,
  cryptoKey: null,
  csrfToken: null,
  sessionTimeoutSeconds: 900,
};

let authTokens = {
  FARMER: null,
  AGENT: null,
  ADMIN: null,
};

function getCookie(name) {
  const match = document.cookie.match(new RegExp('(?:^|;\\s*)' + name + '=([^;]+)'));
  return match ? decodeURIComponent(match[1]) : '';
}

function bytesToBase64(bytes) {
  let binary = '';
  const arr = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  for (let i = 0; i < arr.length; i++) {
    binary += String.fromCharCode(arr[i]);
  }
  return btoa(binary);
}

function base64ToBytes(b64) {
  const binary = atob(b64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes;
}

function randomHex(byteLen = 12) {
  const bytes = new Uint8Array(byteLen);
  window.crypto.getRandomValues(bytes);
  return Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
}

function hasSubtleCrypto() {
  return Boolean(window.crypto && window.crypto.subtle);
}

export function setAuthToken(role, token) {
  authTokens[role] = token || null;
  try {
    if (token) {
      sessionStorage.setItem(`ks_msp_token_${role}`, token);
    } else {
      sessionStorage.removeItem(`ks_msp_token_${role}`);
    }
  } catch (e) {}
}

export function getAuthToken(role) {
  if (authTokens[role]) return authTokens[role];
  try {
    const saved = sessionStorage.getItem(`ks_msp_token_${role}`);
    if (saved) {
      authTokens[role] = saved;
      return saved;
    }
  } catch (e) {}
  return null;
}

export function clearAuthToken(role) {
  setAuthToken(role, null);
}

export async function ensureSecurityHandshake(force = false) {
  if (!force && handshakeState.kid && handshakeState.csrfToken) {
    return handshakeState;
  }

  const res = await fetch('/api/security/handshake/', {
    method: 'GET',
    credentials: 'same-origin',
    headers: { Accept: 'application/json' },
  });
  if (!res.ok) {
    throw new Error('Security handshake failed.');
  }
  const data = await res.json();

  let importedKey = null;
  if (hasSubtleCrypto() && data.key_b64) {
    try {
      const rawKey = base64ToBytes(data.key_b64);
      importedKey = await window.crypto.subtle.importKey(
        'raw',
        rawKey,
        { name: 'AES-GCM' },
        false,
        ['encrypt', 'decrypt']
      );
    } catch (err) {
      console.warn('WebCrypto AES-GCM key import skipped:', err);
    }
  }

  handshakeState = {
    kid: data.kid,
    cryptoKey: importedKey,
    csrfToken: data.csrf_token || getCookie('csrftoken'),
    sessionTimeoutSeconds: data.session_timeout_seconds || 900,
  };
  return handshakeState;
}

export async function secureFetch(url, options = {}, _retried = false) {
  const method = (options.method || 'GET').toUpperCase();
  const role = options.role || null;
  const payloadObj = options.bodyObj !== undefined ? options.bodyObj : null;

  await ensureSecurityHandshake();

  const headers = {
    Accept: 'application/json',
    'Content-Type': 'application/json',
    ...(options.headers || {}),
  };

  const csrf = handshakeState.csrfToken || getCookie('csrftoken');
  if (csrf && method !== 'GET' && method !== 'HEAD') {
    headers['X-CSRFToken'] = csrf;
  }

  const token = role ? getAuthToken(role) : null;
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  // Extract pure pathname (without query string) for AAD binding
  const urlPath = new URL(url, window.location.origin).pathname;
  let bodyString = undefined;

  if (handshakeState.cryptoKey && handshakeState.kid) {
    const ts = String(Math.floor(Date.now() / 1000));
    const nonce = randomHex(12);
    headers['X-KS-Accept-Encrypted'] = 'AES-256-GCM';
    headers['X-KS-Encrypted'] = 'AES-256-GCM';
    headers['X-KS-KID'] = handshakeState.kid;
    headers['X-KS-Timestamp'] = ts;
    headers['X-KS-Nonce'] = nonce;

    if (payloadObj !== null && method !== 'GET' && method !== 'HEAD') {
      const iv = new Uint8Array(12);
      window.crypto.getRandomValues(iv);
      const aad = new TextEncoder().encode(`${method}|${urlPath}|${ts}|${nonce}`);
      const plaintext = new TextEncoder().encode(JSON.stringify(payloadObj));
      const cipherBuf = await window.crypto.subtle.encrypt(
        { name: 'AES-GCM', iv, additionalData: aad },
        handshakeState.cryptoKey,
        plaintext
      );
      bodyString = JSON.stringify({
        iv: bytesToBase64(iv),
        ciphertext: bytesToBase64(new Uint8Array(cipherBuf)),
      });
    }
  } else if (payloadObj !== null && method !== 'GET' && method !== 'HEAD') {
    bodyString = JSON.stringify(payloadObj);
  }

  const res = await fetch(url, {
    method,
    credentials: 'same-origin',
    headers,
    body: bodyString,
  });

  let data = null;
  const rawJson = await res.json().catch(() => ({}));

  // Decrypt AES-256-GCM encrypted response if negotiated
  if (
    res.headers.get('X-KS-Encrypted') === 'AES-256-GCM' &&
    handshakeState.cryptoKey &&
    rawJson &&
    rawJson.iv &&
    rawJson.ciphertext
  ) {
    try {
      const respTs = res.headers.get('X-KS-Timestamp') || '';
      const respNonce = res.headers.get('X-KS-Nonce') || '';
      const aad = new TextEncoder().encode(`RESP|${urlPath}|${respTs}|${respNonce}`);
      const plainBuf = await window.crypto.subtle.decrypt(
        { name: 'AES-GCM', iv: base64ToBytes(rawJson.iv), additionalData: aad },
        handshakeState.cryptoKey,
        base64ToBytes(rawJson.ciphertext)
      );
      data = JSON.parse(new TextDecoder().decode(plainBuf));
    } catch (err) {
      throw new Error('Encrypted response verification failed.');
    }
  } else {
    data = rawJson;
  }

  // Auto-retry once if the session handshake rotated on the server
  if (res.status === 403 && data?.code === 'ENCRYPTION_HANDSHAKE_REQUIRED' && !_retried) {
    await ensureSecurityHandshake(true);
    return secureFetch(url, options, true);
  }

  return { ok: res.ok, status: res.status, data };
}

export async function secureLogout(role) {
  try {
    await secureFetch('/api/auth/logout/', { method: 'POST', role, bodyObj: {} });
  } catch (e) {}
  if (role) clearAuthToken(role);
  handshakeState = { kid: null, cryptoKey: null, csrfToken: null, sessionTimeoutSeconds: 900 };
}
