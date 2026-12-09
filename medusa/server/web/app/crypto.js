/* Medusa Web: cliente E2EE en el navegador.
 *
 * Implementa el mismo protocolo que los clientes de escritorio y Android:
 * X3DH + Double Ratchet, sobres v2 y bóveda local cifrada
 * (scrypt + AES-256-GCM). Las claves privadas nunca salen del navegador.
 */
import { x25519, ed25519, sha256, hmac, hkdf, scrypt, randomBytes } from './vendor.js';

export { x25519, ed25519, randomBytes, scrypt };

/* ------------------------------------------------------------------ */
/* Utilidades                                                          */
/* ------------------------------------------------------------------ */

const enc = new TextEncoder();
const dec = new TextDecoder();

function b64e(bytes) {
  let s = '';
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    s += String.fromCharCode(...bytes.subarray(i, i + chunk));
  }
  return btoa(s);
}

function b64d(str) {
  const bin = atob(str);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

function concat(...arrs) {
  const len = arrs.reduce((n, a) => n + a.length, 0);
  const out = new Uint8Array(len);
  let off = 0;
  for (const a of arrs) { out.set(a, off); off += a.length; }
  return out;
}

function equals(a, b) {
  if (!a || !b || a.length !== b.length) return false;
  let r = 0;
  for (let i = 0; i < a.length; i++) r |= a[i] ^ b[i];
  return r === 0;
}

/** JSON canónico: equivale a json.dumps(sort_keys=True, separators=(",", ":")). */
function canon(v) {
  if (v === null || v === undefined) return 'null';
  if (Array.isArray(v)) return '[' + v.map(canon).join(',') + ']';
  if (typeof v === 'object') {
    return '{' + Object.keys(v).sort().map((k) => JSON.stringify(k) + ':' + canon(v[k])).join(',') + '}';
  }
  return JSON.stringify(v);
}

const now = () => Math.floor(Date.now() / 1000);
const shortId = (id) => (id || '').replace(/(\d{3})(\d{3})(\d{4})/, '$1 $2 $3');

/* ------------------------------------------------------------------ */
/* Criptografía                                                        */
/* ------------------------------------------------------------------ */

const INFO_X3DH = enc.encode('SecureMsg-X3DH-v1');
const INFO_RATCHET = enc.encode('SecureMsg-Ratchet-RK-v1');
const VAULT_AAD = enc.encode('SecureMsg-Vault-v1');
const ZERO32 = new Uint8Array(32);
const FF32 = new Uint8Array(32).fill(0xff);
const ENVELOPE_VERSION = 2;

const dh = (priv, pub) => x25519.getSharedSecret(priv, pub);
const hmacSha256 = (key, data) => hmac(sha256, key, data);
const hkdfSha256 = (ikm, salt, info, length = 32) => hkdf(sha256, ikm, salt, info, length);

async function aesGcmEncrypt(keyRaw, nonce, plaintext, ad) {
  const key = await crypto.subtle.importKey('raw', keyRaw, 'AES-GCM', false, ['encrypt']);
  const ct = await crypto.subtle.encrypt(
    { name: 'AES-GCM', iv: nonce, additionalData: ad, tagLength: 128 }, key, plaintext,
  );
  return new Uint8Array(ct);
}

async function aesGcmDecrypt(keyRaw, nonce, ciphertext, ad) {
  const key = await crypto.subtle.importKey('raw', keyRaw, 'AES-GCM', false, ['decrypt']);
  const pt = await crypto.subtle.decrypt(
    { name: 'AES-GCM', iv: nonce, additionalData: ad, tagLength: 128 }, key, ciphertext,
  );
  return new Uint8Array(pt);
}

function spkSigningData(spkId, spkPub) {
  return concat(enc.encode(`SecureMsg-SPK-v2|${spkId}|`), spkPub);
}

function verifyBundle(bundle) {
  const ok = ed25519.verify(
    b64d(bundle.spk_sig),
    spkSigningData(Number(bundle.spk_id), b64d(bundle.spk_pub)),
    b64d(bundle.identity_sign),
  );
  if (!ok) throw new Error('Firma de preclave inválida: el contacto podría estar siendo suplantado.');
}

function deriveSharedSecret(parts) {
  return hkdfSha256(concat(FF32, ...parts), ZERO32, INFO_X3DH, 32);
}

function fingerprint(...keys) {
  const hash = sha256.create();
  for (const key of keys) {
    hash.update(Uint8Array.of((key.length >>> 8) & 0xff, key.length & 0xff));
    hash.update(key);
  }
  const hex = Array.from(hash.digest().slice(0, 16), (b) => b.toString(16).padStart(2, '0')).join('').toUpperCase();
  return hex.match(/.{1,4}/g).join(' ');
}

/* ------------------------------- Ratchet ---------------------------- */

const MAX_SKIP = 1000;
const MAX_SKIPPED_TOTAL = 2000;

function kdfRk(rootKey, dhOut) {
  const out = hkdfSha256(dhOut, rootKey, INFO_RATCHET, 64);
  return [out.slice(0, 32), out.slice(32)];
}

function kdfCk(chainKey) {
  return [hmacSha256(chainKey, Uint8Array.of(1)), hmacSha256(chainKey, Uint8Array.of(2))];
}

class Ratchet {
  constructor(s) { Object.assign(this, s); }

  static initiator(shared, remotePub) {
    const dhSelf = x25519.keygen();
    const [root, ckSend] = kdfRk(shared, dh(dhSelf.secretKey, remotePub));
    return new Ratchet({
      rootKey: root,
      dhSelfPriv: dhSelf.secretKey, dhSelfPub: dhSelf.publicKey,
      dhRemotePub: remotePub,
      ckSend, ckRecv: null,
      nSend: 0, nRecv: 0, pn: 0, skipped: {},
    });
  }

  static responder(shared, ownPriv, ownPub) {
    return new Ratchet({
      rootKey: shared,
      dhSelfPriv: ownPriv, dhSelfPub: ownPub,
      dhRemotePub: null,
      ckSend: null, ckRecv: null,
      nSend: 0, nRecv: 0, pn: 0, skipped: {},
    });
  }

  async encrypt(plaintext, adBuilder) {
    if (!this.ckSend) throw new Error('No hay cadena de envío disponible.');
    const [messageKey, next] = kdfCk(this.ckSend);
    this.ckSend = next;
    const header = { dh: b64e(this.dhSelfPub), pn: this.pn, n: this.nSend };
    const ad = typeof adBuilder === 'function' ? adBuilder(header) : adBuilder;
    const nonce = randomBytes(12);
    const ciphertext = await aesGcmEncrypt(messageKey, nonce, plaintext, ad);
    this.nSend += 1;
    return { header, nonce, ciphertext };
  }

  async decrypt(header, nonce, ciphertext, ad) {
    const snapshot = this.toDict();
    try {
      const mk = this.takeMessageKey(header);
      return await aesGcmDecrypt(mk, nonce, ciphertext, ad);
    } catch (err) {
      this.restore(snapshot);
      throw err;
    }
  }

  takeMessageKey(header) {
    const key = `${header.dh}:${header.n}`;
    if (key in this.skipped) {
      const mk = this.skipped[key];
      delete this.skipped[key];
      return mk;
    }
    const remotePub = b64d(header.dh);
    if (!this.dhRemotePub || !equals(this.dhRemotePub, remotePub)) {
      this.skipMessageKeys(Number(header.pn));
      this.dhRatchet(remotePub);
    }
    this.skipMessageKeys(Number(header.n));
    if (!this.ckRecv) throw new Error('No hay cadena de recepción disponible.');
    const [mk, next] = kdfCk(this.ckRecv);
    this.ckRecv = next;
    this.nRecv += 1;
    return mk;
  }

  skipMessageKeys(until) {
    if (!this.ckRecv) {
      if (until === 0) return;
      throw new Error('Cadena de recepción inexistente.');
    }
    if (until - this.nRecv > MAX_SKIP) throw new Error('Demasiados mensajes salteados.');
    while (this.nRecv < until) {
      const [mk, next] = kdfCk(this.ckRecv);
      this.ckRecv = next;
      this.skipped[`${b64e(this.dhRemotePub)}:${this.nRecv}`] = mk;
      this.nRecv += 1;
    }
    const keys = Object.keys(this.skipped);
    while (keys.length > MAX_SKIPPED_TOTAL) delete this.skipped[keys.shift()];
  }

  dhRatchet(remotePub) {
    this.pn = this.nSend;
    this.nSend = 0;
    this.nRecv = 0;
    this.dhRemotePub = remotePub;
    let [root, ckRecv] = kdfRk(this.rootKey, dh(this.dhSelfPriv, remotePub));
    this.rootKey = root; this.ckRecv = ckRecv;
    const fresh = x25519.keygen();
    this.dhSelfPriv = fresh.secretKey;
    this.dhSelfPub = fresh.publicKey;
    [root, this.ckSend] = kdfRk(this.rootKey, dh(this.dhSelfPriv, remotePub));
    this.rootKey = root;
  }

  toDict() {
    return {
      root_key: b64e(this.rootKey),
      dh_self_priv: b64e(this.dhSelfPriv),
      dh_self_pub: b64e(this.dhSelfPub),
      dh_remote_pub: this.dhRemotePub ? b64e(this.dhRemotePub) : null,
      ck_send: this.ckSend ? b64e(this.ckSend) : null,
      ck_recv: this.ckRecv ? b64e(this.ckRecv) : null,
      n_send: this.nSend, n_recv: this.nRecv, pn: this.pn,
      skipped: Object.fromEntries(Object.entries(this.skipped).map(([k, v]) => [k, b64e(v)])),
    };
  }

  static fromDict(d) {
    return new Ratchet({
      rootKey: b64d(d.root_key),
      dhSelfPriv: b64d(d.dh_self_priv),
      dhSelfPub: b64d(d.dh_self_pub),
      dhRemotePub: d.dh_remote_pub ? b64d(d.dh_remote_pub) : null,
      ckSend: d.ck_send ? b64d(d.ck_send) : null,
      ckRecv: d.ck_recv ? b64d(d.ck_recv) : null,
      nSend: d.n_send || 0, nRecv: d.n_recv || 0, pn: d.pn || 0,
      skipped: Object.fromEntries(Object.entries(d.skipped || {}).map(([k, v]) => [k, b64d(v)])),
    });
  }

  restore(snapshot) { Object.assign(this, Ratchet.fromDict(snapshot)); }
}

/* ------------------------------ Sobres ------------------------------ */

function adBytes(sender, recipient, header, x3dh, ttl) {
  return enc.encode(canon({ v: ENVELOPE_VERSION, sender, recipient, header, x3dh, ttl }));
}

async function encryptFirst(sender, recipient, identity, bundle, text, ttl = null) {
  verifyBundle(bundle);
  const eph = x25519.keygen();
  const parts = [
    dh(identity.dhPriv, b64d(bundle.spk_pub)),
    dh(eph.secretKey, b64d(bundle.identity_dh)),
    dh(eph.secretKey, b64d(bundle.spk_pub)),
  ];
  if (bundle.otpk) parts.push(dh(eph.secretKey, b64d(bundle.otpk.pub)));
  const shared = deriveSharedSecret(parts);
  const ratchet = Ratchet.initiator(shared, b64d(bundle.spk_pub));
  const x3dh = {
    ik_dh: b64e(identity.dhPub), ik_sign: b64e(identity.signPub),
    ek: b64e(eph.publicKey),
    spk_id: Number(bundle.spk_id),
    opk_id: bundle.otpk ? Number(bundle.otpk.id) : null,
  };
  const { header, nonce, ciphertext } = await ratchet.encrypt(enc.encode(text), (h) => adBytes(sender, recipient, h, x3dh, ttl));
  const envelope = {
    v: ENVELOPE_VERSION, type: 'prekey', sender, recipient,
    header, x3dh, ttl,
    nonce: b64e(nonce), ciphertext: b64e(ciphertext),
  };
  return { envelope, ratchet };
}

async function encryptNext(sender, recipient, ratchet, text, ttl = null) {
  const { header, nonce, ciphertext } = await ratchet.encrypt(enc.encode(text), (h) => adBytes(sender, recipient, h, null, ttl));
  return {
    v: ENVELOPE_VERSION, type: 'normal', sender, recipient,
    header, x3dh: null, ttl,
    nonce: b64e(nonce), ciphertext: b64e(ciphertext),
  };
}

async function decryptFirst(envelope, identity, spk, otpk) {
  const info = envelope.x3dh;
  if (!info) throw new Error('Falta el bloque X3DH.');
  if (Number(info.spk_id) !== spk.id) throw new Error('La preclave firmada usada ya no está disponible.');
  if (info.opk_id != null && (!otpk || otpk.id !== Number(info.opk_id))) throw new Error('Falta la preclave de un solo uso indicada.');
  const parts = [
    dh(spk.priv, b64d(info.ik_dh)),
    dh(identity.dhPriv, b64d(info.ek)),
    dh(spk.priv, b64d(info.ek)),
  ];
  if (otpk) parts.push(dh(otpk.priv, b64d(info.ek)));
  const shared = deriveSharedSecret(parts);
  const ratchet = Ratchet.responder(shared, spk.priv, spk.pub);
  const text = await decryptExisting(envelope, ratchet);
  return { text, ratchet, identityPair: [b64d(info.ik_dh), b64d(info.ik_sign)] };
}

async function decryptExisting(envelope, ratchet) {
  const ad = adBytes(envelope.sender, envelope.recipient, envelope.header, envelope.x3dh ?? null, envelope.ttl ?? null);
  const raw = await ratchet.decrypt(envelope.header, b64d(envelope.nonce), b64d(envelope.ciphertext), ad);
  return dec.decode(raw);
}

export { enc, dec, b64e, b64d, concat, equals, canon, now, shortId, dh, hmacSha256, hkdfSha256, aesGcmEncrypt, aesGcmDecrypt, spkSigningData, verifyBundle, deriveSharedSecret, fingerprint, Ratchet, ENVELOPE_VERSION, adBytes, encryptFirst, encryptNext, decryptFirst, decryptExisting };
