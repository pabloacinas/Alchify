import { useState, useEffect } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';

export function useAvatar(username?: string) {
  const [avatarUri, setAvatarUri] = useState<string | null>(null);

  useEffect(() => {
    if (!username) return;
    const loadAvatar = async () => {
      try {
        const stored = await AsyncStorage.getItem(`avatar_${username}`);
        if (stored) setAvatarUri(stored);
      } catch (e) {
        console.error('Error loading avatar', e);
      }
    };
    loadAvatar();
  }, [username]);

  const saveAvatar = async (uri: string) => {
    setAvatarUri(uri);
    if (username) {
      try {
        await AsyncStorage.setItem(`avatar_${username}`, uri);
      } catch (e) {
        console.error('Error saving avatar', e);
      }
    }
  };

  return { avatarUri, saveAvatar };
}
