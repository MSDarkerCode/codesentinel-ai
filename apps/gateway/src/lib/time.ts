// Time source (BACKEND_ARCHITECTURE L-7): code takes a Clock so tests can inject a fixed one.
export type Clock = () => Date;

export const systemClock: Clock = () => new Date();
