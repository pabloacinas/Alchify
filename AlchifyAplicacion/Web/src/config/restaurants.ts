export type RestaurantOption = {
  id: string;
  username: string;
  name: string;
  location?: string;
  apiUrl: string;
};

const localApiUrl = process.env.NODE_ENV === 'development'
  ? 'http://localhost:8080'
  : 'https://alchify-alchi-burger-os6f3lu2qa-no.a.run.app';

const builtInRestaurants: RestaurantOption[] = [
  {
    id: 'alchi-burger',
    username: 'alchiburger',
    name: 'Alchi Burger',
    apiUrl: process.env.EXPO_PUBLIC_API_URL || localApiUrl,
  },
  {
    id: 'caprichos-oviedo',
    username: 'caprichos-oviedo',
    name: 'Caprichos',
    location: 'Oviedo',
    apiUrl: 'https://alchify-caprichos-oviedo-os6f3lu2qa-no.a.run.app',
  },
  {
    id: 'caprichos-salinas',
    username: 'caprichos-salinas',
    name: 'Caprichos',
    location: 'Salinas',
    apiUrl: 'https://alchify-caprichos-salinas-os6f3lu2qa-no.a.run.app',
  },
  {
    id: 'la-chalana',
    username: 'chalana',
    name: 'La Chalana',
    apiUrl: 'https://alchify-la-chalana-os6f3lu2qa-no.a.run.app',
  },
  {
    id: 'artesa-ferrol',
    username: 'artesa-ferrol',
    name: 'Artesa Ferrol',
    location: 'Ferrol',
    apiUrl: 'https://alchify-artesa-ferrol-os6f3lu2qa-no.a.run.app',
  },
];

function normalizeRestaurant(value: unknown): RestaurantOption | null {
  if (!value || typeof value !== 'object') return null;
  const candidate = value as Partial<RestaurantOption>;
  if (
    typeof candidate.id !== 'string' || !candidate.id.trim()
    || typeof candidate.name !== 'string' || !candidate.name.trim()
    || typeof candidate.apiUrl !== 'string' || !candidate.apiUrl.trim()
    || (candidate.location !== undefined && typeof candidate.location !== 'string')
  ) return null;

  try {
    const url = new URL(candidate.apiUrl);
    if (!['http:', 'https:'].includes(url.protocol)) return null;
  } catch {
    return null;
  }

  return {
    id: candidate.id.trim(),
    username: typeof candidate.username === 'string' && candidate.username.trim()
      ? candidate.username.trim().toLowerCase()
      : candidate.id.trim() === 'alchi-burger' ? 'alchiburger' : candidate.id.trim().toLowerCase(),
    name: candidate.name.trim(),
    location: candidate.location?.trim() || undefined,
    apiUrl: candidate.apiUrl.replace(/\/$/, ''),
  };
}

function configuredRestaurants(): RestaurantOption[] {
  const raw = process.env.EXPO_PUBLIC_RESTAURANTS_JSON;
  if (!raw) return builtInRestaurants;

  try {
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return builtInRestaurants;
    const restaurants = parsed.map(normalizeRestaurant).filter((item): item is RestaurantOption => item !== null);
    const uniqueIds = new Set(restaurants.map((item) => item.id));
    return restaurants.length > 0 && uniqueIds.size === restaurants.length ? restaurants : builtInRestaurants;
  } catch {
    return builtInRestaurants;
  }
}

export const restaurants = configuredRestaurants();

export const defaultRestaurant = restaurants[0];

export function findRestaurant(id: string | null | undefined) {
  return restaurants.find((item) => item.id === id) || defaultRestaurant;
}

export function findRestaurantByUsername(username: string) {
  const normalizedUsername = username.trim().toLowerCase();
  return restaurants.find((item) => item.username === normalizedUsername) || null;
}
