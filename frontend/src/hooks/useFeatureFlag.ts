import { useState } from 'react';

export function useFeatureFlag(_flagKey: string, defaultValue = false): boolean {
  const [enabled] = useState<boolean>(defaultValue);
  return enabled;
}
