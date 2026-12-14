// Names the front end uses for the API's types. Every shape comes from `./schema`, which is generated
// from docs/api/openapi.json (`npm run gen:api`); nothing here repeats the contract by hand.
import type { components, operations } from './schema'

type Schemas = components['schemas']

export type BlankReason = Schemas['BlankReason']
export type DemoUser = Schemas['DemoUser']
export type DemoUserList = Schemas['DemoUserList']
export type ErrorCode = Schemas['ErrorCode']
export type ErrorResponse = Schemas['ErrorResponse']
export type FeeBreakdown = Schemas['FeeBreakdown']
export type Label = Schemas['LabelCode']
export type Merchant = Schemas['MerchantRef']
export type MerchantList = Schemas['MerchantList']
export type Meta = Schemas['Meta']
export type OrderDetail = Schemas['OrderDetail']
export type OrderSummary = Schemas['OrderSummary']
export type OrderSummaryPage = Schemas['OrderSummaryPage']
export type Pagination = Schemas['Pagination']
export type Role = Schemas['UserRole']
export type RootCause = Schemas['RootCause']
export type RootCauseList = Schemas['RootCauseList']
export type SortOrder = Schemas['SortOrder']

export type OrdersQuery = NonNullable<
  operations['list_orders_api_merchants__merchantId__orders_get']['parameters']['query']
>
export type OrderSortBy = NonNullable<OrdersQuery['sortBy']>
