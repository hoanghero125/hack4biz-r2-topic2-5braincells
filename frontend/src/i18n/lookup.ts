/** A dictionary entry chosen by a value from the API; an unknown value (or a prototype name) gets the fallback. */
export function pick<T>(table: Record<string, T>, key: string, fallback: T): T {
  return Object.hasOwn(table, key) ? (table[key] as T) : fallback
}
