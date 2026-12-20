import { useSyncExternalStore } from 'react'

const subscribeNever = () => () => {}

/**
 * Read a browser-only value (localStorage, auth token) without a
 * setState-in-effect round trip. Returns `serverValue` during server
 * rendering and hydration, then the client value. `read` must return a
 * primitive or a stable reference.
 */
export function useClientValue<T>(read: () => T, serverValue: T): T {
  return useSyncExternalStore(subscribeNever, read, () => serverValue)
}
