import {
  blockedGuide,
  deviceInfo,
  deviceLabel,
  fromBase64Url,
  pushTarget,
  sameKey,
  toBase64Url,
} from './push';

const UA = {
  pixel:
    'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36',
  samsung:
    'Mozilla/5.0 (Linux; Android 14; SM-S921B) AppleWebKit/537.36 (KHTML, like Gecko) SamsungBrowser/26.0 Chrome/122.0 Mobile Safari/537.36',
  iphone:
    'Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1',
  ipad: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Safari/605.1.15',
  edge: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 Edg/131.0',
  firefox: 'Mozilla/5.0 (X11; Linux x86_64; rv:133.0) Gecko/20100101 Firefox/133.0',
};

describe('push rules', () => {
  it('recognises platform and browser and names the device', () => {
    const pixel = deviceInfo(UA.pixel);
    expect(pixel).toEqual({ platform: 'android', browser: 'chrome' });
    expect(deviceLabel(pixel, 'Pixel 8')).toBe('Pixel 8 · Chrome');
    expect(deviceLabel(pixel)).toBe('Android · Chrome');
    expect(deviceInfo(UA.samsung).browser).toBe('samsung');
    expect(deviceInfo(UA.iphone)).toEqual({ platform: 'ios', browser: 'safari' });
    expect(deviceInfo(UA.ipad, 5).platform).toBe('ios');
    expect(deviceInfo(UA.ipad, 0).platform).toBe('macos');
    expect(deviceInfo(UA.edge)).toEqual({ platform: 'windows', browser: 'edge' });
    expect(deviceLabel(deviceInfo(UA.firefox))).toBe('Linux · Firefox');
    expect(deviceLabel(deviceInfo(''))).toBe('Browser');
  });

  it('picks the guide for a blocked permission per platform', () => {
    expect(blockedGuide(deviceInfo(UA.pixel))).toBe('chromeAndroid');
    expect(blockedGuide(deviceInfo(UA.samsung))).toBe('samsung');
    expect(blockedGuide(deviceInfo(UA.iphone))).toBe('iosApp');
    expect(blockedGuide(deviceInfo(UA.edge))).toBe('edge');
    expect(blockedGuide(deviceInfo(UA.firefox))).toBe('firefox');
    expect(blockedGuide(deviceInfo(UA.ipad, 0))).toBe('safariMac');
  });

  it('opens only internal routes from the allowlist', () => {
    expect(pushTarget('/settings/devices')).toBe('/settings/devices');
    expect(pushTarget('/history?session=1')).toBe('/history?session=1');
    expect(pushTarget('/')).toBe('/');
    expect(pushTarget('//evil.example')).toBe('/');
    expect(pushTarget('https://evil.example/workout')).toBe('/');
    expect(pushTarget('/\\evil.example')).toBe('/');
    expect(pushTarget('/admin')).toBe('/');
    expect(pushTarget(undefined)).toBe('/');
  });

  it('compares the application server key with the server key', () => {
    const key =
      'BP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A8';
    const bytes = fromBase64Url(key);
    expect(bytes).toHaveLength(65);
    expect(toBase64Url(bytes)).toBe(key);
    expect(sameKey(bytes.buffer, key)).toBe(true);
    expect(sameKey(new Uint8Array(65).buffer, key)).toBe(false);
    expect(sameKey(null, key)).toBe(false);
  });
});
