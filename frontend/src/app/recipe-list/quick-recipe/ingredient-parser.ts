/**
 * Zerlegt eine Zutatenzeile wie "200 g Mehl" oder "2 EL Olivenöl" in
 * Menge, Einheit und Name. Bewusst einfach gehalten: Was nicht erkannt
 * wird, bleibt im Namen stehen und kann danach korrigiert werden.
 */
export interface ParsedIngredient {
  raw: string;
  quantity: number | null;
  unit: string | null;
  name: string;
}

/** Schreibweisen → Einheit, wie sie im Rezeptformular verwendet wird. */
const UNIT_ALIASES: Record<string, string> = {
  g: 'g', gr: 'g', gramm: 'g',
  kg: 'kg', kilo: 'kg', kilogramm: 'kg',
  ml: 'ml', milliliter: 'ml',
  l: 'Liter', liter: 'Liter',
  el: 'EL', essl: 'EL', 'essl.': 'EL', esslöffel: 'EL',
  tl: 'TL', teel: 'TL', 'teel.': 'TL', teelöffel: 'TL',
  prise: 'Prise', prisen: 'Prise',
  zehe: 'Zehe', zehen: 'Zehe',
  scheibe: 'Scheibe', scheiben: 'Scheibe',
  dose: 'Dose', dosen: 'Dose',
  packung: 'Packung', packungen: 'Packung', pck: 'Packung', 'pck.': 'Packung', pkg: 'Packung',
  becher: 'Becher',
  bund: 'Bund',
  glas: 'Glas', gläser: 'Glas',
  tasse: 'Tasse', tassen: 'Tasse',
  stück: 'Stück', stk: 'Stück', 'stk.': 'Stück',
  stange: 'Stange', stangen: 'Stange',
  kopf: 'Kopf', köpfe: 'Kopf',
  blatt: 'Blatt', blätter: 'Blatt',
  würfel: 'Würfel',
};

const FRACTIONS: Record<string, number> = { '½': 0.5, '¼': 0.25, '¾': 0.75, '⅓': 1 / 3, '⅔': 2 / 3 };

function parseNumber(token: string): number | null {
  if (token in FRACTIONS) return FRACTIONS[token];
  const fraction = token.match(/^(\d+)\/(\d+)$/);
  if (fraction) {
    const denominator = Number(fraction[2]);
    return denominator ? Number(fraction[1]) / denominator : null;
  }
  const value = Number(token.replace(',', '.'));
  return Number.isFinite(value) && value > 0 ? value : null;
}

export function parseIngredientLine(line: string): ParsedIngredient | null {
  // Aufzählungszeichen und doppelte Leerzeichen weg
  const raw = line.replace(/^\s*[-*•·]\s*/, '').replace(/\s+/g, ' ').trim();
  if (!raw) return null;

  // "200g Mehl" → "200 g Mehl"
  const spaced = raw.replace(/^(\d+(?:[.,]\d+)?)([a-zA-ZäöüÄÖÜ]+\.?)(?=\s)/, '$1 $2');
  const tokens = spaced.split(' ');

  let quantity: number | null = null;
  let index = 0;
  const first = parseNumber(tokens[0]);
  if (first !== null) {
    quantity = first;
    index = 1;
    // "1 1/2" oder "1 ½"
    const second = tokens[1] !== undefined ? parseNumber(tokens[1]) : null;
    if (second !== null && second < 1) {
      quantity += second;
      index = 2;
    }
  }

  let unit: string | null = null;
  const unitToken = tokens[index]?.toLocaleLowerCase('de-DE');
  if (unitToken && UNIT_ALIASES[unitToken] && tokens.length > index + 1) {
    unit = UNIT_ALIASES[unitToken];
    index += 1;
  }

  const name = tokens.slice(index).join(' ').replace(/^,\s*/, '').trim();
  if (!name) return null;
  return { raw, quantity: quantity !== null ? Math.round(quantity * 100) / 100 : null, unit, name };
}

export function parseIngredientText(text: string): ParsedIngredient[] {
  return text
    .split(/\r?\n/)
    .map(parseIngredientLine)
    .filter((entry): entry is ParsedIngredient => entry !== null);
}
