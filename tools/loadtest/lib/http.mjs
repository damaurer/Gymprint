// Kleiner HTTP-Client mit Cookies je Host (#126): genug für die Anmeldung über den Backend-for-Frontend und die
// Aufrufe der App. Weiterleitungen folgt er selbst, damit er die Cookies jedes Schritts mitnimmt.

export class Session {
  /** @param {string} base Adresse der App, z. B. https://staging.gymprint.app */
  constructor(base, cookies = {}) {
    this.base = base.replace(/\/$/, '');
    /** Host → Name → Wert */
    this.jar = new Map();
    for (const [name, value] of Object.entries(cookies)) this.cookieJar(new URL(this.base).host).set(name, value);
  }

  cookieJar(host) {
    if (!this.jar.has(host)) this.jar.set(host, new Map());
    return this.jar.get(host);
  }

  /** Cookie der App, z. B. SESSION oder XSRF-TOKEN. */
  cookie(name) {
    return this.cookieJar(new URL(this.base).host).get(name);
  }

  /** Cookies der App für die Ablage (sessions.json). */
  appCookies() {
    return Object.fromEntries(this.cookieJar(new URL(this.base).host));
  }

  /** Eine Anfrage ohne automatische Weiterleitung; speichert gesetzte Cookies. */
  async raw(url, init = {}) {
    const target = new URL(url, this.base);
    const jar = this.cookieJar(target.host);
    const headers = new Headers(init.headers ?? {});
    if (jar.size > 0) headers.set('cookie', [...jar].map(([k, v]) => `${k}=${v}`).join('; '));
    const response = await fetch(target, { ...init, headers, redirect: 'manual' });
    for (const line of response.headers.getSetCookie()) {
      const [pair, ...attributes] = line.split(';');
      const index = pair.indexOf('=');
      const name = pair.slice(0, index).trim();
      const value = pair.slice(index + 1).trim();
      const expired = attributes.some((a) => /max-age=0\b/i.test(a.trim())) || value === '';
      if (expired) jar.delete(name);
      else jar.set(name, value);
    }
    return response;
  }

  /** Folgt Weiterleitungen (GET) bis zu einer Antwort ohne Location. */
  async follow(url, init = {}, limit = 10) {
    let response = await this.raw(url, init);
    let current = new URL(url, this.base);
    for (let i = 0; i < limit && [301, 302, 303, 307].includes(response.status); i++) {
      current = new URL(response.headers.get('location'), current);
      response = await this.raw(current);
    }
    response.finalUrl = current.toString();
    return response;
  }

  /** Aufruf der API wie die App: JSON, CSRF-Token aus dem Cookie im Header (csrf.spa()). */
  async api(method, path, body, extraHeaders = {}) {
    const headers = { accept: 'application/json', ...extraHeaders };
    const xsrf = this.cookie('XSRF-TOKEN');
    if (xsrf && method !== 'GET') headers['x-xsrf-token'] = xsrf;
    let payload;
    if (body !== undefined) {
      headers['content-type'] = 'application/json';
      payload = typeof body === 'string' ? body : JSON.stringify(body);
    }
    const response = await this.raw(path, { method, headers, body: payload });
    const text = await response.text();
    let json;
    try {
      json = text ? JSON.parse(text) : undefined;
    } catch {
      json = undefined;
    }
    return { status: response.status, json, text, headers: response.headers };
  }

  /** Wie api(), aber Fehler (außer den erlaubten Status) brechen ab. */
  async call(method, path, body, ok = [200, 201, 202, 204]) {
    const result = await this.api(method, path, body);
    if (!ok.includes(result.status)) {
      const problem = result.json?.type ?? result.json?.title ?? result.text.slice(0, 120);
      throw new Error(`${method} ${path}: ${result.status} ${problem}`);
    }
    return result;
  }
}
