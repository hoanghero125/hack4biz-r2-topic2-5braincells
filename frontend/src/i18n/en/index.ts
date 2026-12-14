import type { vi } from '../vi'
import { bank } from './bank'
import { common } from './common'
import { notAvailable } from './notAvailable'
import { orders } from './orders'
import { shell } from './shell'
import { signIn } from './signIn'

export const en: typeof vi = { common, bank, shell, signIn, orders, notAvailable }
