import type { RootCause } from '../../api/types'
import type { Dictionary, Language } from '../../i18n'

/**
 * The name of a root cause in the language shown: the catalogue's own name when it has one, else the
 * dictionary's name for the code. `null` when neither has one; the caller chooses what to show then.
 */
export function causeLabel(t: Dictionary, lang: Language, code: string, cause: RootCause | undefined): string | null {
  const own = lang === 'en' ? cause?.nameEn : cause?.nameVi
  if (own) return own
  return Object.hasOwn(t.common.rootCauses, code) ? (t.common.rootCauses[code] as string) : null
}
