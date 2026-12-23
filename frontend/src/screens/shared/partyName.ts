import type { Dictionary } from '../../i18n'

/** The name a merchant reads for a channel or provider code; the code itself when the dictionary has no name for it. */
export function partyName(t: Dictionary, code: string): string {
  return t.common.providerNames[code] ?? t.common.channelNames[code] ?? t.common.notAProviderNames[code] ?? code
}
