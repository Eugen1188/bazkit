import { Pipe, PipeTransform } from '@angular/core';

const formatter = new Intl.NumberFormat('de-DE', {
  maximumFractionDigits: 2,
  useGrouping: false,
});

/**
 * Zeigt Mengen so an, wie man sie liest: "2.00" → "2", "0.50" → "0,5",
 * "1.25" → "1,25". Nicht-numerische Werte bleiben unverändert.
 */
@Pipe({ name: 'quantity', standalone: true })
export class QuantityPipe implements PipeTransform {
  transform(value: string | number | null | undefined): string {
    if (value === null || value === undefined || value === '') return '';
    const number = typeof value === 'number' ? value : Number(String(value).trim().replace(',', '.'));
    if (!Number.isFinite(number)) return String(value);
    return formatter.format(number);
  }
}
