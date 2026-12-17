import type { InvestigationReference } from '../../api/types'
import { moneyText } from '../../components/Money'
import { formatDate, formatDateTime } from '../../format'
import { useT } from '../../i18n'
import { pick } from '../../i18n/lookup'

/** One referenced value as the reader should see it, by the type the API gives it; a reference that only names a record shows its id. */
export function useRefValue(references: InvestigationReference[]): (key: string) => string {
  const { t } = useT()
  const dash = t.common.emptyValue
  return (key) => {
    const ref = references.find((r) => r.reference === key)
    if (!ref) return dash
    // A reference that only names a record (no field, no value) is shown as the record's id.
    if ((ref.value === null || ref.value === undefined) && !ref.field && ref.recordId) return ref.recordId
    if (ref.value === null || ref.value === undefined) return dash
    const { value, valueType } = ref
    switch (valueType) {
      case 'vnd':
        return typeof value === 'number' ? moneyText(value) : dash
      case 'date':
        return formatDate(String(value))
      case 'datetime':
        return formatDateTime(String(value))
      case 'bool':
        return value === true ? t.caseFile.investigation.yes : value === false ? t.caseFile.investigation.no : dash
      default:
        return pick(t.caseFile.investigation.codeValues, String(value).toUpperCase(), String(value))
    }
  }
}

/** A sentence from the API with its `{{reference}}` markers replaced by the values the investigation lists. */
export function RefText({ text, references }: { text: string; references: InvestigationReference[] }) {
  const value = useRefValue(references)
  return <>{text.replace(/\{\{ *([A-Za-z0-9_.:-]+) *\}\}/g, (_m, key: string) => value(key))}</>
}
