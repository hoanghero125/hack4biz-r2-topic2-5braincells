# Channel Comparison & Honest VPBank Alternative Analysis

> Generated deterministically from observed merchant records and VPBank published fee schedule (`vpbank_terms.csv`).
> **Honesty rule:** Sandbox fees are never reused for VPBank; unverified assumptions (`T18` settlement time, `T19` reconciliation files, `T20` QR-at-delivery reference return) never move VPBank up the ranking.

## MCH-018 — Organic Góc Bếp
- Observed period: **3.07 months**

| Channel / Method / Provider | Orders | Turnover (VND) | Current Fee (bps) | Median Days | Provider Exceptions | Exposure (VND) | VPBank Service & Published Fee (bps) | Verdict | VPBank Ranked #1? |
|---|---:|---:|---:|---:|---:|---:|---|---|---|
| `POS` / `CARD` / `ONEPAY` | 2 | 589,000 | 110.9 | 2.0 | 0 | 0 | POS and softPOS (2673.3–8710.5 bps) | **NOT_ENOUGH_DATA** | No |
| `POS` / `CASH` / `CASH` | 9 | 1,442,000 | 0.0 | - | 0 | 0 | No direct substitute | **KEEP** | No |
| `POS` / `EWALLET` / `MOMO` | 6 | 1,354,000 | 67.8 | 1.5 | 0 | 0 | No direct substitute | **KEEP** | No |
| `POS` / `EWALLET` / `ZALOPAY` | 2 | 284,000 | 120.0 | 1.0 | 0 | 0 | No direct substitute | **NOT_ENOUGH_DATA** | No |
| `POS` / `QR_GATEWAY` / `VNPAY` | 2 | 989,000 | 53.2 | 2.0 | 0 | 0 | No direct substitute | **NOT_ENOUGH_DATA** | No |
| `POS` / `VIETQR` / `VIETQR` | 6 | 1,141,000 | 0.0 | 1.5 | 0 | 0 | MerchantQR (30.0 bps) | **KEEP** | No |
| `WEB` / `CARD` / `ONEPAY` | 8 | 2,152,000 | 207.8 | 3.5 | 0 | 0 | EcomPay (125.8–10466.7 bps) | **KEEP** | No |
| `WEB` / `COD` / `GHN` | 3 | 938,000 | 262.1 | 11.0 | 1 | 743,510 | MerchantQR (30.0 bps) | **NOT_ENOUGH_DATA** | No |
| `WEB` / `COD` / `GHTK` | 1 | 134,000 | 0.0 | - | 0 | 0 | MerchantQR (30.0 bps) | **NOT_ENOUGH_DATA** | No |
| `WEB` / `COD` / `JNT` | 6 | 1,302,000 | 522.2 | 9.0 | 1 | 418,460 | MerchantQR (30.0 bps) | **ADD** | No |
| `WEB` / `EWALLET` / `MOMO` | 4 | 602,000 | 128.7 | 1.5 | 0 | 0 | No direct substitute | **NOT_ENOUGH_DATA** | No |
| `WEB` / `EWALLET` / `ZALOPAY` | 3 | 727,000 | 63.9 | 2.5 | 1 | 335,920 | No direct substitute | **NOT_ENOUGH_DATA** | No |
| `WEB` / `QR_GATEWAY` / `VNPAY` | 2 | 751,000 | 57.2 | 1.0 | 0 | 0 | No direct substitute | **NOT_ENOUGH_DATA** | No |
| `WEB` / `TRANSFER` / `BANK_TRANSFER` | 2 | 754,000 | 0.0 | 0.5 | 0 | 0 | MerchantQR (30.0 bps) | **NOT_ENOUGH_DATA** | No |
| `WEB` / `VIETQR` / `VIETQR` | 3 | 896,000 | 0.0 | 1.0 | 0 | 0 | MerchantQR (30.0 bps) | **NOT_ENOUGH_DATA** | No |

- **`POS/CARD/ONEPAY` (NOT_ENOUGH_DATA):** Only 2 orders observed on POS/CARD; insufficient sample for a provider switch.
- **`POS/CASH/CASH` (KEEP):** Stable rail with no direct VPBank acceptance substitute; keep current setup.
- **`POS/EWALLET/MOMO` (KEEP):** Stable rail with no direct VPBank acceptance substitute; keep current setup.
- **`POS/EWALLET/ZALOPAY` (NOT_ENOUGH_DATA):** Only 2 orders observed on POS/EWALLET; insufficient sample for a provider switch.
- **`POS/QR_GATEWAY/VNPAY` (NOT_ENOUGH_DATA):** Only 2 orders observed on POS/QR_GATEWAY; insufficient sample for a provider switch.
- **`POS/VIETQR/VIETQR` (KEEP):** Current provider (0.0 bps) is cheaper than VPBank MerchantQR published fee (30.0–30.0 bps). Keep current provider; VPBank is competitive only if negotiated below 0.0 bps (or during fee-waiver promotions).
- **`WEB/CARD/ONEPAY` (KEEP):** VPBank EcomPay published range (125.8–10466.7 bps) overlaps current cost (207.8 bps). Keep current provider unless negotiated VPBank rate is < 207.8 bps.
- **`WEB/COD/GHN` (NOT_ENOUGH_DATA):** Only 3 orders observed on WEB/COD; insufficient sample for a provider switch.
- **`WEB/COD/GHTK` (NOT_ENOUGH_DATA):** Only 1 orders observed on WEB/COD; insufficient sample for a provider switch.
- **`WEB/COD/JNT` (ADD):** Carrier COD has 1 overdue remittance exception(s) (418,460 VND exposure). Consider ADDing VPBank MerchantQR (30 bps published) alongside COD to cut carrier counterparty risk; break-even fee < 522.2 bps; VPBank settlement time (T18) and QR-at-delivery reference return (T20) are unverified assumptions.
- **`WEB/EWALLET/MOMO` (NOT_ENOUGH_DATA):** Only 4 orders observed on WEB/EWALLET; insufficient sample for a provider switch.
- **`WEB/EWALLET/ZALOPAY` (NOT_ENOUGH_DATA):** Only 3 orders observed on WEB/EWALLET; insufficient sample for a provider switch.
- **`WEB/QR_GATEWAY/VNPAY` (NOT_ENOUGH_DATA):** Only 2 orders observed on WEB/QR_GATEWAY; insufficient sample for a provider switch.
- **`WEB/TRANSFER/BANK_TRANSFER` (NOT_ENOUGH_DATA):** Only 2 orders observed on WEB/TRANSFER; insufficient sample for a provider switch.
- **`WEB/VIETQR/VIETQR` (NOT_ENOUGH_DATA):** Only 3 orders observed on WEB/VIETQR; insufficient sample for a provider switch.

## MCH-011 — Denim Dust Studio
- Observed period: **3.07 months**

| Channel / Method / Provider | Orders | Turnover (VND) | Current Fee (bps) | Median Days | Provider Exceptions | Exposure (VND) | VPBank Service & Published Fee (bps) | Verdict | VPBank Ranked #1? |
|---|---:|---:|---:|---:|---:|---:|---|---|---|
| `SHOPEE` / `ESCROW` / `SHOPEE` | 11 | 10,353,000 | 135.6 | 4.0 | 0 | 0 | No direct substitute | **KEEP** | No |
| `TIKTOK` / `ESCROW` / `TIKTOK` | 20 | 20,726,000 | 200.0 | 5.0 | 0 | 0 | No direct substitute | **KEEP** | No |
| `WEB` / `CARD` / `ONEPAY` | 4 | 2,738,000 | 154.1 | 3.0 | 0 | 0 | EcomPay (91.9–8264.1 bps) | **NOT_ENOUGH_DATA** | No |
| `WEB` / `COD` / `GHN` | 3 | 3,503,000 | 244.2 | 11.0 | 0 | 0 | MerchantQR (30.0 bps) | **NOT_ENOUGH_DATA** | No |
| `WEB` / `COD` / `JNT` | 2 | 2,460,000 | 87.3 | 11.0 | 1 | 1,723,585 | MerchantQR (30.0 bps) | **NOT_ENOUGH_DATA** | No |
| `WEB` / `EWALLET` / `MOMO` | 7 | 5,739,000 | 150.0 | 2.0 | 0 | 0 | No direct substitute | **KEEP** | No |
| `WEB` / `EWALLET` / `ZALOPAY` | 1 | 655,000 | 120.0 | 3.0 | 0 | 0 | No direct substitute | **NOT_ENOUGH_DATA** | No |
| `WEB` / `QR_GATEWAY` / `VNPAY` | 2 | 1,980,000 | 82.8 | 1.0 | 1 | 922,807 | No direct substitute | **NOT_ENOUGH_DATA** | No |
| `WEB` / `TRANSFER` / `BANK_TRANSFER` | 1 | 898,000 | 0.0 | 2.0 | 0 | 0 | MerchantQR (30.0 bps) | **NOT_ENOUGH_DATA** | No |
| `WEB` / `VIETQR` / `VIETQR` | 8 | 7,365,000 | 0.0 | 3.0 | 0 | 0 | MerchantQR (30.0 bps) | **KEEP** | No |

- **`SHOPEE/ESCROW/SHOPEE` (KEEP):** Stable rail with no direct VPBank acceptance substitute; keep current setup.
- **`TIKTOK/ESCROW/TIKTOK` (KEEP):** Stable rail with no direct VPBank acceptance substitute; keep current setup.
- **`WEB/CARD/ONEPAY` (NOT_ENOUGH_DATA):** Only 4 orders observed on WEB/CARD; insufficient sample for a provider switch.
- **`WEB/COD/GHN` (NOT_ENOUGH_DATA):** Only 3 orders observed on WEB/COD; insufficient sample for a provider switch.
- **`WEB/COD/JNT` (NOT_ENOUGH_DATA):** Only 2 orders observed on WEB/COD; insufficient sample for a provider switch.
- **`WEB/EWALLET/MOMO` (KEEP):** Stable rail with no direct VPBank acceptance substitute; keep current setup.
- **`WEB/EWALLET/ZALOPAY` (NOT_ENOUGH_DATA):** Only 1 orders observed on WEB/EWALLET; insufficient sample for a provider switch.
- **`WEB/QR_GATEWAY/VNPAY` (NOT_ENOUGH_DATA):** Only 2 orders observed on WEB/QR_GATEWAY; insufficient sample for a provider switch.
- **`WEB/TRANSFER/BANK_TRANSFER` (NOT_ENOUGH_DATA):** Only 1 orders observed on WEB/TRANSFER; insufficient sample for a provider switch.
- **`WEB/VIETQR/VIETQR` (KEEP):** Current provider (0.0 bps) is cheaper than VPBank MerchantQR published fee (30.0–30.0 bps). Keep current provider; VPBank is competitive only if negotiated below 0.0 bps (or during fee-waiver promotions).
