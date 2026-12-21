import type { Dictionary } from '../../i18n'
import { en } from '../../i18n/en'
import { vi } from '../../i18n/vi'

/** The name a merchant reads for a channel or provider code; the code itself when the dictionary has no name for it. */
export function partyName(t: Dictionary, code: string): string {
  return t.common.providerNames[code] ?? t.common.channelNames[code] ?? code
}

/**
 * The code a name typed into a channel or provider filter stands for: the filters take what the screens show, in
 * either language (a name typed before a language switch still finds its rows). A name is looked up among the channels
 * for the channel filter and among the providers for the provider filter (one name, such as GrabFood, can be a channel
 * and a provider with different codes); any other text is kept as typed.
 */
export function partyCode(kind: 'channel' | 'provider', text: string): string {
  const wanted = text.trim().toLocaleLowerCase()
  for (const t of [vi, en]) {
    const names = kind === 'channel' ? t.common.channelNames : t.common.providerNames
    const found = Object.entries(names).find(([, name]) => name.toLocaleLowerCase() === wanted)
    if (found) return found[0]
  }
  return text.trim()
}
