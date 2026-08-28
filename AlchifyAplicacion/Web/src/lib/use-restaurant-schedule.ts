import { useEffect, useState } from 'react';

import { api } from './api';
import type { RestaurantSchedule } from '../types/api';

export function useRestaurantSchedule() {
  const [schedule, setSchedule] = useState<RestaurantSchedule | null>(null);
  const [scheduleError, setScheduleError] = useState('');
  useEffect(() => {
    let active = true;
    api.schedule().then((value) => {
      if (active) setSchedule(value);
    }).catch(() => {
      if (active) setScheduleError('No se pudo cargar el horario del restaurante.');
    });
    return () => { active = false; };
  }, []);
  return { schedule, scheduleError };
}
