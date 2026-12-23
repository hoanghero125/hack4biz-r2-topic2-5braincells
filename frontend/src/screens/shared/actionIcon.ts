import type { ComponentType } from 'react'
import { ApproveIcon, CheckCircleIcon, CrossCircleIcon, DecideIcon, FolderOpenIcon } from '../../components/Icons'

type Icon = ComponentType<{ className?: string }>

/** The actions every row of a list offers, one drawing each: open the case, decide a finding, view or review a proposal, approve, reject. */
export const STEP_ICONS = {
  decide: DecideIcon,
  openCase: FolderOpenIcon,
  review: ApproveIcon,
  approve: CheckCircleIcon,
  reject: CrossCircleIcon,
} satisfies Record<string, Icon>

/** The icon size inside a row's icon button: it follows the text size, as the button does. */
export const ACTION_ICON_CLASS = 'size-4 shrink-0'
