import type { vi } from '../vi'
import { common } from './common'
import { notAvailable } from './notAvailable'
import { orders } from './orders'
import { shell } from './shell'
import { signIn } from './signIn'

export const en: typeof vi = { common, shell, signIn, orders, notAvailable }
