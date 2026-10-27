import { describe, expect, it } from 'vitest';

import { findRestaurantByUsername } from '../src/config/restaurants';

describe('restaurant login routing', () => {
  it('uses the current production Cloud Run service for every built-in restaurant', () => {
    expect(findRestaurantByUsername('alchiburger')?.apiUrl)
      .toBe('https://alchify-alchi-burger-os6f3lu2qa-no.a.run.app');
    expect(findRestaurantByUsername('caprichos-oviedo')?.apiUrl)
      .toBe('https://alchify-caprichos-oviedo-os6f3lu2qa-no.a.run.app');
    expect(findRestaurantByUsername('caprichos-salinas')?.apiUrl)
      .toBe('https://alchify-caprichos-salinas-os6f3lu2qa-no.a.run.app');
    expect(findRestaurantByUsername('chalana')?.apiUrl)
      .toBe('https://alchify-la-chalana-os6f3lu2qa-no.a.run.app');
    expect(findRestaurantByUsername('artesa-ferrol')?.apiUrl)
      .toBe('https://alchify-artesa-ferrol-os6f3lu2qa-no.a.run.app');
  });

  it('resolves each shared restaurant account without exposing a selector', () => {
    expect(findRestaurantByUsername('caprichos-salinas')?.id).toBe('caprichos-salinas');
    expect(findRestaurantByUsername(' CAPRICHOS-OVIEDO ')?.id).toBe('caprichos-oviedo');
    expect(findRestaurantByUsername(' CHALANA ')?.id).toBe('la-chalana');
    expect(findRestaurantByUsername(' ARTESA-FERROL ')?.id).toBe('artesa-ferrol');
  });

  it('keeps the legacy Alchi Burger username', () => {
    expect(findRestaurantByUsername('alchiburger')?.id).toBe('alchi-burger');
  });

  it('does not reveal a restaurant for an unknown username', () => {
    expect(findRestaurantByUsername('usuario-desconocido')).toBeNull();
  });
});
