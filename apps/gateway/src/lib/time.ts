// Time source (BACKEND_ARCHITECTURE L-7): code takes a Clock so tests can inject a fixed one.
export type Clock = () => Date;

export const systemClock: Clock = () => new Date();

/** The UTC day as `yyyymmdd`, the day segment of `cs:quota:{uid}:{day}` (REDIS_DESIGN §4). */
export const utcDay = (date: Date): string => date.toISOString().slice(0, 10).replaceAll("-", "");

/** The next 00:00 UTC after `date`: when daily quotas reset (BR-8.1). */
export const nextUtcMidnight = (date: Date): Date =>
  new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate() + 1));
