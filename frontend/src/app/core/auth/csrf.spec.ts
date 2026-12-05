import { maskCsrfToken, readCsrfCookie } from './csrf';

describe('csrf', () => {
  it('reads the token from the cookie', () => {
    expect(readCsrfCookie('a=1; XSRF-TOKEN=abc%3D; b=2')).toBe('abc=');
    expect(readCsrfCookie('a=1')).toBeNull();
  });

  it('masks like XorCsrfTokenRequestAttributeHandler and can be unmasked', () => {
    const token = '9f1c2c1e-5d2a-4b8a-9c3e-1f2e3d4c5b6a';
    const masked = maskCsrfToken(token);
    expect(masked).not.toContain(token);
    expect(masked).toMatch(/^[A-Za-z0-9_=-]+$/);

    // Rückrechnung wie auf dem Server: erste Hälfte zufällig, zweite Hälfte XOR
    const bytes = Uint8Array.from(atob(masked.replaceAll('-', '+').replaceAll('_', '/')), (c) =>
      c.charCodeAt(0),
    );
    const half = bytes.length / 2;
    const unmasked = bytes.slice(half).map((byte, i) => byte ^ bytes[i]);
    expect(new TextDecoder().decode(unmasked)).toBe(token);
  });

  it('differs on every call', () => {
    expect(maskCsrfToken('token')).not.toBe(maskCsrfToken('token'));
  });
});
