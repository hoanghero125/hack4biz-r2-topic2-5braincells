import type { ComponentType } from 'react'
import type { ActionComponent } from '../../api/types'
import {
  ApproveIcon,
  BankIcon,
  BookIcon,
  CollectIcon,
  DecideIcon,
  EyeIcon,
  FlagIcon,
  FolderOpenIcon,
  LinkIcon,
  RefundIcon,
  ReplyIcon,
  SearchIcon,
  SendIcon,
} from '../../components/Icons'

type Icon = ComponentType<{ className?: string }>

/** One drawing per action, so the same action looks the same in every list. */
export const ACTION_ICONS: Record<ActionComponent, Icon> = {
  CLAIM: FlagIcon,
  REFUND_CUSTOMER: RefundIcon,
  BOOK_CORRECTION: BookIcon,
  LINK_CORRECTION: LinkIcon,
  INTERNAL_REVIEW: SearchIcon,
  COLLECT_FROM_CUSTOMER: CollectIcon,
  PROVIDE_DOCUMENTS: SendIcon,
  DISPUTE_CHARGEBACK: ReplyIcon,
  APPLY_BANK_CREDIT: BankIcon,
  WAIT: EyeIcon,
}

/** The steps of a row that are not a proposal's action: decide a finding, open its case, review a proposal. */
export const STEP_ICONS = {
  decide: DecideIcon,
  openCase: FolderOpenIcon,
  review: ApproveIcon,
} satisfies Record<string, Icon>

/** The icon size inside a row's icon button: it follows the text size, as the button does. */
export const ACTION_ICON_CLASS = 'size-4 shrink-0'
