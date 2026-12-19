// The account menu: the account row at the foot of the side bar (or in the bank bar) is one button that opens a menu
// with Settings and Sign out. Tests reach both through it, as a person does.
import { screen, within } from '@testing-library/react'

type Clicker = { click: (element: Element) => Promise<void> }

/** The account button inside `root` (the whole page by default). */
export function accountButton(root: ParentNode = document.body): HTMLElement {
  const button = root.querySelector<HTMLElement>('[data-nav-foot] button[aria-haspopup="menu"]')
  if (!button) throw new Error('account button not found')
  return button
}

/** The account button inside `root`, or null when there is none (signed out). */
export function queryAccountButton(root: ParentNode = document.body): HTMLElement | null {
  return root.querySelector<HTMLElement>('[data-nav-foot] button[aria-haspopup="menu"]')
}

/** Opens the account menu inside `root` and presses the item named `name`. */
export async function pressAccountItem(user: Clicker, name: string, root: ParentNode = document.body): Promise<void> {
  const button = accountButton(root)
  await user.click(button)
  const menu = await screen.findByRole('menu')
  await user.click(within(menu).getByRole('menuitem', { name }))
}
