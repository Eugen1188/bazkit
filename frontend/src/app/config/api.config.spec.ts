import { isNativeApp } from './api.config';

describe('isNativeApp', () => {
  afterEach(() => {
    delete window.Capacitor;
  });

  it('is false in a normal browser', () => {
    delete window.Capacitor;
    expect(isNativeApp()).toBeFalse();
  });

  it('is true inside the Capacitor shell', () => {
    window.Capacitor = { isNativePlatform: () => true };
    expect(isNativeApp()).toBeTrue();
  });

  it('is false when Capacitor reports the web platform', () => {
    window.Capacitor = { isNativePlatform: () => false };
    expect(isNativeApp()).toBeFalse();
  });
});
