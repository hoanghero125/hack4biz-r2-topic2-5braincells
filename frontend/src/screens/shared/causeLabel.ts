import type { RootCause } from '../../api/types'
import type { Dictionary, Language } from '../../i18n'

/**
 * The name of a root cause in the language shown: the product's own accounting name for the code when the dictionary
 * has one (the catalogue's names are working names, not the wording of a finance screen), else the catalogue's name.
 * `null` when neither has one; the caller chooses what to show then.
 */
export function causeLabel(t: Dictionary, lang: Language, code: string, cause: RootCause | undefined): string | null {
  if (Object.hasOwn(t.common.rootCauses, code)) return t.common.rootCauses[code] as string
  return (lang === 'en' ? cause?.nameEn : cause?.nameVi) || null
}
