import type { InvestigationReference } from '../../api/types'
import { moneyText } from '../../components/Money'
import { formatDate, formatDateTime } from '../../format'
import { useT } from '../../i18n'
import { pick } from '../../i18n/lookup'
import { formatBps } from '../shared/formatRate'
import { keepWordsWhole } from '../shared/keepWordsWhole'

/**
 * Words that already say which way the money went, right before an amount: "thiếu -10.000 ₫" would say it twice. Only then is
 * the minus dropped; after "chênh lệch" or "tiền thực nhận" it is what the reader needs to see.
 */
const SAYS_DIRECTION = {
  vi: /(?:thừa|thiếu|hụt|phạt|trừ|hoa hồng(?: sàn)?|phí(?: cổng)?|ghi nợ(?: ngân hàng)?|báo nợ ngân hàng|khoản hoàn|khoản|thiếu(?: hụt)? quỹ tiền mặt ngày \{\{[^}]*\}\} là)\s+$/i,
  en: /(?:(?:excess|extra|surplus|shortfall|shortage|penalty|debit|fee|refund|commission|withholding)(?: line| amount| net)?(?: of)?|short by|below the expected cash by|debited|took|deducted)\s+$/i,
}

/** One referenced value as the reader should see it, by the type the API gives it; a reference that only names a record shows its id. */
export function useRefValue(references: InvestigationReference[]): (key: string, unsigned?: boolean) => string {
  const { t, lang } = useT()
  const dash = t.common.emptyValue
  // A provider or sales channel code is shown by its name, as everywhere else in the product.
  const providerOrChannel = (code: string) => pick(t.common.providerNames, code, pick(t.common.channelNames, code, code))
  return (key, unsigned = false) => {
    const ref = references.find((r) => r.reference === key)
    if (!ref) return dash
    // A reference that names a whole record or block (no field, no value) is shown as the id the API gives for it.
    if (ref.value === null || ref.value === undefined) return !ref.field && ref.recordId ? ref.recordId : dash
    const { value, valueType } = ref
    switch (valueType) {
      case 'vnd':
        return typeof value === 'number' ? moneyText(unsigned ? Math.abs(value) : value) : dash
      case 'date':
        return formatDate(String(value))
      case 'datetime':
        return formatDateTime(String(value))
      case 'bool':
        return value === true ? t.caseFile.investigation.yes : value === false ? t.caseFile.investigation.no : dash
      case 'bps':
        return typeof value === 'number' ? formatBps(value, lang) : dash
      case 'code':
        return pick(t.caseFile.investigation.codeValues, String(value).toUpperCase(), providerOrChannel(String(value)))
      default:
        return String(value)
    }
  }
}

/**
 * Fills the `{{reference}}` markers of a sentence from the API with the values listed for it. `unsigned` prints every amount
 * without its sign: in a letter to a partner, a debit is named as a debit.
 */
export function useFilledText(references: InvestigationReference[]): (text: string, unsigned?: boolean) => string {
  const { lang } = useT()
  const value = useRefValue(references)
  return (text, unsigned = false) =>
    text.replace(/\{\{ *([A-Za-z0-9_.:-]+) *\}\}/g, (_m, key: string, offset: number, whole: string) =>
      value(key, unsigned || SAYS_DIRECTION[lang].test(whole.slice(0, offset))),
    )
}

/** A sentence from the API with its `{{reference}}` markers replaced by the values the investigation lists. */
export function RefText({ text, references }: { text: string; references: InvestigationReference[] }) {
  return <>{keepWordsWhole(useFilledText(references)(text))}</>
}
