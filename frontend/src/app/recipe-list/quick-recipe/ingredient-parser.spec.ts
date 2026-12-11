import { parseIngredientLine, parseIngredientText } from './ingredient-parser';

describe('parseIngredientLine', () => {
  it('erkennt Menge, Einheit und Namen', () => {
    expect(parseIngredientLine('200 g Mehl')).toEqual(jasmine.objectContaining({ quantity: 200, unit: 'g', name: 'Mehl' }));
    expect(parseIngredientLine('2 EL Olivenöl')).toEqual(jasmine.objectContaining({ quantity: 2, unit: 'EL', name: 'Olivenöl' }));
    expect(parseIngredientLine('0,5 l Milch')).toEqual(jasmine.objectContaining({ quantity: 0.5, unit: 'Liter', name: 'Milch' }));
  });

  it('kommt ohne Einheit oder ohne Menge aus', () => {
    expect(parseIngredientLine('3 Eier')).toEqual(jasmine.objectContaining({ quantity: 3, unit: null, name: 'Eier' }));
    expect(parseIngredientLine('Salz')).toEqual(jasmine.objectContaining({ quantity: null, unit: null, name: 'Salz' }));
  });

  it('versteht zusammengeschriebene Einheiten und Brüche', () => {
    expect(parseIngredientLine('500g Hackfleisch')).toEqual(jasmine.objectContaining({ quantity: 500, unit: 'g', name: 'Hackfleisch' }));
    expect(parseIngredientLine('1 ½ TL Zucker')).toEqual(jasmine.objectContaining({ quantity: 1.5, unit: 'TL', name: 'Zucker' }));
    expect(parseIngredientLine('1/2 Bund Petersilie')).toEqual(jasmine.objectContaining({ quantity: 0.5, unit: 'Bund', name: 'Petersilie' }));
  });

  it('nimmt ein Wort nicht als Einheit, wenn danach nichts mehr kommt', () => {
    expect(parseIngredientLine('1 Würfel')).toEqual(jasmine.objectContaining({ quantity: 1, unit: null, name: 'Würfel' }));
  });

  it('ignoriert leere Zeilen und Aufzählungszeichen', () => {
    const parsed = parseIngredientText('- 2 Zwiebeln\n\n• 1 Dose Tomaten\n   ');
    expect(parsed.map(item => item.name)).toEqual(['Zwiebeln', 'Tomaten']);
    expect(parsed[1].unit).toBe('Dose');
  });
});
