import { describe, expect, it } from 'vitest';

import { findRestaurantByUsername } from '../src/config/restaurants';

describe('restaurant login routing', () => {
  it('resolves each shared restaurant account without exposing a selector', () => {
    expect(findRestaurantByUsername('caprichos-salinas')?.id).toBe('caprichos-salinas');
    expect(findRestaurantByUsername(' CAPRICHOS-OVIEDO ')?.id).toBe('caprichos-oviedo');
  });

  it('keeps the legacy Alchi Burger username', () => {
    expect(findRestaurantByUsername('alchiburger')?.id).toBe('alchi-burger');
  });

  it('does not reveal a restaurant for an unknown username', () => {
    expect(findRestaurantByUsername('usuario-desconocido')).toBeNull();
  });
});
