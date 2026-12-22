import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { tabId } from '../../components/Tabs'
import { CASE_TABS, type TabId } from './caseData'

/** A link inside a tab's panel that opens another tab. It leaves with its panel, so the focus goes to the tab it opens. */
export function TabLink({ tab, className, children }: { tab: TabId; className: string; children: ReactNode }) {
  return (
    <Link to={`?tab=${tab}`} onClick={() => document.getElementById(tabId(CASE_TABS, tab))?.focus()} className={className}>
      {children}
    </Link>
  )
}
