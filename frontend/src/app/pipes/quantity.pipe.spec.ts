import { QuantityPipe } from './quantity.pipe';

describe('QuantityPipe', () => {
  const pipe = new QuantityPipe();

  it('drops trailing zeros and uses a German decimal comma', () => {
    expect(pipe.transform('400.00')).toBe('400');
    expect(pipe.transform('2.00')).toBe('2');
    expect(pipe.transform('0.50')).toBe('0,5');
    expect(pipe.transform('1.25')).toBe('1,25');
    expect(pipe.transform(1500)).toBe('1500');
  });

  it('keeps empty and non-numeric values', () => {
    expect(pipe.transform(null)).toBe('');
    expect(pipe.transform('etwas')).toBe('etwas');
  });
});
