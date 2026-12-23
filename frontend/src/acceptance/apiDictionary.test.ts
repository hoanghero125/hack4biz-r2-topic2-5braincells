// API AC-3 (exhaustiveness): every label code, blank reason, error code and role in the contract has its own
// non-generic text in both dictionaries. The lists are read from docs/api/openapi.json, not written here.
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import { en } from '../i18n/en'
import { vi } from '../i18n/vi'

const spec = JSON.parse(readFileSync(resolve(__dirname, '..', '..', '..', 'docs', 'api', 'openapi.json'), 'utf8')) as {
  components: { schemas: Record<string, { enum?: string[] }> }
}
const values = (name: string): string[] => {
  const list = spec.components.schemas[name]?.enum
  expect(list, `the contract has an enum ${name}`).toBeDefined()
  return list!
}
const dictionaries = { vi, en } as const
type Entry = { label: string; explanation: string }
const table = (lang: 'vi' | 'en', group: 'labels' | 'blankReasons') => dictionaries[lang].orders[group] as Record<string, Entry>
const errors = (lang: 'vi' | 'en') => dictionaries[lang].common.errors as Record<string, string>
const roles = (lang: 'vi' | 'en') => dictionaries[lang].common.roles as Record<string, string>

describe('API AC-3 the contract lists are read from the contract', () => {
  it('API AC-3 the enums the tests rely on are present and not empty', () => {
    expect(values('LabelCode')).toEqual(expect.arrayContaining(['ASSUMED_CARD_RAIL', 'PROJECTION', 'REPORTING_CONVENTION']))
    expect(values('BlankReason')).toEqual(expect.arrayContaining(['NO_CAPTURE', 'NO_PAYMENT', 'AWAITING_DELIVERY']))
    expect(values('ErrorCode')).toContain('METHOD_NOT_ALLOWED')
  })
})

const APPROVED_ERRORS = {
  vi: {
    ROLE_NOT_ALLOWED: 'Vai trò của bạn không được thực hiện thao tác này. Vui lòng liên hệ chủ doanh nghiệp.',
    NOT_AVAILABLE_YET: 'Phần này chưa có trong phiên bản hiện tại. Các phần khác vẫn sử dụng bình thường.',
  },
  en: {
    ROLE_NOT_ALLOWED: 'Your role does not allow this action. Please contact the business owner.',
    NOT_AVAILABLE_YET: 'This part is not available in this version yet. Other sections remain available.',
  },
} as const
const APPROVED_LABELS = {
  vi: {
    CONFLICTING_EVIDENCE: {
      label: 'Chứng từ mâu thuẫn',
      explanation:
        'Hai chứng từ gắn khoản thanh toán này với hai đơn hàng khác nhau, nên số tiền chỉ là tạm tính cho đến khi xác nhận được khoản tiền thuộc đơn nào.',
    },
    NOT_YET_ASSESSED: {
      label: 'Chưa đánh giá',
      explanation: 'Quy tắc của phiên bản này chưa áp dụng cho tình huống của đơn hàng này, nên chưa có số chênh lệch.',
    },
    CAUSE_PENDING: {
      label: 'Chưa rõ nguyên nhân',
      explanation:
        'Số tiền của đơn hàng khác với số phải thu theo hợp đồng nhưng chưa có nguyên nhân nào khớp với chứng từ. Cần người có thẩm quyền xem xét trước khi xử lý.',
    },
  },
  en: {
    CONFLICTING_EVIDENCE: {
      label: 'Conflicting records',
      explanation:
        'Two records link this payment to different orders, so the amount is provisional until it is confirmed which order it belongs to.',
    },
    NOT_YET_ASSESSED: {
      label: 'Not assessed yet',
      explanation: "The rules of this version do not cover this order's situation yet, so no difference is shown.",
    },
    CAUSE_PENDING: {
      label: 'Cause not found yet',
      explanation:
        'The amount on this order differs from the amount due under contract, and no known cause matches the records yet. An authorised person must review it before any action.',
    },
  },
} as const
const clientSource = readFileSync(resolve(__dirname, '..', 'api', 'client.ts'), 'utf8')

describe('API AC-3 the codes and labels this version adds and removes', () => {
  it('API AC-3 the contract lists ROLE_NOT_ALLOWED and NOT_AVAILABLE_YET and neither removed code', () => {
    const codes = values('ErrorCode')
    expect(codes).toEqual(expect.arrayContaining(['ROLE_NOT_ALLOWED', 'NOT_AVAILABLE_YET']))
    expect(codes).not.toContain('NOT_AN_APPROVER')
    expect(codes).not.toContain('INVESTIGATION_IN_PROGRESS')
  })

  it('API AC-3 the contract lists the three new labels', () => {
    expect(values('LabelCode')).toEqual(expect.arrayContaining(['CONFLICTING_EVIDENCE', 'NOT_YET_ASSESSED', 'CAUSE_PENDING']))
  })

  it('API AC-3 the client knows the two new codes and not the two removed ones', () => {
    const start = clientSource.indexOf('KNOWN_ERROR_CODES')
    const known = clientSource.slice(start, clientSource.indexOf('}', start))
    expect(known).toContain('ROLE_NOT_ALLOWED: true')
    expect(known).toContain('NOT_AVAILABLE_YET: true')
    expect(known).not.toContain('NOT_AN_APPROVER')
    expect(known).not.toContain('INVESTIGATION_IN_PROGRESS')
  })

  for (const lang of ['vi', 'en'] as const) {
    it(`API AC-3 the two new error texts read as approved, and the removed codes have none (${lang})`, () => {
      const map = errors(lang)
      expect(map.ROLE_NOT_ALLOWED).toBe(APPROVED_ERRORS[lang].ROLE_NOT_ALLOWED)
      expect(map.NOT_AVAILABLE_YET).toBe(APPROVED_ERRORS[lang].NOT_AVAILABLE_YET)
      expect(map).not.toHaveProperty('NOT_AN_APPROVER')
      expect(map).not.toHaveProperty('INVESTIGATION_IN_PROGRESS')
    })

    it(`API AC-3 the three new labels read as approved (${lang})`, () => {
      for (const [code, text] of Object.entries(APPROVED_LABELS[lang])) {
        expect(table(lang, 'labels')[code], code).toEqual(text)
      }
    })
  }
})

for (const lang of ['vi', 'en'] as const) {
  describe(`API AC-3 dictionary exhaustiveness (${lang})`, () => {
    it(`API AC-3 every label code has its own label and explanation, different from the generic one (${lang})`, () => {
      const generic = dictionaries[lang].orders.unknownLabel
      const seen = new Set<string>()
      for (const code of values('LabelCode')) {
        const entry = table(lang, 'labels')[code]
        expect(entry, `${code} has an entry`).toBeDefined()
        expect(entry!.label.trim(), code).not.toBe('')
        expect(entry!.explanation.trim(), code).not.toBe('')
        expect(entry!.label, code).not.toBe(generic.label)
        expect(entry!.explanation, code).not.toBe(generic.explanation)
        expect(seen.has(entry!.label), `${code} label is unique`).toBe(false)
        seen.add(entry!.label)
      }
    })

    it(`API AC-3 every blank reason has its own label and explanation, different from the generic one (${lang})`, () => {
      const generic = dictionaries[lang].orders.unknownBlankReason
      const seen = new Set<string>()
      for (const code of values('BlankReason')) {
        const entry = table(lang, 'blankReasons')[code]
        expect(entry, `${code} has an entry`).toBeDefined()
        expect(entry!.label.trim(), code).not.toBe('')
        expect(entry!.explanation.trim(), code).not.toBe('')
        expect(entry!.label, code).not.toBe(generic.label)
        expect(seen.has(entry!.label), `${code} label is unique`).toBe(false)
        seen.add(entry!.label)
      }
    })

    it(`API AC-3 every error code has its own text, and only INTERNAL has the generic one (${lang})`, () => {
      const map = errors(lang)
      const generic = map.INTERNAL
      const seen = new Set<string>()
      for (const code of values('ErrorCode')) {
        const text = map[code]
        expect(text, `${code} has a text`).toBeTruthy()
        if (code !== 'INTERNAL') expect(text, `${code} is not the generic text`).not.toBe(generic)
        expect(seen.has(text!), `${code} text is unique`).toBe(false)
        seen.add(text!)
      }
    })

    it(`API AC-3 every user role in the contract has a name (${lang})`, () => {
      for (const role of values('UserRole')) expect(roles(lang)[role], role).toBeTruthy()
    })
  })
}

describe('API AC-3 the two languages differ', () => {
  it('API AC-3 each new label, blank reason and error code reads differently in Vietnamese and English', () => {
    for (const code of values('LabelCode')) {
      expect(table('vi', 'labels')[code]!.label).not.toBe(table('en', 'labels')[code]!.label)
      expect(table('vi', 'labels')[code]!.explanation).not.toBe(table('en', 'labels')[code]!.explanation)
    }
    for (const code of values('BlankReason')) {
      expect(table('vi', 'blankReasons')[code]!.explanation).not.toBe(table('en', 'blankReasons')[code]!.explanation)
    }
    for (const code of values('ErrorCode')) expect(errors('vi')[code]).not.toBe(errors('en')[code])
  })

  it('API AC-3 PROJECTION and REPORTING_CONVENTION do not borrow the assumed-rail text', () => {
    for (const lang of ['vi', 'en'] as const) {
      const rail = table(lang, 'labels').ASSUMED_CARD_RAIL!
      for (const code of ['PROJECTION', 'REPORTING_CONVENTION']) {
        expect(table(lang, 'labels')[code]!.explanation).not.toBe(rail.explanation)
      }
    }
  })
})
