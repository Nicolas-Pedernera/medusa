import { b64e, b64d, enc, dec, now, shortId, fingerprint, Ratchet, spkSigningData, encryptFirst, encryptNext, decryptFirst, decryptExisting, aesGcmEncrypt, aesGcmDecrypt, x25519, ed25519, randomBytes, scrypt } from './crypto.js';

/* ------------------------------------------------------------------ */
/* Bóveda local (localStorage cifrado)                                  */
/* ------------------------------------------------------------------ */

const KDF = { n: 16384, r: 8, p: 1 };

async function deriveVaultKey(password, salt) {
  return scrypt(enc.encode(password), salt, { N: KDF.n, r: KDF.r, p: KDF.p, dkLen: 32 });
}

const Vault = {
  key(userId) { return `medusa.vault.${userId}`; },
  exists(userId) { return localStorage.getItem(this.key(userId)) !== null; },

  async unlock(userId, password) {
    const raw = localStorage.getItem(this.key(userId));
    if (!raw) throw new Error('Esta cuenta no existe en este navegador.');
    const stored = JSON.parse(raw);
    const salt = b64d(stored.kdf.salt);
    const key = await deriveVaultKey(password, salt);
    let data;
    try {
      const pt = await aesGcmDecrypt(key, b64d(stored.nonce), b64d(stored.ciphertext), VAULT_AAD);
      data = JSON.parse(dec.decode(pt));
    } catch {
      throw new Error('Contraseña incorrecta o bóveda dañada.');
    }
    return { data, key, salt };
  },

  async create(userId, password, data) {
    const salt = randomBytes(16);
    const key = await deriveVaultKey(password, salt);
    await this.write(userId, key, salt, data);
    return { key, salt };
  },

  async write(userId, key, salt, data) {
    const nonce = randomBytes(12);
    const ct = await aesGcmEncrypt(key, nonce, enc.encode(JSON.stringify(data)), VAULT_AAD);
    localStorage.setItem(this.key(userId), JSON.stringify({
      version: 1,
      kdf: { salt: b64e(salt), n: KDF.n, r: KDF.r, p: KDF.p },
      nonce: b64e(nonce),
      ciphertext: b64e(ct),
    }));
  },
};

/* ------------------------------------------------------------------ */
/* Estado de la app                                                    */
/* ------------------------------------------------------------------ */

const S = {
  userId: null,
  token: null,
  password: null,
  vaultKey: null,
  vaultSalt: null,
  identity: null, // {dhPriv, dhPub, signPriv, signPub}
  spk: null,      // {id, priv, pub, sig}
  otpks: [],      // [{id, priv, pub}]
  nextOtpkId: 1,
  peers: {},      // {peer: {identityDh, identitySign, fingerprint, firstSeen}}
  sessions: {},   // {peer: ratchetDict}
  messages: {},   // {peer: [{id, mine, text, ts}]}
  activePeer: null,
  online: new Set(),
  ws: null,
  reconnectTimer: null,
  msgCounter: 0,
  extra: null,
  vaultVersion: 0,
};

const SESSION_KEY = 'medusa.session';
const VAULT_AAD = enc.encode('SecureMsg-Vault-v1');

function vaultData() {
  // Mismo esquema que el cliente de escritorio: la bóveda se puede mover
  // entre la web y el escritorio sin perder nada.
  const base = S.extra ? { ...S.extra } : {
    contacts: [], seen_ids: [], nickname: '', aliases: {}, peer_names: {},
    avatar: null, peer_avatars: {},
    settings: {
      auto_destruct: false, auto_destruct_seconds: 60, show_online: true,
      delivery_receipts: true, read_receipts: true,
    },
  };
  base.user_id = S.userId;
  base.vault_version = S.vaultVersion;
  base.identity = {
    dh_priv: b64e(S.identity.dhPriv), dh_pub: b64e(S.identity.dhPub),
    sign_priv: b64e(S.identity.signPriv), sign_pub: b64e(S.identity.signPub),
  };
  base.signed_prekey = { id: S.spk.id, priv: b64e(S.spk.priv), pub: b64e(S.spk.pub), sig: b64e(S.spk.sig) };
  base.otpks = S.otpks.map((k) => ({ id: k.id, priv: b64e(k.priv), pub: b64e(k.pub) }));
  base.next_otpk_id = S.nextOtpkId;
  base.peers = Object.fromEntries(Object.entries(S.peers).map(([peer, p]) => [peer, {
    identity_dh: p.identityDh, identity_sign: p.identitySign,
    fingerprint: p.fingerprint, first_seen: p.firstSeen,
  }]));
  base.sessions = S.sessions;
  base.messages = Object.fromEntries(Object.entries(S.messages).map(([peer, list]) => [peer,
    list.map((m) => {
      const out = {
        id: m.id, from: m.mine ? S.userId : peer, text: m.text, ts: m.ts,
        mine: !!m.mine, expires_at: m.expiresAt ?? null,
      };
      if (m.kind) out.kind = m.kind;
      if (m.media) out.media = m.media;
      return out;
    }),
  ]));
  return base;
}

function loadVault(data) {
  S.vaultVersion = Number(data.vault_version || 0);
  S.identity = {
    dhPriv: b64d(data.identity.dh_priv), dhPub: b64d(data.identity.dh_pub),
    signPriv: b64d(data.identity.sign_priv), signPub: b64d(data.identity.sign_pub),
  };
  const spk = data.signed_prekey || data.spk;
  S.spk = { id: Number(spk.id), priv: b64d(spk.priv), pub: b64d(spk.pub), sig: b64d(spk.sig) };
  S.otpks = (data.otpks || []).map((k) => ({ id: Number(k.id), priv: b64d(k.priv), pub: b64d(k.pub) }));
  S.nextOtpkId = Number(data.next_otpk_id || 1);
  S.peers = Object.fromEntries(Object.entries(data.peers || {}).map(([peer, p]) => [peer, {
    identityDh: p.identityDh ?? p.identity_dh ?? '',
    identitySign: p.identitySign ?? p.identity_sign ?? '',
    fingerprint: p.fingerprint || '',
    firstSeen: p.firstSeen ?? p.first_seen ?? 0,
  }]));
  S.sessions = data.sessions || {};
  S.messages = Object.fromEntries(Object.entries(data.messages || {}).map(([peer, list]) => [peer,
    (list || []).map((m) => ({
      id: m.id, mine: !!m.mine, text: m.text || '', ts: m.ts,
      kind: m.kind, media: m.media, expiresAt: m.expires_at ?? m.expiresAt ?? null,
    })),
  ]));
  // Guardamos lo que no manejamos (apodo, contactos, ajustes, avatar...) para
  // devolverlo intacto al exportar.
  S.extra = { ...data };
  for (const key of ['user_id', 'identity', 'signed_prekey', 'spk', 'otpks', 'next_otpk_id', 'peers', 'sessions', 'messages']) {
    delete S.extra[key];
  }
}

async function persist() {
  if (!S.userId || !S.vaultKey) return;
  await Vault.write(S.userId, S.vaultKey, S.vaultSalt, vaultData());
  await uploadVault();
}

/** Sube la copia cifrada al servidor (automático, sin intervención del usuario). */
async function uploadVault() {
  if (!S.token) return;
  try {
    const blob = localStorage.getItem(Vault.key(S.userId));
    const res = await api('/api/vault', {
      method: 'PUT', token: S.token,
      body: { version: S.vaultVersion, blob },
    });
    S.vaultVersion = res.version;
    await Vault.write(S.userId, S.vaultKey, S.vaultSalt, vaultData());
  } catch (err) {
    if (String(err.message).includes('cambió')) {
      toast('Otra app modificó esta cuenta. Recargá la página para continuar.', true);
    }
  }
}

async function fetchRemoteVault(token) {
  try {
    return await api('/api/vault', { token });
  } catch (err) {
    if (/404|no hay bóveda/.test(err.message)) return null;
    throw err;
  }
}

/* ------------------------------------------------------------------ */
/* API                                                                 */
/* ------------------------------------------------------------------ */

async function api(path, { method = 'GET', body, token } = {}) {
  const headers = {};
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (token) headers.Authorization = `Bearer ${token}`;
  const res = await fetch(path, { method, headers, body: body !== undefined ? JSON.stringify(body) : undefined });
  if (!res.ok) {
    let detail = `Error ${res.status}`;
    try { detail = (await res.json()).detail || detail; } catch { /* sin cuerpo */ }
    throw new Error(detail);
  }
  if (res.status === 204) return null;
  return res.json();
}

/* ------------------------------------------------------------------ */
/* Cuenta                                                              */
/* ------------------------------------------------------------------ */

function newBundle(count = 20) {
  const dhKeys = x25519.keygen();
  const signKeys = ed25519.keygen();
  const spkKeys = x25519.keygen();
  const spkId = 1;
  const spkSig = ed25519.sign(spkSigningData(spkId, spkKeys.publicKey), signKeys.secretKey);
  const otpks = [];
  for (let i = 0; i < count; i++) {
    const k = x25519.keygen();
    otpks.push({ id: i + 1, priv: k.secretKey, pub: k.publicKey });
  }
  return {
    identity: { dhPriv: dhKeys.secretKey, dhPub: dhKeys.publicKey, signPriv: signKeys.secretKey, signPub: signKeys.publicKey },
    spk: { id: spkId, priv: spkKeys.secretKey, pub: spkKeys.publicKey, sig: spkSig },
    otpks,
    nextOtpkId: count + 1,
  };
}

function bundlePayload(identity, spk, otpks) {
  return {
    identity_dh: b64e(identity.dhPub),
    identity_sign: b64e(identity.signPub),
    spk_id: spk.id,
    spk_pub: b64e(spk.pub),
    spk_sig: b64e(spk.sig),
    otpks: otpks.map((k) => ({ id: k.id, pub: b64e(k.pub) })),
  };
}

async function registerAccount(password) {
  const { identity, spk, otpks, nextOtpkId } = newBundle();
  const res = await api('/api/register', {
    method: 'POST',
    body: { password, bundle: bundlePayload(identity, spk, otpks) },
  });
  S.userId = res.user_id;
  S.token = res.token;
  S.password = password;
  S.identity = identity;
  S.spk = spk;
  S.otpks = otpks;
  S.nextOtpkId = nextOtpkId;
  S.peers = {}; S.sessions = {}; S.messages = {};
  S.vaultVersion = 0;
  const { key, salt } = await Vault.create(S.userId, password, vaultData());
  S.vaultKey = key; S.vaultSalt = salt;
  localStorage.setItem(SESSION_KEY, JSON.stringify({ user_id: S.userId, token: S.token }));
  await persist(); // publica la copia cifrada inicial en el servidor
  enterApp();
}

async function loginAccount(userId, password) {
  const res = await api('/api/login', { method: 'POST', body: { user_id: userId, password } });
  let data = null;
  let key = null;
  let salt = null;
  if (Vault.exists(userId)) {
    ({ data, key, salt } = await Vault.unlock(userId, password));
  }
  const remote = await fetchRemoteVault(res.token);
  const localVersion = data ? Number(data.vault_version || 0) : 0;

  if (remote && (!data || Number(remote.version) > localVersion)) {
    // La copia del servidor es más nueva: se abre sola, sin pedir nada.
    const stored = JSON.parse(remote.blob);
    salt = b64d(stored.kdf.salt);
    key = await deriveVaultKey(password, salt);
    try {
      data = JSON.parse(dec.decode(await aesGcmDecrypt(key, b64d(stored.nonce), b64d(stored.ciphertext), VAULT_AAD)));
    } catch {
      throw new Error('La bóveda sincronizada no se pudo abrir con esa contraseña.');
    }
    data.vault_version = Number(remote.version);
    await Vault.write(userId, key, salt, data);
  } else if (!data) {
    throw new Error('Esta cuenta todavía no sincronizó su bóveda. Abrilá una vez desde el dispositivo donde la creaste.');
  } else if (remote && localVersion > Number(remote.version)) {
    // La copia local es más nueva: se publica.
    const pushed = await api('/api/vault', {
      method: 'PUT', token: res.token,
      body: { version: Number(remote.version), blob: localStorage.getItem(Vault.key(userId)) },
    });
    data.vault_version = pushed.version;
    await Vault.write(userId, key, salt, data);
  }

  S.userId = res.user_id;
  S.token = res.token;
  S.password = password;
  S.vaultKey = key;
  S.vaultSalt = salt;
  loadVault(data);
  localStorage.setItem(SESSION_KEY, JSON.stringify({ user_id: S.userId, token: S.token }));
  enterApp();
}

/** Abre en este navegador una bóveda exportada desde otro cliente (escritorio). */
async function importVaultFile(file, password, typedId) {
  let stored;
  try { stored = JSON.parse(await file.text()); }
  catch { throw new Error('El archivo no es una bóveda válida.'); }
  if (!stored.kdf || !stored.nonce || !stored.ciphertext) throw new Error('El archivo no es una bóveda de Medusa.');

  const salt = b64d(stored.kdf.salt);
  const key = await deriveVaultKey(password, salt);
  let data;
  try {
    data = JSON.parse(dec.decode(await aesGcmDecrypt(key, b64d(stored.nonce), b64d(stored.ciphertext), VAULT_AAD)));
  } catch { throw new Error('Contraseña incorrecta o bóveda dañada.'); }

  const userId = String(data.user_id || typedId || '').trim();
  if (!/^\d{9,10}$/.test(userId)) throw new Error('La bóveda no tiene un ID de usuario válido.');
  if (typedId && typedId !== userId) throw new Error(`La bóveda pertenece al ID ${userId}, no a ${typedId}.`);

  const res = await api('/api/login', { method: 'POST', body: { user_id: userId, password } });
  S.userId = userId;
  S.token = res.token;
  S.password = password;
  S.vaultKey = key;
  S.vaultSalt = salt;
  loadVault(data);
  await Vault.write(userId, key, salt, vaultData());
  localStorage.setItem(SESSION_KEY, JSON.stringify({ user_id: userId, token: S.token }));
  enterApp();
  toast('Bóveda importada. Usá una sola app a la vez con esta cuenta.');
}

async function logout() {
  if (S.ws) { try { S.ws.close(); } catch { /* ya cerrado */ } }
  if (S.reconnectTimer) clearTimeout(S.reconnectTimer);
  S.ws = null;
  localStorage.removeItem(SESSION_KEY);
  location.reload();
}

/* ------------------------------------------------------------------ */
/* Contactos y mensajes                                                */
/* ------------------------------------------------------------------ */

function upsertPeer(peer, identityDh, identitySign) {
  const fp = fingerprint(identityDh, identitySign);
  const known = S.peers[peer];
  if (known && (known.identityDh !== b64e(identityDh) || known.identitySign !== b64e(identitySign))) {
    return { changed: true, fingerprint: fp };
  }
  if (!known) {
    S.peers[peer] = {
      identityDh: b64e(identityDh), identitySign: b64e(identitySign),
      fingerprint: fp, firstSeen: now(),
    };
  }
  return { changed: false, fingerprint: fp };
}

function addMessage(peer, message) {
  const list = (S.messages[peer] ||= []);
  if (message.id != null && list.some((m) => m.id === message.id && m.mine === message.mine)) return false;
  list.push(message);
  if (list.length > 500) list.shift();
  return true;
}

/** El payload de texto viaja como JSON, igual que en escritorio y Android. */
function chatPayload(text) {
  return JSON.stringify({ text, nick: '' });
}

function parsePayload(raw) {
  try {
    const parsed = JSON.parse(raw);
    if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) {
      if (parsed.receipt) {
        return { receipt: true, ids: (parsed.ids || []).map(Number), read: !!parsed.read };
      }
      let text = typeof parsed.text === 'string' ? parsed.text : '';
      if (!text && parsed.media) text = `📎 ${parsed.media.kind || 'adjunto'}`;
      return { text };
    }
  } catch { /* payload de texto plano */ }
  return { text: String(raw) };
}

async function sendMessage(peer, text) {
  let envelope;
  if (!S.sessions[peer]) {
    const bundle = await api(`/api/bundle/${peer}`, { token: S.token });
    const first = await encryptFirst(S.userId, peer, S.identity, bundle, chatPayload(text));
    envelope = first.envelope;
    S.sessions[peer] = first.ratchet.toDict();
    if (!S.peers[peer]) {
      S.peers[peer] = { identityDh: bundle.identity_dh, identitySign: bundle.identity_sign, fingerprint: fingerprint(b64d(bundle.identity_dh), b64d(bundle.identity_sign)), firstSeen: now() };
    }
  } else {
    const ratchet = Ratchet.fromDict(S.sessions[peer]);
    envelope = await encryptNext(S.userId, peer, ratchet, chatPayload(text));
    S.sessions[peer] = ratchet.toDict();
  }
  const res = await api('/api/send', { method: 'POST', token: S.token, body: { to: peer, envelope } });
  addMessage(peer, { id: res.id, mine: true, text, ts: res.ts || now() });
  await persist();
  renderChatList();
  renderMessages();
}

async function receiveEnvelope(from, envelope, serverId) {
  let raw;
  if (envelope.type === 'prekey') {
    const opkId = envelope.x3dh?.opk_id;
    const otpk = opkId != null ? S.otpks.find((k) => k.id === Number(opkId)) : null;
    const result = await decryptFirst(envelope, S.identity, S.spk, otpk);
    raw = result.text;
    const tofu = upsertPeer(from, result.identityPair[0], result.identityPair[1]);
    if (tofu.changed) {
      toast(`⚠ La identidad de ${from} cambió. Posible interceptación.`, true);
      return;
    }
    if (otpk) S.otpks = S.otpks.filter((k) => k.id !== otpk.id);
    S.sessions[from] = result.ratchet.toDict();
    await maybeReplenishPrekeys();
  } else {
    if (!S.sessions[from]) {
      toast('Mensaje de una sesión desconocida.', true);
      return;
    }
    const ratchet = Ratchet.fromDict(S.sessions[from]);
    raw = await decryptExisting(envelope, ratchet);
    S.sessions[from] = ratchet.toDict();
  }
  const payload = parsePayload(raw);
  if (payload.receipt) {
    let changed = false;
    for (const m of S.messages[from] || []) {
      if (m.mine && payload.ids.includes(m.id)) { m.read = payload.read || m.read; changed = true; }
    }
    if (changed) { await persist(); if (S.activePeer === from) renderMessages(); }
    return;
  }
  if (!payload.text) return;
  addMessage(from, { id: serverId ?? ++S.msgCounter, mine: false, text: payload.text, ts: now() });
  await persist();
  renderChatList();
  if (S.activePeer === from) renderMessages();
}

async function maybeReplenishPrekeys() {
  if (S.otpks.length >= 5) return;
  const fresh = [];
  for (let i = 0; i < 10; i++) {
    const k = x25519.keygen();
    fresh.push({ id: S.nextOtpkId++, priv: k.secretKey, pub: k.publicKey });
  }
  await api('/api/prekeys', {
    method: 'POST', token: S.token,
    body: { otpks: fresh.map((k) => ({ id: k.id, pub: b64e(k.pub) })) },
  });
  S.otpks.push(...fresh);
}

/* ------------------------------------------------------------------ */
/* WebSocket                                                           */
/* ------------------------------------------------------------------ */

function connectWs() {
  if (!S.token) return;
  const proto = location.protocol === 'https:' ? 'wss' : 'ws';
  const ws = new WebSocket(`${proto}://${location.host}/ws?token=${encodeURIComponent(S.token)}`);
  S.ws = ws;
  ws.onopen = () => { setConn(true); };
  ws.onclose = () => {
    setConn(false);
    if (S.token) S.reconnectTimer = setTimeout(connectWs, 3000);
  };
  ws.onmessage = async (ev) => {
    let msg;
    try { msg = JSON.parse(ev.data); } catch { return; }
    if (msg.type === 'message') {
      try { await receiveEnvelope(msg.from, msg.envelope, msg.id); }
      catch (err) { toast(`No se pudo descifrar el mensaje: ${err.message}`, true); }
    } else if (msg.type === 'presence') {
      if (msg.online) S.online.add(msg.user); else S.online.delete(msg.user);
      renderPresence();
    }
  };
  const ping = setInterval(() => {
    if (ws.readyState === WebSocket.OPEN) ws.send('ping');
    else clearInterval(ping);
  }, 25000);
}

function setConn(ok) {
  const el = document.getElementById('conn');
  if (el) el.classList.toggle('online', ok);
}

/* ------------------------------------------------------------------ */
/* UI                                                                  */
/* ------------------------------------------------------------------ */

const $ = (id) => document.getElementById(id);

let toastTimer = null;
function toast(text, isError = false) {
  const el = $('toast');
  el.textContent = text;
  el.hidden = false;
  el.classList.toggle('error', isError);
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.hidden = true; }, 4500);
}

function enterApp() {
  $('auth').hidden = true;
  $('app').hidden = false;
  $('my-id').textContent = shortId(S.userId);
  renderChatList();
  connectWs();
}

function peerLabel(peer) {
  return shortId(peer);
}

function renderChatList() {
  const list = $('chat-list');
  const peers = new Set([...Object.keys(S.messages), ...Object.keys(S.peers)]);
  const rows = [...peers].map((peer) => {
    const msgs = S.messages[peer] || [];
    const last = msgs[msgs.length - 1];
    return { peer, last, ts: last ? last.ts : 0 };
  }).sort((a, b) => b.ts - a.ts);
  list.innerHTML = '';
  if (!rows.length) {
    list.innerHTML = '<p class="hint">Todavía no hay conversaciones. Agregá un contacto por su ID.</p>';
    return;
  }
  for (const row of rows) {
    const btn = document.createElement('button');
    btn.className = 'chat-row' + (row.peer === S.activePeer ? ' active' : '');
    const preview = row.last ? row.last.text.slice(0, 40) : 'Sin mensajes';
    btn.innerHTML = `<span class="avatar">${row.peer.slice(-2)}</span>
      <span class="chat-meta"><strong>${peerLabel(row.peer)}</strong><small>${escapeHtml(preview)}</small></span>`;
    btn.onclick = () => openChat(row.peer);
    list.appendChild(btn);
  }
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

function openChat(peer) {
  S.activePeer = peer;
  $('empty').hidden = true;
  $('chat-view').hidden = false;
  $('peer-name').textContent = peerLabel(peer);
  $('peer-id').textContent = `ID ${peer}`;
  document.body.classList.add('chat-open');
  renderMessages();
  renderChatList();
  renderPresence();
  $('msg-input').focus();
}

function renderMessages() {
  const box = $('messages');
  if (!S.activePeer) return;
  box.innerHTML = '';
  for (const m of S.messages[S.activePeer] || []) {
    const div = document.createElement('div');
    div.className = 'bubble ' + (m.mine ? 'mine' : 'theirs');
    div.innerHTML = `<p>${escapeHtml(m.text)}</p><time>${formatTime(m.ts)}</time>`;
    box.appendChild(div);
  }
  box.scrollTop = box.scrollHeight;
}

function formatTime(ts) {
  return new Date(ts * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

function renderPresence() {
  const dot = $('peer-dot');
  if (!dot) return;
  dot.classList.toggle('online', S.activePeer ? S.online.has(S.activePeer) : false);
}

function showFingerprint() {
  if (!S.activePeer) return;
  const peer = S.peers[S.activePeer];
  const fp = peer ? peer.fingerprint : 'Se conocerá al intercambiar el primer mensaje.';
  toast(`Huella de ${S.activePeer}: ${fp}`);
}

/* ------------------------------------------------------------------ */
/* Eventos                                                             */
/* ------------------------------------------------------------------ */

function setupEvents() {
  const tabRegister = $('tab-register');
  const tabLogin = $('tab-login');
  const formRegister = $('form-register');
  const formLogin = $('form-login');
  const authError = $('auth-error');

  function setTab(login) {
    tabRegister.classList.toggle('active', !login);
    tabLogin.classList.toggle('active', login);
    formRegister.hidden = login;
    formLogin.hidden = !login;
    authError.textContent = '';
  }
  tabRegister.onclick = () => setTab(false);
  tabLogin.onclick = () => setTab(true);

  formRegister.onsubmit = async (ev) => {
    ev.preventDefault();
    authError.textContent = '';
    const fd = new FormData(formRegister);
    const password = fd.get('password');
    if (password !== fd.get('password2')) { authError.textContent = 'Las contraseñas no coinciden.'; return; }
    if (String(password).length < 8) { authError.textContent = 'Mínimo 8 caracteres.'; return; }
    try {
      await registerAccount(String(password));
    } catch (err) { authError.textContent = err.message; }
  };

  formLogin.onsubmit = async (ev) => {
    ev.preventDefault();
    authError.textContent = '';
    const fd = new FormData(formLogin);
    const password = String(fd.get('password'));
    const typedId = String(fd.get('user_id')).trim();
    const file = fd.get('vault');
    try {
      if (file && file.size) {
        await importVaultFile(file, password, typedId);
      } else {
        await loginAccount(typedId, password);
      }
    } catch (err) { authError.textContent = err.message; }
  };

  $('btn-copy-id').onclick = async () => {
    try { await navigator.clipboard.writeText(S.userId); toast('ID copiado.'); }
    catch { toast(`Tu ID: ${S.userId}`); }
  };

  $('btn-logout').onclick = logout;

  $('btn-export').onclick = async () => {
    try {
      const nonce = randomBytes(12);
      const ct = await aesGcmEncrypt(S.vaultKey, nonce, enc.encode(JSON.stringify(vaultData())), VAULT_AAD);
      const payload = {
        version: 1,
        kdf: { salt: b64e(S.vaultSalt), n: 16384, r: 8, p: 1 },
        nonce: b64e(nonce),
        ciphertext: b64e(ct),
      };
      const url = URL.createObjectURL(new Blob([JSON.stringify(payload)], { type: 'application/json' }));
      const a = document.createElement('a');
      a.href = url;
      a.download = `${S.userId}.vault.json`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      toast('Bóveda exportada. Guardala en un lugar seguro.');
    } catch (err) { toast(`No se pudo exportar: ${err.message}`, true); }
  };
  $('btn-back').onclick = () => {
    document.body.classList.remove('chat-open');
    S.activePeer = null;
    $('chat-view').hidden = true;
    $('empty').hidden = false;
    renderChatList();
  };
  $('btn-fingerprint').onclick = showFingerprint;

  $('form-add').onsubmit = async (ev) => {
    ev.preventDefault();
    const id = $('add-id').value.trim();
    if (!/^\d{9,10}$/.test(id)) { toast('El ID debe tener 9 o 10 dígitos.', true); return; }
    if (id === S.userId) { toast('Ese es tu propio ID.', true); return; }
    try {
      await api(`/api/users/${id}`, { token: S.token });
      S.peers[id] ||= { identityDh: '', identitySign: '', fingerprint: '', firstSeen: now() };
      $('add-id').value = '';
      openChat(id);
    } catch (err) { toast(err.message, true); }
  };

  $('form-send').onsubmit = async (ev) => {
    ev.preventDefault();
    const input = $('msg-input');
    const text = input.value.trim();
    if (!text || !S.activePeer) return;
    input.value = '';
    try { await sendMessage(S.activePeer, text); }
    catch (err) { toast(`No se pudo enviar: ${err.message}`, true); input.value = text; }
  };
}

async function restoreSession() {
  const raw = localStorage.getItem(SESSION_KEY);
  if (!raw) return false;
  try {
    const saved = JSON.parse(raw);
    if (!saved.user_id || !saved.token || !Vault.exists(saved.user_id)) return false;
    // La bóveda está cifrada: hace falta la contraseña para abrirla.
    $('auth').hidden = false;
    $('tab-login').click();
    $('form-login').querySelector('[name=user_id]').value = saved.user_id;
    $('form-login').querySelector('[name=password]').focus();
  } catch { /* sesión inválida */ }
  return false;
}

setupEvents();
restoreSession();
