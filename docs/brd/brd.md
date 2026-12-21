# REVIA: AI Merchant Revenue Assurance Agent. Business Requirements Document (BRD), Hack4Biz Round 2, Topic 2

## Document control

| Item | Detail |
|---|---|
| Title | REVIA: AI Merchant Revenue Assurance Agent. Business Requirements Document (BRD), Hack4Biz Round 2, Topic 2 |
| Version | 1.5 |
| Date | 21 December 2026 |
| Status | For the product owner's approval. Version 1.5 restates the problem as five merchant pains and one bank pain (version history); version 1.4 was approved on 20 December 2026 |
| Language | English. This is the detailed edition. The BRD handed in is the submission edition (`docs/brd/brd-submission.md`), written within the organisers' 20-page limit from this edition; the business analyst's Vietnamese text is a working aid for the team and is not submitted (Appendix C, C28) |
| Figures | Frozen on 18 December 2026. The figures the product computes come from the generated files of the submission branch (`docs/generated/figures.md`, `rules.md` and `agent-eval.md`) or, where a figure is not printed there, from the pinned expectations of the data named beside it (`backend/tests/data_expectations.toml`); the business case comes from `docs/business/financial-model.xlsx` as recalculated on 17 December 2026 |
| Case sponsor | VPBank |
| Submission deadline | 23:59, 23 December 2026 (Case §9) |
| Product name | REVIA, short for Revenue Intelligence Assistant (decided 17 December 2026). This document says "the product" or "the solution" |

**Who reviews which section**

| Section | Reviewing role |
|---|---|
| 1. Market context, target segment and problem statement | Product and marketing |
| 2. Stakeholders and user needs | Business analyst |
| 3. As-Is and To-Be process | Project manager |
| 4. Business requirements and their priority | Business analyst |
| 5. Business rules and parameters | Business analyst |
| 6. MVP scope, exclusions, assumptions and risks | Business analyst |
| 7. Success metrics and expected benefits | Product and marketing |
| Appendix D. Feature definitions; Appendix E. Worked examples and boundary test cases | Business analyst |

**Revisions**

| Version | Date | Status | Summary of changes |
|---|---|---|---|
| 0.1 | 15 December 2026 | Draft for review | Sections 1 to 7 and Appendices A to C |
| 0.2 | 17 December 2026 | Draft for the business analyst's confirmation | Product name in the title; exceptions by kind in section 1.4 set to 181, 30 and 156; the action amount of a plan with several components (R-27) and the placement of each case in the work list (R-26) stated as the code has them; all 28 rule parameters of the code in section 5, with a register in section 5.4 and the data link keys in section 5.5; the diagrams in sections 3.1 and 3.2; the link to the use cases in section 4; summary of the solution; table of what each source can confirm (3.1) and of who is responsible for what (3.2); direct checks per cause and the amount customers paid against the net held (1.4); acceptance measures of the MVP (7.1) and the net benefit (7.3); acronyms and id prefixes (Appendix A); feature definitions (Appendix D); worked examples and boundary test cases (Appendix E); points C16, C21, C22 and C24 updated and C28 to C33 added |
| 0.3 | 18 December 2026 | Open points C28 to C33 confirmed by the business analyst; awaiting sign-off | The business analyst's answers of 17 December 2026 to C28 to C33 applied: the English BRD is the submitted one (document control); F17 merged into F02 with the whole consent process kept (Appendix D); F20 added to the roadmap and F18 to F20 kept out of the MVP (section 6.2, Appendix D.3); the own website named as one of the focus channels (section 1.5); the channel illustration for MCH-018 and MCH-011 given with its method and the product's figures (Appendix E.1, example 7). The business analyst's BPMN diagrams in sections 3.1 and 3.2, with the To-Be in four processes BP-01 to BP-04, and the tables rewritten to them. The business case inputs after the project manager's audit (section 7.3): the extra balance derived from the collections moved, the share of merchants who consent to advice, the days collections stay in the account and a cost-to-serve saving added, with defaults that leave every result unchanged. The agent's measured results: agreement with the rule engine (section 7.1), the share run on the stronger model and the cost beside the estimate (sections 5.2, 6.5, 7.4); the hard-case routing (R-31) and the agent-written channel advice marked as not built, and the rules' channel verdicts counted (BR-19, BR-20, R-41). Figures frozen on 18 December 2026 (document control). Points C13 and C24 settled |
| 1.0 | 18 December 2026 | Approved | Content closed and approved by the product owner; points C16 and C22 settled, point C6 accepted as open, and the points Appendix C lists as open are accepted as open for this round. Point C23 reworded: reviewed on 17 December 2026 and confirmed by this approval. The glossary entry "Verified revenue statement" says the statement is not built (Appendix A). The screen statements brought to the product as built: the Case file, Proposals and approvals, On the way, the Advice and Sharing with the bank tabs of Channel analysis, and Businesses and Business summary are built, and each screen carries the name the product gives it (sections 2.1, 3.2, 4 and 7.1; Appendices C, D and E). The agent writes no channel advice: the Advice tab shows the rules' verdicts. Sections 6.3, 6.4 and 7.1 state what was built in place of what was planned |
| 1.1 | 18 December 2026 | Approved | BR-37 and the row "The agent is unavailable" in Appendix E.2 changed: `GET /api/meta` answers `aiAvailable: true` when the workflow store holds at least one completed investigation written by the model, shown on a case of the run being served, and the note shows only when it does not. |
| 1.2 | 19 December 2026 | Approved | The organisers capped the BRD at 20 pages, so a submission edition, `docs/brd/brd-submission.md`, is written from this one and is the BRD handed in; this document becomes the detailed edition (document control, Appendix C, C28). The evidence for the approval threshold corrected in BR-25, section 7.1 and Appendix E.2: the rule engine's test checks the boundary, the workflow store does not check the amount against it, and the workflow test T13 is not built |
| 1.3 | 20 December 2026 | Approved | Correction, no figure changed: the measured AI cost, projected at about VND 72,000 a merchant a year, is VND 18,000 above the VND 54,000 of AI use in the model, so the VND 200,000 of variable cost per merchant holds only if onboarding and support take VND 128,000 instead of 146,000 (sections 7.3 and 7.4); version 1.2 said it was within the total. The submission edition, the proposal and the financial model notes carry the same correction |
| 1.4 | 20 December 2026 | Approved | Independent review applied: screen and kind names aligned with the product's Vietnamese terms; "delay" no longer an exception kind; agreement reported on the first answer; models named; export format and hash-chained audit trail stated; consent and AI-cost sensitivities carried to NPV; key use cases with acceptance criteria; Vietnamese diacritics restored in source names; document set in Segoe UI |
| 1.5 | 21 December 2026 | For the product owner's approval | Problem restated from the product owner's proposal of 21 December 2026: pain points P01 to P08 replaced by five merchant pains (#1 period close, #2 money in waiting, #3 order matching, #4 deductions, #5 reversals) and the bank's pain (PB), each with who and when, why today's tools miss it, the consequence, market evidence, a sandbox illustration and a validation mark (section 1.6); market facts M64 to M79 and sources N40 to N60 added; target segment set to multi-channel household businesses and micro enterprises and the primary user to the person who does the books, closing C25 with option (b) and withdrawing Assumption A-15 (sections 1.5, 2, 6.5); requirements BR-07, BR-08, BR-09, BR-10, BR-12, BR-14 and BR-25 extended and BR-48 (period revenue view) and BR-49 (follow each case to close) added from feature list v2; R-28 made a rule for every merchant; one pilot metric per pain (section 7.1); benefits tagged by pain and the time saved split by As-Is step (section 7.3); screen 6 renamed Receivables (Các khoản phải thu) with Chưa đến hạn and Quá hạn; features numbered as in the business analyst's feature list v2: consent recording is F17 again (Ghi nhận đồng ý theo mục đích), F02 is access by merchant, F20 is following a case to close, F18 and F19 stay post-MVP, and the payout forecast from provider behaviour, F20 until version 1.4, becomes F21, the first free code; UC-12 and UC-13 added to the use cases (version 1.4) for BR-48 and BR-49; source S57 given the title its page shows. No financial figure changed |

**Approvals**

The product owner approves the whole document, and that approval closes it. The rows below the product owner list what each reviewing role contributed to its sections and the issue of the repository where it is recorded.

| Role | Covers | Name | Record | Decision | Date |
|---|---|---|---|---|---|
| Product owner (project manager) | The whole document | Signed by role | This version | Pending | |
| Business analyst | Sections 2, 4, 5 and 6; Appendices D and E | Nguyễn Mỹ Dung | Answers to C28 to C33, issue 18; As-Is and To-Be BPMN diagrams, issue 28 | Reviewed | 17 December 2026 |
| Project manager | Section 3 and its diagrams | Nguyễn Như An | First As-Is and To-Be diagrams, issue 28 (15 December 2026); review of the financial model (section 7.3), issue 32 (17 December 2026) | Covered by the product owner's approval | |
| Product and marketing | Sections 1 and 7 | Vũ Thùy Linh | None | Covered by the product owner's approval | |

**How statements are labelled**

Every statement in this document is one of four kinds, and each kind is marked so that a reader can tell them apart.

1. **Market fact.** A dated fact from outside research. It carries its source id, for example `[S26]` or `[N02]`. Appendix B.3 (S ids) and B.4 (N ids) give the publisher, title and date of every source.
2. **Dataset observation.** A finding from the organisers' synthetic data package (40 merchants, 2,400 orders, 1 September to 2 December 2026). It is marked "Dataset observation" with the place it comes from. The package is a sandbox: the case says exceptions in it are deliberately more frequent than in real life and that it is not evidence of market size or merchant behaviour (Case §4). Its rates describe the sandbox only and are never presented as market rates. The fees in its contracts are never used as VPBank's fees.
3. **Inference.** A conclusion the team draws from the sources, where no source states it. It is marked "Inference" with the sources it rests on and the place in the research notes where it is drawn. An inference is not a choice, so it is not listed in section 6.5.
4. **Assumption.** A choice the team has made where no source settles the point. It is marked "Assumption" with its id and reason. Section 6.5 lists every one of them.

Internal references use these short names, listed in full in Appendix B.2: "Case §x" is the official case; "Proposal §x" is the solution proposal; "Architecture §x" is the architecture document; "Team product proposal" is the team's product proposal in Vietnamese, agreed on 14 December 2026; "RN01" to "RN11" are the team's research notes.

Money is in whole Vietnamese dong, written as "VND 62,569,719". Where a source gives a rounded figure (for example "VND 1.2bn"), it is kept at the source's rounding. Codes from the data (root-cause codes, statuses, column names) are written exactly as they appear in the data.

Kinds of difference, with the screen terms: loss or money at risk (Thiếu hụt), excess (Thu thừa), bookkeeping issue (Sai lệch sổ sách); money inside its payout window is a receivable not yet due (Chưa đến hạn), never an exception; past it, overdue (Quá hạn). Pains are coded #1 to #5 for the merchant and PB for the bank (section 1.6).

## Summary of the solution

REVIA is designed to take a multi-channel household business or micro enterprise from seeing a difference to settling it. It computes the amount and the date each order should pay out under the contract in force on the transaction date, then compares them in both directions with the payment, settlement, bank statement and book records: orders that have no money yet, and money that has no order. It keeps apart three kinds of money that look alike in an account: money on its way, money lost or held by someone else, and money that belongs to customers. For each exception it names the cause, sizes the money affected and drafts the action for named approvers, then follows the case until the money and the books agree. It proposes and never executes (BR-23).

The same difference can call for opposite actions. When a partner deducted more than the contract allows, the merchant claims; when the books still use an old fee, the merchant corrects the books, and a claim would be wrong. Tools that flag a difference look the same in both cases; REVIA tells them apart from the contract in force on the transaction date, including when the right answer is to do nothing.

It supports three kinds of decision-maker.

| Decision-maker | Outcome needed |
|---|---|
| The person who does the books (the owner, an in-house accountant or an accounting service) | Know what money is still owed to the merchant and who holds it, what belongs to customers, what caused each difference, what the suitable action is, and when the case is closed |
| Approver | Understand the financial effect, check the evidence, and approve or reject the proposed action |
| Owner of the selling business | Judge how well each collection channel performs, see the period's revenue rebuilt from the money received, choose suitable services, and control who may use the revenue data |

This document describes the business context, the users' needs, the business process, the requirements, the business rules, the scope of the MVP and the measures of success. Market facts, dataset observations, inferences and assumptions are kept apart, as set out under "How statements are labelled".

## 1. Market context, target segment and problem statement

### 1.1 The question the case asks

The case asks how AI can help Vietnamese merchants know what they should have received, find and explain revenue leakage across channels, and act on it responsibly, while creating sustainable value for both merchants and their bank (Case §2). The solution must help answer five questions (Case §2):

1. How much should the merchant receive for each order, and when?
2. Which orders have a difference, and is it a delay, a loss, an excess or a bookkeeping issue?
3. What caused it, who should fix it, and how much money is at stake?
4. What should be done, by whom, with what evidence and approval, and where is no action needed?
5. Which collection channels serve the merchant best?

The case also sets the boundary: this is not a full accounting or payment platform, but a focused solution for a merchant's revenue assurance journey that shows how it could support a bank's merchant services (Case §2).

### 1.2 Market context

All facts in this section come from desk research carried out on 10 December 2026 (RN09), on 15 December 2026 for the SME segment (RN11) and on 21 December 2026 for the five pains (M64 to M79). The last column of each table says which segment or population a fact is about. A survey figure describes the people who answered it: a vendor's own sellers, the enterprises that responded, or consumers. It is never read as a share of the whole market. Section 1.3 draws the conclusions, including what the evidence does not support.

**The SME segment: the strongest facts** (RN11, "Ten strongest facts for the BRD")

| # | Market fact | Source | Source date | Segment or population |
|---|---|---|---|---|
| M35 | For trade and services, an SME has no more than 100 employees with social insurance and annual revenue of no more than VND 300bn or total capital of no more than VND 100bn. Micro: no more than 10 employees and VND 10bn of revenue or VND 3bn of capital. Small: no more than 50 employees and VND 100bn or VND 50bn, and not micro (Decree 80/2021/NĐ-CP, Art. 5, in force 15 Oct 2021). The Statistics Office still applies these criteria in its Enterprise White Book 2026 | [N01], [N02] | 26 Aug 2021 (decree); 6 Oct 2026 (White Book) | Legal definition |
| M36 | Vietnam had 1,017,056 active enterprises at 31 December 2025 (up 8.2%), 363,585 of them in "wholesale and retail; repair of motor vehicles and motorcycles", up 10.6% on 328,793 in 2024. Retail is not shown separately | [N02] | 6 Oct 2026 | All enterprises; wholesale and retail section |
| M37 | Of 838,753 enterprises with business results at 31 December 2024: micro 562,521 (67.1%), small 223,290 (26.6%), medium 30,746 (3.7%), large 22,196 (2.6%). SMEs are therefore 97.4% (computed in RN11 from these counts). The White Book does not cross size with sector, so the SME share inside wholesale and retail is not published | [N02] | 6 Oct 2026 | All enterprises |
| M38 | The tax authority manages e-commerce data on over 104,000 enterprises and over 1 million households and individuals; tax collected from e-commerce reached VND 241,000bn by the end of October 2026, up 42% (Tax Department figures, reported in the press) | [N23] | 3 Dec 2026 | Enterprises, households and individuals in the tax authority's e-commerce data; the source does not say whether all of them are sellers |
| M39 | VECOM's E-Business Index 2026 (data for 2025) surveyed "thousands of enterprises and individuals", sample size and sector mix not stated. Of responding enterprises, 52% sell through social networks, 46% have their own website, 25% sell on e-commerce platforms and 17% have a mobile sales app. From 2023 to 2025 the shares were 58%, 52%, 52% for social networks, 44%, 46%, 46% for a website, and 24%, 26%, 25% for platforms. The report gives no share using two or more channels and no breakdown by size or sector | [N03] | 27 May 2026 (page); 23 Jul 2026 (PDF) | Responding enterprises |
| M40 | Payment methods used by the same responding enterprises in e-commerce, 2025: internet-banking transfer 91%, cash 85%, e-wallet 27%, domestic card 19%, international card 16% | [N03] | 27 May 2026 | Responding enterprises |
| M41 | 88% of the same responding enterprises use accounting and finance software; 18% use POS software, 14% ERP, 24% CRM | [N03] | 27 May 2026 | Responding enterprises |
| M42 | Marketplace fees rose in May 2026. TikTok Shop, from 9 May: transaction fee 6% (from 5%), Voucher Extra fee 4% (from 3%) capped at VND 50,000 per product, and higher commission by category. Shopee: processing fee for some prepaid methods from 4.91% to 6%. Lazada, from 26 May: processing fee from 5% to 6% and a new fee of VND 3,000 per successful order. Shop owners quoted by the press say total Shopee fees rise from 24.5% to over 30.5% of order revenue before advertising | [N06], [N08] | 4 and 23 May 2026 | Marketplace sellers |
| M43 | After recording "many reports" in May 2026 about platforms adjusting fees or adding new ones, the National Competition Commission asked Shopee not to apply its series of new fees to sellers, among them a visibility programme planned from 29 May 2026 that would deduct 1% (sellers could choose 1 to 50%) of each successful order's revenue before payout. Shopee itself proposed postponing the programme | [N07] | 30 May 2026 | Marketplace sellers |
| M44 | Platforms that take orders and payments withhold, declare and pay tax for household and individual sellers, under Art. 13 of the Tax Administration Law 108/2025/QH15 (applied from 1 January 2026) and Art. 43 of Decree 252/2026/NĐ-CP, as reported by the press; the legal texts were not read. Neither report says platforms withhold for enterprises. The earlier rule, Decree 117/2025/NĐ-CP, had the same scope and is marked as no longer in force on the page RN09 relied on | [N23], [N22], [N15], [S40] | 3 and 5 Dec 2026 (press); 9 Jun 2025 (Decree 117); 11 Jun 2025 (LuatVietnam page) | Households and individuals |
| M45 | The Finance Ministry's economics magazine writes that, from the amount transferred alone, a seller finds it hard to work out the gap against the original order value: whether it comes from a customer return, a cost, or tax withheld by the platform | [N22] | 5 Dec 2026 | Online sellers |
| M46 | VPBank already advertises reconciliation to small merchants. Shop Thịnh Vượng Pro offers "automatic real-time reconciliation with the VPBank account", revenue by employee, store or sales channel, free e-invoices and tax filing [N30]. The SME QR Payment page says static or dynamic QR can be created on VPBank NEOBiz, offers a "Zero Fee" programme for merchants registering for QR Payment in 2026, names "hard to control and reconcile cash flow" as the problem and "easy reconciliation" as a benefit, and states no settlement time [N31] | [N30], [N31] | 2 Jul 2026; 1 Jan 2026 | VPBank; household businesses, shop owners and SMEs |

**Online sales and sales channels**

| # | Market fact | Source | Source date | Segment or population |
|---|---|---|---|---|
| M1 | The Ministry of Industry and Trade's e-commerce department projects e-commerce in Vietnam at about USD 31bn in 2025, up 25.5%, about 10% of retail (reported in the press) | [S01] | 30 Dec 2025 | Whole market |
| M2 | VECOM puts e-commerce at USD 32bn in 2024 (up 27%), with online goods retail at USD 22.5bn, 12% of retail [S46], and at USD 38.5bn in 2025, up 21% [N03]. The ministry's and VECOM's series differ in method, so both are cited with their publishers | [S46], [N03] | 29 Dec 2025; 27 May 2026 | Whole market |
| M3 | e-Conomy SEA 2025 (press coverage): video commerce in Vietnam has 650,000 sellers and 1.3bn transactions | [S02] | 26 Nov 2025 | Online sellers in general |
| M4 | YouNet: gross merchandise value on the four large marketplaces reached VND 458.16tn in 2025 (up 26%), while sellers with revenue fell 5.6% to about 672,000 | [S55], [S56] | 12 and 13 Feb 2026 | Marketplace sellers |
| M47 | Metric, which counts shops rather than sellers or firms: shops with orders on the four large platforms fell to 601,780 in 2025 (down 7.43%), while sales rose 34.75% to VND 429.7tn [N34]. In the first nine months of 2026, 661,200 shops had orders (up 16.74%) and sales were about VND 442,000bn (up 44.47%); in Q3 2026, 470,300 shops had orders, 2.47% fewer than in Q2. Mall shops were 3.54% of storefronts on Shopee and TikTok Shop but 36.8% of their sales in the first nine months of 2026 [N33] | [N34], [N33] | 8 Jul 2026; 28 Oct 2026 | Marketplace shops (enterprises and households not separated) |
| M5 | In a survey by the sales-software vendor Sapo of about 15,000 of its own customers (2024), 77% sell on at least one online channel; 2025 expansion plans were social media 28%, marketplaces 23%, TikTok Shop 21%. Vendor survey of its own customers, low confidence | [S48] | 10 Jul 2025 | Sapo's own sellers |
| M48 | Sapo's survey of 15,000 of its own sellers about 2025: household businesses were 74.11% of sellers; unregistered sellers fell from 24.6% to 12.0%; 51.6% invest most in offline sales and name it their top channel; 2026 expansion plans: social 58.23%, marketplaces 41.46%, own website 28.8%, physical store 28.16%. Vendor survey of its own customers, low confidence | [N04] | 30 Jan 2026 | Sapo's own sellers, mostly household businesses |
| M49 | The only share found for selling on several channels at once is old: Sapo's survey of about 15,000 of its retailers (2022 data) put it at 57.7%, with 23.3% store-only and 17.4% online-only. Vendor survey, low confidence | [N05] | 6 Jan 2023 | Sapo's own retailers |
| M50 | MB states that it serves "over 1.5 million" multi-channel business customers and launched a suite for them, including loans against sales revenue while marketplace proceeds are pending; no definition of the customers and no reconciliation feature are given. The count exceeds the 1,017,056 active enterprises (M36). **Inference** (RN11 Q2, from N25 and M36): MB's count must include households or individuals; MB does not say so | [N25] | 10 Dec 2026 | MB's customers (bank's own claim) |
| M6 | Sales-software vendors state their own user counts: KiotViet "over 300,000 sellers", Sapo "over 230,000". Vendor claims, low confidence | [S60], [S66] | 17 Jun 2025; undated | Small shops and household businesses |

**How merchants collect money, and when they are paid**

| # | Market fact | Source | Source date | Segment or population |
|---|---|---|---|---|
| M7 | About 15 million VietQR transfers a day in November 2025; QR payments up 61% in count and more than 150% in value in the first nine months of 2025. The same source calls the number of QR acceptance points "very modest" and gives no figure | [S57] | 24 Nov 2025 | Whole market |
| M8 | NAPAS 2025: transaction volume up 24%, value up 8%; ATM withdrawals down 29% | [S05] | 21 Jan 2026 | Whole market |
| M9 | Published shares of cash on delivery (COD) do not measure the same thing and cannot form a trend: over 80% of payments in 2022 [S13]; about 67% of transactions in 2024 [S09]; 35% of surveyed adults prefer COD in 2025 [S04]; 16% of e-commerce payments in 2025 on a vendor page citing Worldpay, method not stated [S07]; 77% of VECOM's consumer respondents pay COD for online purchases, as many as pay by transfer (77%) [N03] | [S13], [S09], [S04], [S07], [N03] | 15 Mar 2024; 17 Dec 2025; 23 Jun 2025; undated; 27 May 2026 | Buyers and sellers in general; consumers |
| M51 | Sapo says about 70% of its sellers' 2025 transactions were non-cash, mainly QR transfers, and in the same paragraph that cash and COD are still the two most common methods on most sales channels, from offline, website and social networks to marketplaces; e-wallets are more widely accepted but not yet a main method. Vendor statement, low confidence | [N04] | 30 Jan 2026 | Sapo's own sellers, mostly household businesses |
| M10 | Carriers set their own COD remittance schedules. GHTK lets the seller choose a schedule from weekly to monthly and transfers within 24 hours of the reconciliation email [S10]. GHN pays daily, Monday to Friday, by default, and a seller who has not been paid must supply a 7-working-day bank statement [S12]. J&T's general terms state no remittance period or COD fee rate [N12]. Carrier-stated terms | [S10], [S12], [N12] | 30 Sep 2025; undated; undated | Sellers using COD |
| M52 | No official marketplace payout period was found. Shopee's own seller page says sellers withdraw after the order is completed and Shopee has paid, with no period [N10]. A sales-software vendor flags a Shopee order as overdue when no money reaches the Shopee wallet more than 4 days after successful delivery, and tells TikTok Shop sellers to check against each shop's payment cycle, giving 3, 7 or 15 days as examples [N11] | [N10], [N11] | 22 Mar 2026; 1 Apr 2025 | Marketplace sellers |
| M11 | A sales-software vendor says manual COD reconciliation in Excel is workable only under about 30 orders a day with one carrier. Vendor blog, low confidence | [S49] | 14 Aug 2026 | Sellers using COD |
| M12 | A lawyer's opinion piece argues that COD money collected by a carrier is third-party property, and that the draft E-commerce Law had no segregation or remittance deadline. Opinion, low confidence | [S14] | 25 Oct 2025 | Sellers using COD |

**Enterprises, household businesses and who does the books**

| # | Market fact | Source | Source date | Segment or population |
|---|---|---|---|---|
| M13 | 940,078 enterprises were active at 31 December 2024, of which SMEs are nearly 98%. Updated by M36 and M37 | [S58] | 28 Feb 2025 | All enterprises |
| M14 | The number of active enterprises passed 1 million in 2025 | [S53] | 12 Jan 2026 | All enterprises |
| M53 | The wholesale and retail section had 321,284 enterprises with business results and 2,131,449 workers in 2024, about 6.6 workers per enterprise (computed in RN11). In 2024, 35.5% of micro enterprises made a profit and 48.2% a loss, against 66.1% and 32.8% of small enterprises | [N02] | 6 Oct 2026 | Wholesale and retail section; micro and small enterprises |
| M54 | Circular 58/2026/TT-BTC, in force from 1 July 2026: a micro enterprise needs no chief accountant, may assign relatives of its managers to do the accounting, or may hire an accounting service; household businesses may opt in (as reported) | [N18] | 28 May 2026 | Micro enterprises |
| M55 | Average monthly income of workers in enterprises, 2024: VND 11,327,000 in wholesale and retail; VND 7,903,000 in micro, VND 9,989,000 in small and VND 11,795,000 in medium enterprises (all sectors) [N02]. WageIndicator gives VND 7,001,293 to VND 17,346,345 a month for most accountants in 2026, without method or sample [N32] | [N02], [N32] | 6 Oct 2026; undated (2026) | Enterprise workers; accountants |
| M15 | About 5 million household businesses, about 3.6 million of them tax-managed (press, unattributed background) | [S59] | 10 Jan 2026 | Household businesses |
| M16 | Decree 68/2026/ND-CP, in force from 5 March 2026, ends the lump-sum tax regime: household businesses declare actual revenue. According to the Finance Ministry's newspaper, they must also notify the tax office of every business bank account and e-wallet (this wording was not read in the decree itself) | [S15] | 10 Mar 2026 | Household businesses |
| M17 | Decree 141/2026/ND-CP replaces the VND 500 million threshold of Decree 68 with VND 1 billion | [S16] | 26 May 2026 | Household businesses |
| M18 | In the first nine months of 2025, over 18,500 household businesses moved from lump-sum tax to declaration, and over 133,000 registered to use cash-register e-invoices | [S17] | 21 Oct 2025 | Household businesses |

**VPBank**

| # | Market fact | Source | Source date | Segment or population |
|---|---|---|---|---|
| M19 | VPBank's Annual Report 2025 reports about 200,000 SME customers (up 30%) and names micro SMEs as its market-expansion segment. Its five 2026 pillars include "building a modern Merchant ecosystem and acquiring services"; data and AI are described as the overarching foundation, including using transaction data and AI to shorten time-to-funding | [S26] | Mar 2026 | VPBank; SMEs |
| M20 | The same report describes a VND 20 trillion package (V20000) for household businesses, and a CASA balance of VND 96,301bn, a ratio of 15.3%, bank-wide | [S26] | Mar 2026 | VPBank; household businesses |
| M21 | VPBank publishes an acceptance fee schedule, effective 1 August 2026 (notice of 24 July 2026), excluding VAT. Examples: VietQR Pay 0.3%; POS and softPOS domestic debit card 0.7%; EcomPay domestic debit card 0.7% plus a gateway fee of VND 1,500 per transaction. The "Zero Fee" programme for merchants registering for QR Payment in 2026 (M46) may differ from the MerchantQR promotion that ended on 26 November 2026 [S25]; the schedule applies outside promotions | [S27], [S28], [S25], [N31] | 24 Jul 2026; 4 Sep 2026; 1 Jan 2026 | VPBank acceptance services |
| M22 | No VPBank page opened states a settlement time or describes a settlement or reconciliation file or API. Only press says MerchantQR funds arrive "near real time"; MerchantQR has a Merchant Zone Portal for tracking and reconciling QR money [S25]. VPBank's QR Payment page says dynamic QR can be created on NEOBiz but does not say whether a dynamic QR carries an order reference that comes back in a statement or settlement file [N31]. This corrects RN09, which found no dynamic QR on VPBank's pages | [S25], [N31] | 4 Sep 2026; 1 Jan 2026 | VPBank acceptance services |
| M23 | VPBank offers an e-invoice overdraft of up to VND 500 million, from 1.7% a month, with approval in 2 to 3 minutes, based on input and output invoices and financial statements | [S35] | 1 Aug 2026 | SMEs |
| M24 | NEOBiz serves more than 140,000 businesses. Separately, "over 2,000 businesses and household businesses" use VPBank's "payment solutions", about VND 6,000bn in 2025; that sentence sits in a paragraph about corporate cards and is not the size of VPBank's acquiring base, for which no public figure was found. VPBank's results release for the first nine months of 2026 gives no SME customer count, merchant count or acquiring data [N29] | [S61], [N29] | 3 Jul 2026; 19 Oct 2026 | VPBank |

**Existing solutions**

| # | Market fact | Source | Source date | Segment or population |
|---|---|---|---|---|
| M25 | Techcombank links its shop QR to eight sales-software packages and reconciles its own QR money automatically | [S51], [S52] | undated; 13 Mar 2026 | Household businesses |
| M26 | VPBank's Shop Thinh Vuong shows QR revenue by product, shift or store | [S23] | undated (2026) | Household businesses |
| M27 | SePay offers a virtual account per order with a webhook for transfer matching, with several banks (VPBank is not in its list) | [S63] | undated | Larger online sellers and developers |
| M56 | Banks launched or relaunched small-merchant tools in 2026. OCB Smart Merchant states that reconciliation, refunds, debt clearing and transaction management are integrated, records QR, SmartPOS and PhonePOS payments automatically, and syncs with sales and e-invoice software; its terminals also take e-wallet payments [N27], [N28]. SeABank's SeAPayment offers per-store QR and per-order dynamic QR with a preset amount, voice alerts and multi-store reports, with no marketplace or COD link [N26]. MB's suite for multi-channel sellers is in M50 | [N27], [N28], [N26] | 27 Feb 2026; 10 Mar 2026; 21 Apr 2026 | Households and SMEs; shops with high volume |
| M57 | Accounting and sales software each reconcile one flow. MISA AMIS Kế toán matches bank statements to the ledger, with VPBank among the connected banks, and mentions no sales orders, marketplaces, COD or gateways [N20]; MISA claims "over 250,000" organisational customers [N21]. Sapo flags unpaid marketplace orders [N11], shows COD reconciliation status for one carrier at a time [N19] and imports marketplace reconciliation files uploaded by hand [N37]. Nhanh.vn reconciles shipments sent through it with the carrier and posts entries to its accounting module, with no marketplace, bank or gateway coverage [N36]. Vendor pages, low confidence | [N20], [N21], [N11], [N19], [N37], [N36] | 4 Dec 2026; undated; 1 Apr 2025; 3 Dec 2025; 25 Jun 2025; undated | Enterprises using MISA; sellers using Sapo or Nhanh.vn |
| M28 | Global comparables reconcile payouts to deposits (Stripe [S30]), compare statements to the books with AI (Intuit [S64]) or match one provider's payouts (Xero with Stripe, 2017 [S65]). A2X summarises marketplace and PayPal payouts into entries matched to bank deposits, and sells a separate order-to-cash reconciliation product for high-volume brands; it covers Western platforms, with no COD or carriers [N24]. None handles COD or carriers | [S30], [S64], [S65], [N24] | undated; undated; 2 Aug 2017; undated | Outside Vietnam |

**Evidence of the pain**

| # | Market fact | Source | Source date | Segment or population |
|---|---|---|---|---|
| M29 | A survey by Adyen with YouGov of 435 Australian SME decision-makers found about 6 hours a week lost on accounting and reconciliation tasks together, and 73% call reconciliation a significant frustration. Vendor-sponsored, Australian, a wider task than reconciliation alone | [S31] | 12 May 2025 | SMEs, Australia |
| M58 | The only Vietnamese time figure found: data entry, reconciliation and error handling "can take one to several hours each day" for household businesses with dozens or hundreds of daily transactions. Unattributed, and covers more than reconciliation | [N39] | 21 Apr 2026 | Household businesses |
| M59 | A seller quoted in the press: a fee rise of 1 to 2% is a very large sum over thousands of orders a month [N06]. Shop owners describe margins near break-even [N08] | [N06], [N08] | 4 and 23 May 2026 | Marketplace sellers |
| M60 | Incidents with COD and e-wallet money: in August 2021 GHN deducted shipping fees from COD transfers without clear notice, so the COD shown in its app differed from the money shops received, and it refunded in later sessions [N35]; a carrier branch employee kept COD and marked delivered orders as lost, appropriating VND 39,531,567 [N13]; two delivery staff in Tuyên Quang were charged over COD from 34 orders [N14]; an e-wallet states that some successful customer payments were not recorded to the store's account [N38] | [N35], [N13], [N14], [N38] | 10 Apr 2022; 22 Apr 2025; 19 Sep 2026; 7 Feb 2024 | Sellers using COD; merchants using an e-wallet |
| M30 | The Region I minimum wage from 1 January 2026 is VND 25,500 an hour (Decree 293/2025/NĐ-CP) | [S41] | 11 Nov 2025 | All employers |

**Rules that bear on the product and on enterprises** (used again in section 6.6)

| # | Market fact | Source | Source date | Segment or population |
|---|---|---|---|---|
| M31 | Circular 15/2024/TT-NHNN, Article 6 (consolidated text): a customer has at least 60 days to raise a complaint about a payment transaction; the provider resolves it within 30 working days at most; compensation follows within 5 working days of the result | [S20] | 30 Jun 2026 | Payment service providers and their customers |
| M32 | The Personal Data Protection Law 91/2025/QH15 is in force from 1 January 2026 | [S44] | 5 Dec 2025 | Everyone processing personal data |
| M33 | Decree 356/2025/ND-CP, as summarised by two law firms (the decree itself was not read): a transfer of personal data to a third party needs an agreement with the recipient; a cross-border transfer needs an impact assessment; household businesses and micro-enterprises are exempt from some duties, but not if they process sensitive data, sell data-processing services or reach 100,000 data subjects | [S19], [S45] | 3 Mar 2026; Jan 2026 | Everyone processing personal data |
| M34 | Consumer Protection Law 19/2023/QH15, Article 38: a 30-day refund by the original method applies when a consumer ends a distance contract because the seller's information was inaccurate or incomplete. It is not a general refund deadline | [S42] | 20 Jun 2023 (law date) | Online sellers |
| M61 | Decree 248/2026/ND-CP details the E-commerce Law 122/2025/QH15; none of the 17 matters listed in its Art. 1 names seller payout timing or COD remittance (only pages 1 and 2 read) | [N16] | 30 Jun 2026 | Platforms and sellers |
| M62 | As summarised by an adviser, a provincial tax office applies the rule that, from 15 December 2025, a single payment of VND 5m or more needs non-cash payment evidence for an enterprise's expense to be deductible for corporate income tax. The rule concerns an enterprise's own costs, not its sales revenue | [N17] | May 2026 | Enterprises |
| M63 | Decision 2368/QĐ-TTg (issue date not given in the source) targets information sharing by all intermediary e-commerce platforms and social networks by 2029 to 2030, and a project under it targets electronic identity verification of all sellers, livestream sellers and affiliate marketers in 2027 to 2028 (as reported) | [N22] | 5 Dec 2026 | Platforms and online sellers |

**Market facts added on 21 December 2026, for the five pains of section 1.6.** The sources were opened on 21 December 2026 (Appendix B.4, N40 to N57). Each fact describes a mechanism or a case; none measures how often a pain occurs.

| # | Fact | Source | Date | Population |
|---|---|---|---|---|
| M64 | Households and individuals whose 2026 revenue is VND 1bn or less notify their actual 2026 revenue by 31 January 2027 on Form 01/TKN-CNKD. The threshold counts revenue from every platform, account and channel; sellers are told to keep order, return, refund and cancellation data to reconcile. A press report of the Tax Department's guidance; the legal text was not read | [N41] | 29 Nov 2026 | Household businesses and individuals |
| M65 | The Tax Department tells households to add the revenue of every channel, including the part a platform withheld tax on, to test the VND 1bn threshold; e-commerce tax collected in the first ten months of 2026 was VND 241,000bn, up 42%. A household of VND 1bn or less lists the tax a platform withheld on Form 01/TKN-CNKD to have it refunded or offset | [N23], [N42] | 3 Dec 2026; 27 Nov 2026 | Household businesses |
| M66 | Đắk Lắk: 31 cases whose revenue through electronic transactions exceeded the revenue declared were charged VND 487M of back tax and fines; 4,158 households were penalised in 2025, over VND 34.17bn. The article does not say whether the gaps were deliberate or came from not reconciling | [N50] | 25 Jun 2026 | Household businesses |
| M67 | The tax authority does not treat all money into an account as revenue; it compares invoices, books and related data. Two household owners in Hanoi describe sales and personal money as mixed and hard to separate until they opened a separate business account. Two accounts, not a survey | [N43] | 1 Dec 2026 | Household businesses |
| M68 | Payout schedules vary by shop. TikTok Shop settles 1, 3, 8 or 15 days after delivery by shop tier since 9 June 2026, and up to 30 days on unusual activity; GHTK lets a shop choose COD sessions from three times a week to once a month and holds the money of disputed orders | [N45], [N46] | 1 Jul 2026; 14 Oct 2025 | Marketplace and COD sellers |
| M69 | A carrier, GNN Express, stopped trading in 2018 owing VND 5.5bn of COD to over 600 customers, mostly shop owners, one of them owed over VND 250M; its management said COD money had been used for the company's operations. Old and one small carrier: an example of counterparty risk, not a rate | [N40] | 4 Sep 2018 | COD sellers |
| M70 | Shopee nets its fixed, transaction and service fees from revenue before the money reaches the seller's wallet. Fees changed three times in May 2026 (Shopee on 1 and 29 May, TikTok Shop on 9 May); some sellers put total platform fees at 23% to 24% of revenue before advertising (no survey or sample: low confidence) | [N51], [N44] | 28 May 2026; 16 May 2026 | Marketplace sellers |
| M71 | A Ministry of Industry and Trade draft puts the reference total of mandatory and programme fees at 25.5% to 34.3% of order value (Shopee 33.3% to 34.3%, TikTok Shop 30.5% to 32%, Lazada 27% to 31%, Tiki 25.5% to 29%), advertising included. VCCI calls for transparency to correct the information asymmetry between platforms and small sellers. A reference total, not what every shop pays | [N47] | 8 Nov 2026 | Marketplace sellers |
| M72 | 61.2% of 150 SMEs surveyed in the north find their systems hard to integrate and handle the work by hand | [N48] | 26 Jun 2026 | SMEs in the north |
| M73 | A firm in Ho Chi Minh City advertises for an accountant to follow late or held money on four marketplaces and match it with bank statements, at VND 10M to 14M a month. One job advertisement, not a statistic | [N49] | 19 Nov 2026 | Marketplace sellers |
| M74 | About 15 million VietQR transfers a day (all transfers, not only sellers'); a personal QR transfer does not separate business from personal payments, and banks describe QR transfers as short of reconciliation data and hard to trace. Many households still receive sales money in personal accounts (the article's statement, with no share) | [S57], [N58] | 24 Nov 2025; 27 Oct 2025 | Sellers who collect by transfer |
| M75 | People used an app to show shop owners a fake "transfer successful" notice after scanning the shop's QR code; the article gives no number of victims or amount | [N55] | 29 Jun 2026 | Shops that collect by QR |
| M76 | Tools already flag differences. Sapo flags marketplace orders not paid on time [N11] and reconciles platform-withheld tax for Shopee and TikTok Shop (only the description was read) [N54]; MISA eShop flags delivered orders with no money, fees charged wrongly and refunds not paid [N53]; VAR eCOM sells three-way reconciliation of marketplace, bank and accounting software against the published fee tables [N52]. None of the pages read describes telling a partner's overcharge from a stale rate in the books, or following a case until the money and the books close | [N11], [N52], [N53], [N54] | 1 Apr 2025; 23 Sep 2026; 18 Nov 2026; undated | Online sellers |
| M77 | Counter-evidence for wrong deductions: no 2025 or 2026 press report of platforms or carriers deducting wrongly at scale was found, and a reconciliation vendor writes that payout differences come from fees and withheld tax, not from platforms' errors | [N52] | 23 Sep 2026 | Marketplace sellers |
| M78 | A return after the invoice was issued needs an adjustment invoice (Circular 91/2026/TT-BTC, Art. 10(5)(c.1)), and a platform offsets the tax it withheld on cancelled or returned transactions (Decree 252/2026/NĐ-CP, Art. 45(2)), as reported | [N56] | 9 Dec 2026 | Online sellers |
| M79 | The National Competition Commission received 144 consumer reports about e-commerce in nine months of 2025; refunds were the largest group, 31 reports (21.5%; the article says 19%). The reporters are consumers, so this is evidence of the risk to customers, not a seller's account | [N57] | 21 Oct 2025 | Consumers |

### 1.3 How far the evidence carries the chosen focus

**What the evidence supports**

- **A multi-channel seller faces several payout regimes.** Among enterprises that answered VECOM's survey, about half sell through social networks or their own website and a quarter on platforms (M39); almost all accept transfers and most accept cash (M40). Each holder of the money pays on its own schedule, and the schedule varies by shop: TikTok Shop's tiers, GHTK's sessions chosen by the shop (M68), carriers' own COD schedules (M10); no official marketplace payout period was found (M52). Marketplace fees are netted before payout, changed three times in May 2026, and reach a reference total of 25.5% to 34.3% of order value in a ministry draft (M42, M43, M70, M71).
- **Firms already pay to reconcile by hand.** 61.2% of 150 northern SMEs surveyed handle the work by hand for want of integrated systems (M72), and one firm advertises for an accountant to match four marketplaces' payouts with bank statements (M73). Neither is a measure of time or money lost.
- **Why now, for household businesses.** Households with 2026 revenue of VND 1bn or less notify actual revenue by 31 January 2027, the threshold counts every channel, platform-withheld sales included, and the platform-withheld tax is claimed back on the same form (M64, M65). Gaps between electronic receipts and declared revenue are already charged back tax and fines (M66), and owners describe sales and personal money in one account as hard to separate (M67). The tax authority's e-commerce data cover over 1 million households and individuals (M38), and VPBank runs a dedicated package for them (M20).
- **Why now, for micro enterprises.** As reported, platforms withhold tax for households and individuals, not for enterprises (M44). **Inference** (RN11 Q7, from M38 and M44): an enterprise declares its platform revenue itself while the tax authority holds platform data on it, so reconciling payouts to declared revenue is its own task. From 1 July 2026 a micro enterprise may hire an accounting service and needs no chief accountant (M54), which is why the primary user is the person who does the books (section 1.5).
- **The size of the segment.** Only a ceiling can be stated for enterprises: at most the 363,585 enterprises of the wholesale and retail section (M36), or the 104,000 enterprises in the tax authority's e-commerce data if every online seller is in it (Assumption A-16). No count of multi-channel household businesses was found. **Inference** (RN11 Q9, from M36 and M38): this is a ceiling, not a market size, and it is not used as one.
- **VPBank.** VPBank reports about 200,000 SME customers and a 2026 merchant and acquiring pillar (M19). Its fees are public and dated (M21), and it advertises reconciliation of the money that passes through its own accounts (M46). Its settlement times, any settlement or reconciliation file, and whether a dynamic QR carries an order reference are not published (M22), so every statement about them is an assumption.
- **Existing solutions flag differences.** Sapo and MISA eShop flag unpaid orders, wrong fees and unpaid refunds; Sapo reconciles platform-withheld tax; VAR eCOM checks payouts against published fee tables (M76); banks reconcile their own money (M25, M26, M46, M56); per-order QR and virtual accounts match new transfers (M27). **Inference** (from M76, M57 and the competitor table in section 1.8): none of the pages read ties each difference to the contract term in force, the action, the approver and the close, or tells a partner's overcharge from a stale rate in the books. It is drawn from the pages opened on 10, 15 and 21 December 2026, not from a survey of every product.

**What the evidence does not support**

- **No user has been asked.** The five pains of section 1.6 are market evidence, not yet confirmed with users. Section 1.6 lists the planned check.
- **The pain is described, not measured.** No Vietnamese figure measures reconciliation time or money lost or received late; the one time figure is unattributed and concerns households (M58). The press documents fee pain more than reconciliation pain (M42, M43, M59). **Inference** (RN11 Q5): every pain in section 1.6 is described in kind, not by frequency.
- **Wrong deductions at scale are not documented.** No press report of platforms or carriers deducting wrongly at scale was found, and a reconciliation vendor attributes payout gaps to fees and withheld tax (M77). If a pilot finds few wrong deductions, pain #4 narrows to knowing the effective fee per channel (section 6.6).
- **The tax gaps may not come from failing to reconcile.** The Đắk Lắk article does not say why receipts exceeded declared revenue (M66). Households of VND 1bn or less pay no tax on that revenue and the notification is free to file, so the payer for pain #1 may be the bank more than the merchant (section 1.6).
- **Tools already exist for much of the money.** About 70% of Sapo sellers' 2025 transactions were non-cash, mainly QR transfers (M51); banks reconcile their own share (M25, M46, M56); sales software flags overdue and unpaid orders (M76). The gap left is the cross-holder view, the cause tied to the contract and the follow-up to close.
- **The segment is already courted, including by VPBank.** MB targets multi-channel sellers by name (M50); OCB and VPBank itself advertise reconciliation to SMEs or shops (M46, M56); SeABank offers per-order dynamic QR and payment tracking (M56).
- **No rule forces enterprises to reconcile payouts.** No rule found requires it; for enterprises the pressure is indirect, through tax data (M38, M44).
- **"They use COD and several payment providers" is only partly supported.** COD is supported for small sellers generally and on the consumer side, not measured for enterprises (M9, M40, M51). Transfers and cash are near-universal among responding enterprises, while e-wallets (27%) and cards (16% to 19%) are used by a minority (M40).

### 1.4 What the organisers' data package shows

These are dataset observations. They describe the sandbox the product is built and judged on, not the market.

| Observation | Figure | Where it comes from |
|---|---|---|
| Size of the package | 40 merchants (16 household businesses, 24 companies), 2,400 orders, 1 September to 2 December 2026 | Case §4 |
| Orders with no difference | 1,813 | Dataset observation (RN08 §0) |
| Orders only waiting: 219 inside their payout window and 1 COD order not yet delivered | 220 | Dataset observation (RN08 §0, §E.3) |
| Exceptions | 367 | Dataset observation (RN08 §0) |
| Money owed to merchants by the exceptions | VND 62,569,719 | Dataset observation (RN08 §0) |
| Money held by merchants that belongs to customers | VND 17,436,254 | Dataset observation (RN08 §0) |
| Parts of the VND 62,569,719 owed: VND 43,483,557 by contract; and the parts that are not plain facts: provisional (8 mis-linked pairs awaiting a person's confirmation); projected (held payments, dated by the team's own rule); by the cash-drawer reporting convention; resting on an assumed card rail | VND 7,419,000; VND 10,560,034; VND 1,022,000; VND 85,128 | Dataset observation (RN08 §0, §A.2) |
| Exceptions by kind: loss or money at risk; excess; bookkeeping issue | 181; 30; 156 | Dataset observation (`mra assess` on the data package; README, Status). Each of the 8 mis-linked pairs counts one order as a loss and the other as a bookkeeping issue (R-08) |
| Orders that would be wrongly flagged as overdue if the one-business-day grace were dropped | 75 orders, VND 35,923,664 | Dataset observation (RN08 §E.3, §H.3) |
| Open receivables that belong to orders only waiting; exceptions with no open receivable | 220 of 451; 136 | Dataset observation (Proposal §3) |
| Orders where the provider charged more than the contract allows, while the books copied the bank and look balanced | 15 | Dataset observation (Proposal §3) |
| Orders where the provider charged the correct new MoMo rate and the books still use the old one | 15 | Dataset observation (Proposal §3) |
| Payments where the merchant's system and the payment gateway name different orders | 8 | Dataset observation (Proposal §3; RN08 §D10) |
| Unresolved differences by channel family: in-store (POS), own website (WEB), marketplace, food delivery | 171; 95; 67; 34 | Dataset observation (RN08 §F.3) |
| Match rate, household businesses against companies | 82.7% against 83.5% | Dataset observation (RN08 §F.3) |

**Direct checks on four causes.** These are dataset observations, each computed straight from the data package by the method in the second column. The net and shortage figures equal those `mra assess` prints.

| Cause | Method | Result |
|---|---|---|
| Duplicate capture | Take the successful captures of one order with the same gateway reference, set the first aside and look in the refunds table | 15 extra captures; VND 9,129,000 charged to customers; VND 9,078,128 net of deductions |
| Cancellation not refunded | Take the cancelled orders that were paid and have no refund record for the payment | 15 orders; VND 8,761,000 paid by customers; VND 8,358,126 net of deductions |
| Part payment | The customer payable less the amount captured on the payment with status `partial` | 18 payments; VND 1,894,000 still short before verification |
| Cash drawer shortage | The merchant days on which the counted cash is below the expected cash | 15 merchant days; VND 1,022,000 short in all |

**What customers paid, and the net the merchant holds.** The two excess causes, duplicate capture and cancellation not refunded, total VND 17,436,254 net of deductions: this is the money the merchant holds that belongs to customers. The customers paid VND 17,890,000 for those orders, and the refund owed to a customer is the amount the customer paid. The difference of VND 453,746 is what was taken off those payments before payout: payment fees VND 197,564, marketplace commission VND 265,822, marketplace shipping fees VND 35,000 and withholding VND 15,360, less VND 60,000 that the platform added on ORD-01310 (a subsidy for a discount the customer did not pay). None of it is taken out of the refund. The net figure must not reduce what is owed to the customer (R-40).

Four findings from the data shape the requirements (Proposal §3). Each illustrates a pain of section 1.6; none is a market rate.

1. Only the date rule separates a delay from a loss. An overdue COD order and an in-window COD order look identical in the records (pain #2).
2. The contract, not the bank statement, exposes an overcharge (pain #4).
3. Some differences are not the provider's fault: on the 15 stale-rate orders the right action is to correct the books, and a claim would be wrong (pain #4).
4. Evidence can conflict. Acting on the wrong reading of a mis-linked payment means chasing a customer who has already paid (pain #3).

Owner top-ups are recorded and classified as non-sales credits: 4 bank lines, VND 320,000,000 in all, beside 160 lines of bank interest, VND 12,750,000 (`docs/generated/figures.md`, section 8). A period's revenue rebuilt from the money received must leave them out (pain #1).

### 1.5 Target segment and channel focus

The team agreed the customer, the users, the problem and the solution on 14 December 2026 (Team product proposal, §1.2; decision D-21 in RN06). On 21 December 2026 the product owner set the segment and the primary user below, on the evidence of the tax deadline for household businesses (M64) and of the size of the sellers found (M37, M48, M54); this closes Appendix C, C25 with option (b). The "Decision" column is the team's choice. The "What the evidence says" column gives, for each row, the dated facts that bear on it, or says that the row rests on an assumption.

| Criterion | Decision | What the evidence says |
|---|---|---|
| Target customer | Multi-channel household businesses and micro enterprises that sell on two to four channels, combining a marketplace with COD, an own website, social selling or a store | Small sellers are mostly household businesses: 74.11% of 15,000 Sapo sellers (M48); 67.1% of enterprises are micro (M37). The tax authority's e-commerce data cover over 1 million households and individuals and over 104,000 enterprises (M38). Any revenue band is a segment hypothesis, not surveyed; no multi-channel count was found (Appendix C, C1) |
| Which pain weighs on whom | Households of VND 1bn or less: pain #1 most. Households above VND 1bn and micro enterprises: #2, #4 and #5. Whoever collects by personal transfer: #3 | Households of VND 1bn or less notify actual 2026 revenue by 31 January 2027 and every household sums all channels for the threshold (M64, M65); they usually have no accountant (M54). Enterprises declare platform revenue themselves (M44) and have more orders, fee layers and holders of money. Inference from section 1.6, not surveyed |
| Characteristics | They sell directly online, use COD and use several payment providers, alongside marketplaces and possibly a store | Partly supported. Of responding enterprises, 52% sell on social networks, 46% have a website, 25% sell on platforms (M39); 91% accept transfers and 85% cash, while e-wallets (27%) and cards (16% to 19%) are a minority (M40). COD is not measured for enterprises (M9, M40, M51). Appendix C, C3 |
| Primary user | The person who does the books: the owner, an in-house accountant or an outside accounting service | Micro enterprises may hire an accounting service and need no chief accountant from 1 July 2026 (M54); households usually have no accountant; 88% of responding enterprises use accounting software (M41). A firm hires an accountant for marketplace reconciliation (M73). The case lists merchant accountants as a user group (Case §3) |
| Decision maker | The owner or director | Team's choice (D-21); the case lists merchant owners as a user group (Case §3). The approving roles are Assumption A-17 |
| Who pays | Hypothesis, to be tested: the merchant by subscription, or VPBank within a service package | No source. Households of VND 1bn or less pay no tax on that revenue and the notification is free, so the payer for pain #1 may be the bank (section 1.6, counter-evidence) |
| Business stakeholder | VPBank: distribution channel and beneficiary of collection services; it uses verified revenue only with the merchant's consent | About 200,000 SME customers, a 2026 merchant and acquiring pillar and the V20000 household package (M19, M20) |
| External parties | Carriers, payment gateways, e-wallets and marketplaces | Each sets its own schedule, varying by shop (M10, M68); marketplace fees are netted and change (M42, M43, M70); no official marketplace payout period was found (M52) |
| Current solutions | Excel, sales-management software, accounting software, partners' reports and bank statements | Sales software flags unpaid orders, wrong fees and unpaid refunds, and reconciles withheld tax (M76); accounting software 88% and POS software 18% among responding enterprises (M41); Excel use is not measured (Appendix C, C6) |
| Core need | Know, for each difference, whether to claim, refund, correct the books or wait, and follow it until the money and the books close | Described in kind, not measured (section 1.6; Appendix C, C7) |

**Business model of the target customer** (Team product proposal, §1.1). A seller that sells through its own website, social networks and marketplaces, possibly with a physical store. It collects by COD, bank transfer, QR, card and e-wallet. Each intermediary has its own fees, settlement time and reporting, which makes the money actually received hard to control. This is the team's description, not a measured profile: no source found gives the share of sellers on two or more channels or using all of these collection methods (M39, M40; Appendix C, C1 and C3).

**Channel focus.** The focus is the cross-channel collection mix of such a seller: direct online sales collected by COD and several payment providers, alongside marketplaces and possibly a store. The merchant's own website is one of the focus channels, not the only one (decision D-21, confirmed on 17 December 2026; Appendix C, C31). The four demonstration situations are all on the own-website channel (RN04), and the fourth is a household business. The product still processes every order of every merchant in the data package; the focus decides the story, the emphasis of the screens and the fourth situation, not what is processed (Proposal §5, §6).

**Why this focus fits the evidence.**

- The case allows a team to focus on one segment, channel family or type of difference, and asks for the choice to be justified here (Case §3).
- The dated reason to act applies to household businesses (M64), and small sellers are mostly households (M48).
- The case lists merchant accountants as a user group whose need is to "reconcile channels, correct books and prepare claims" (Case §3); in a household or micro enterprise that work falls to the owner or an accounting service (M54).
- The base merchant of the business case earns VND 1.2bn a year (section 7.3), around the household threshold.
- Dataset observation: exceptions occur on every channel family (section 1.4), and the match rate of household businesses and companies is close (82.7% against 83.5%), so a product that reconciles across channels serves both (RN08 §F.3).

**Alternatives considered** (Proposal §5; revised on 21 December 2026)

| Alternative | For | Against |
|---|---|---|
| Multi-channel SME retailers with an in-house reconciliation accountant (the focus until version 1.4) | Matches the case's merchant accountants; enterprises declare platform revenue themselves (M44) | Most enterprises are micro and may outsource their accounting (M37, M54); small sellers are mostly households (M48); the dated deadline applies to households (M64) |
| Household businesses only | Strongest dated reason to act and VPBank fit (M20, M64) | Micro enterprises carry more of pains #2, #4 and #5; no fixed demo order of the case is a household business |
| Marketplace sellers | Fee pressure is documented (M4, M42, M43, M71) | The platform holds the money, so the bank can only help with evidence (Case Appendix C); a quarter of responding enterprises sell on platforms (M39) |
| In-store payments | Closest to VPBank's POS and QR products, with published fees (M21) | No fixed demo order is in-store; no market evidence of the pain was found |

### 1.6 User pain points

On 21 December 2026 the team restated the problem as five pains of the merchant and one of the bank, replacing the pain points P01 to P08 of version 1.4. Data spread over many systems, the former P01, is the common root cause of all of them, not a pain of its own. In one sentence: the money in the account is not the revenue, and books that balance do not mean the money is all there. A multi-channel seller today cannot tell apart three kinds of money: money on its way, money lost or held by someone else, and money that is not its own.

This is market evidence, not yet confirmed with users: no interview has taken place. Each pain carries a validation mark. **Partially validated:** the obligation or the mechanism is documented in dated sources. **Weakly validated:** the mechanism is described, but nothing measures it on the seller's side. Sandbox figures are dataset observations: they illustrate the mechanism and are never a market rate.

| Pain | Who and when | Why today's tools miss it | Consequence | Market evidence | Sandbox illustration |
|---|---|---|---|---|---|
| **#1 Period close.** Revenue to declare cannot be rebuilt from the money received. Partially validated | The household owner before 31 January 2027, the first time a whole year is totalled after flat-rate tax ended; a micro enterprise's accountant at each filing | Money arrives net of fees, commission, platform-withheld tax and refunds, mixed with owner top-ups and personal transfers; declared revenue is gross across all channels. Sales software reports its own orders; Sapo reconciles withheld tax (M76); no tool found rebuilds revenue from the money and sets owner top-ups apart | Revenue declared too low or too high; the VND 1bn threshold misjudged; back tax and fines; withheld tax not claimed back | Deadline and form (M64); all-channel sum and claim of withheld tax (M65); VND 487M in 31 cases where receipts exceeded declared revenue (M66); mixed accounts (M67) | 156 bookkeeping exceptions; owner top-ups of VND 320,000,000 on 4 bank lines and bank interest of VND 12,750,000 on 160 lines, all to be left out of revenue (section 1.4) |
| **#2 Money in waiting.** Sold money sits with a carrier, platform or wallet; nobody says when it is overdue. Partially validated | The person who does the books, at each lump-sum payout; worst when stock must be bought | Each holder pays on its own schedule, varying by shop (M68, M10); no official marketplace period (M52); in the books an overdue receivable and one still in its window are both "receivable", and money that never comes leaves no bank line. Sapo and MISA eShop flag unpaid orders per platform or carrier (M76); none found dates every order by contract across every holder | Working capital stuck; money lost if the holder fails, and carriers are not licensed payment intermediaries (Case Appendix C); effort spent chasing money still in transit | A carrier stopped trading owing VND 5.5bn of COD to over 600 customers (M69); COD appropriation cases continue (M60); a firm hires an accountant to follow late or held money on four marketplaces (M73) | ORD-00047 due 14 September 2026, unpaid 79 days later; 220 of 451 open receivables are only waiting; without the day of grace, 75 orders (VND 35,923,664) would be called overdue |
| **#3 Order matching.** Money arrives without an order; an order shows paid with no money. Weakly validated | Cashier, sales staff and bookkeeper, at the end of the day | Personal QR transfers carry no order data (M74); customers pay in lumps, short or without a note; staff mark an order paid from a screenshot or a notice (M75). Per-order QR and virtual accounts cover only new orders paid through them (M27) | Goods shipped unpaid; a customer who paid is chased; hours spent searching statements | Described in kind, not measured for sellers (M74, M75); per-order QR is narrowing the pain for new orders (counter-evidence) | 8 payments that two systems link to different orders, VND 7,419,000 held provisionally: the wrong reading chases a customer who paid; 25 of 25 customer transfers matched uniquely within the 0-to-3-day window (R-15) |
| **#4 Deductions.** Payouts arrive with deductions already taken; nobody checks them against the contract. Partially validated | The accountant after each payout, above all after a fee change | Fees are netted before payout and change often (M70); booking what the bank received keeps the books balanced, so a wrong deduction never shows; only the contract or fee table in force on the transaction date does. MISA eShop flags wrong fees and VAR eCOM checks published tables (M76); none found tells a partner's overcharge from a stale rate in the books | Overcharges unseen, or a claim against a correct deduction; a small claim costs about what it recovers | Reference fees 25.5% to 34.3% of order value (M71). Counter-evidence: no report of wrong deductions at scale, and a vendor attributes gaps to fees and withheld tax (M77) | 15 orders overcharged while the books balanced; 15 orders where the books use the old rate and a claim would be wrong; 45 small cases averaging about VND 25,000, about one hour at the Region I minimum wage (M30) |
| **#5 Reversals.** A cancelled, returned, refunded or charged-back order is closed before the money and the books follow. Weakly validated | The accountant and customer service, at each cancellation, return or complaint | Four legs must close: refund the customer once, by the amount paid; fees and deductions; books and invoice (M78); any chargeback. Each sits in another system, and customers' money in the account looks like revenue. MISA eShop flags unpaid refunds (M76); no tool found follows all four legs | Complaints to the platform or the bank while the payment-complaint clock runs (M31); revenue and tax declared too high | Refunds are the largest group of consumers' e-commerce complaints, 31 of 144 (M79) | Customers paid VND 17,890,000 on 30 orders that is owed back: 15 double charges and 15 cancellations not refunded (section 1.4) |
| **PB The bank sees the money, not the orders** (VPBank's pain). Stated by the case; not checked with VPBank | Merchant-services staff and relationship managers, when a merchant asks about a payment or about collection services | The bank sees a credit when it lands, not the order behind it, and not the money a carrier, wallet or platform still holds (Case Appendix C, stage 1 and banking notes); its own reconciliation covers only its own accounts (M46) | Advice without evidence; requests handled by hand; a double charge becomes a complaint to the bank; no verified revenue for a financing conversation | VPBank's 2026 merchant pillar (M19); the case names handling time, CASA, churn and cost to serve as the bank's measures (Case Appendix C) | None: the sandbox has no bank-side records |

**Counter-evidence kept with each pain.** #1: households of VND 1bn or less pay no tax on that revenue and the form is free, so the payer may be the bank, which holds the business account, more than the merchant; the Đắk Lắk gaps may not come from failing to reconcile (M66). #2: platforms are shortening payout periods for good shops, so the pain shifts from waiting long to not knowing which order is late (M68); no market total of money held overdue or lost exists. #3: per-order QR is spreading, so REVIA's lasting role here is to move merchants onto it (F15). #4: wrong deductions at scale are not documented (M77); if a pilot finds few, the pain narrows to the effective fee per channel. #5: a merchant may not buy for this pain alone, because the refunds are not the merchant's money.

**What REVIA does for each pain.** #1: rebuilds the period's revenue from the money received, per channel and for all channels, with non-sales credits apart; a view, not a tax return (BR-08, BR-48). #2: dates every order under the contract, shows who holds the money owed and for how long, and moves an order to the exceptions when grace ends (BR-05, BR-07, BR-09, BR-11, BR-33). #3: matches in both directions and suggests candidate orders for an unmatched credit, which a person confirms; offers per-order QR in the channel advice (BR-10, BR-19, BR-36). #4: shows the contract line applied to each fee and tells an overcharge from a stale book rate, with "no claim" stated where only the books are wrong (BR-04, BR-09, BR-12, BR-14). #5: puts customer money first and closes a reversal only when its four legs are settled (BR-18, BR-25, BR-38, BR-49). PB: the channel comparison with the VPBank alternative and the consent-gated bank view (BR-20, BR-27).

**From the pain points of version 1.4.** P01 (data spread) is the root cause; P02 and P04 are within #4; P03 is #2; P05 and P06 serve #2, #4 and #5; P07 (approvals and follow-up) is within #2, #4 and #5 and BR-49; P08 (channels) is the channel recommendation, which answers #3 and the bank's pain (section 4, "Channel recommendation").

**Planned user check.** Twenty-minute talks with 3 to 5 bookkeepers: owners of multi-channel shops with COD, accountants or accounting services for shops, and household owners, with a VPBank merchant-services employee if one can be reached. The questions ask about things that happened, never "would you use this product?":

1. When did you last find money that arrived short or late, and how did you find it?
2. Who matches orders with money received each week, how long does it take, and with what tool?
3. What is the smallest difference you have ever claimed? Below what amount do you let it go?
4. Has a customer ever been charged twice, or a cancelled order not refunded? How long until you noticed?
5. When you total a year's revenue for the tax notification, what is the hardest part?
6. How many days does your COD money usually stay with the carrier? Has any never been recovered?

Questions 2 and 3 give figures to replace the 6-hour assumption and to test the small-claim cost of #4; question 5 tests #1, the newest pain and the one with the least direct evidence. Until then the pains stay market evidence (Appendix C, C7 and C34).

### 1.7 Problem statement

Multi-channel household businesses and micro enterprises receive money that is net, late, mixed and spread across several holders, while they must declare gross revenue and repay customers exactly. The person who does the books can see that figures differ, but cannot tell whether a difference calls for a claim, a refund, a book correction or simply waiting, and has no way to follow it until it closes. Money stays with others, correct deductions are disputed, customers' money is held too long and revenue is declared wrongly.

**How far the evidence carries the statement.** The statement is the team's. The mechanisms behind pains #1, #2 and #4 are documented (M64 to M71), those behind #3 and #5 are described in kind (M74, M75, M78, M79), and the bank's pain is the case's own description (Case Appendix C). The evidence does not measure how long reconciliation takes in Vietnam, how much revenue is lost or received late, or how many sellers feel each pain (section 1.3; Appendix C, C4, C5 and C7). Those parts are the team's view until users are asked (section 1.6).

**How might we** help multi-channel household businesses and micro enterprises know, for each difference, what to do, on what evidence and with whose approval, and follow it until the money and the books agree?

### 1.8 Limits of the evidence, and how the solution is positioned

**Limits.** No user has been interviewed (section 1.6). The research found no count of the target segment, only a ceiling for enterprises (section 1.3), and no Vietnamese measurement of reconciliation time or revenue leakage: the 6-hour default rests on an Australian vendor survey (M29), and the one Vietnamese time figure is unattributed and concerns households (M58). It found no public count of merchants using VPBank's acceptance services and no SME count after the Annual Report 2025 (M24). The case says that the bank "sees only the money, not the order detail" (Case Appendix C, stage 1), and that for e-wallets, marketplaces and carriers the bank only helps the merchant prepare evidence to claim from the third party (Case Appendix C, banking notes); this is the bank's pain, PB. OCB, and VPBank itself, already advertise reconciliation of the money that passes through their own accounts (M46, M56); MB targets multi-channel sellers by name, without a named reconciliation feature (M50). The agent's results are measured on the synthetic data package and against the rule engine, not against an outside truth: its first answer, on the small model, agrees with the rule engine on 335 of the 360 cases with a first answer (93.06%, 95% interval 89.95% to 95.25%), and its latest answer on 367 of 367 (section 7.1). The control orders, the comparison of models and repeated runs were not run, so how it would do on real records is not known.

**Where the newer research differs from RN09.** RN11 differs from RN09 on five points, and this document follows the newer statement on each: e-commerce size is given as both the ministry's and VECOM's figures, with their publishers, because the two series differ in method (M1, M2); marketplace sellers are given as both YouNet's count of sellers with revenue and Metric's count of shops with orders, which count different things (M4, M47); VPBank's SME page now offers dynamic QR on NEOBiz, which RN09 did not find (M22, M46); a zero-fee QR offer for merchants registering in 2026 differs from the MerchantQR promotion RN09 reported (M21, M46); and platform tax withholding now rests, as reported, on Law 108/2025/QH15 and Decree 252/2026/NĐ-CP and covers households and individuals, neither report saying it covers enterprises, Decree 117/2025/NĐ-CP being no longer in force (M44).

**What others publish, against what REVIA adds.** Capabilities as the pages opened on 21 December 2026 describe them. "Not seen" means the capability was not seen in the public material read; it does not mean the product lacks it. The REVIA column is the MVP scope.

| Capability | Sapo | MISA eShop | VAR eCOM | Đình Đại | SePay | REVIA |
|---|---|---|---|---|---|---|
| Reconciles several sources | Marketplaces, its own software [N11] | Marketplaces, carriers [N53] | Marketplace, bank, accounting software [N52] | Shopee, TikTok Shop [N59] | Bank and order [S63] | Payments, settlements, bank, books, COD (BR-10) |
| Checks against the contract or fee table | Platform-withheld tax [N54] | Flags fees charged wrongly [N53] | Published fee tables [N52] | Monthly fee tables [N59] | Not seen | The contract line in force on the transaction date (BR-09) |
| Names the cause of each item | Separates fee types [N11] | Not seen | Not seen | Not seen | Not seen | One root cause per exception (BR-12) |
| Proposes an action with evidence and an approver | Reminds the seller to claim [N11] | Not seen | Not seen | Claim files [N59] | Not seen | BR-14 to BR-17, BR-24, BR-25 |
| Follows the case until money and books close | Not seen | Not seen | Not seen | Not seen | Not seen | BR-49 |

Adjacent solutions: KiotViet gives households free books and tax forms [N60]; MB lends against sales revenue while marketplace money is on its way [N25]; A2X splits payouts into revenue, fees, refunds and tax, and its page does not mention Shopee (M28; [N24]). **Inference** (from the table): each part of the journey exists somewhere, and none of the vendors read describes the whole of it. Each part can be copied, and Sapo and MISA hold order data and could move into it; what REVIA adds is the combination: data across every holder of the money, settlement rules by effective date, a cause tied to an action, and approval with an audit trail. Distribution through a bank may make that harder to copy (a hypothesis).

**What the positioning rests on.** The solution is not positioned as a service that depends on the bank already holding the merchant's collections, nor on a measured market size. It rests on the inference above: tools that flag a difference exist, and none found takes it to a decision and a close. **Inference** (RN11 Q8, from M46): next to VPBank's own reconciliation claim, what the product adds is the money of the other channels and the reason for each difference. It is positioned as a way for VPBank to win and understand merchants: the product is designed to reconcile whatever data the merchant brings, shows what each channel really costs and how fast it pays, and recommends moving collections onto channels the bank can see. That matches VPBank's stated 2026 pillar (M19).

**What still needs proving.** Talks with 3 to 5 bookkeepers (section 1.6); loading the same payout file into Sapo and MISA eShop to compare the depth of their checks; and one real payout period to count the items concluded correctly.

## 2. Stakeholders and user needs

### 2.1 Stakeholders

| Stakeholder | Role | What they need | How the MVP serves them |
|---|---|---|---|
| The person who does the books (primary user): the owner, an in-house accountant or an outside accounting service | Works the list of exceptions, reviews the evidence, prepares actions, follows each case to close; may approve | "Reconcile channels, correct books and prepare claims" (Case §3); pains #1 to #5 (section 1.6) | The whole journey: Overview, Orders, Case file, To do, Proposals and approvals, Receivables, Channel analysis (section 3.2) |
| Owner or director (decision maker) | Approves actions, usually as second approver; names the second approver (R-28); grants and withdraws the merchant's consent | "See what was earned versus received and what needs action" (Case §3) | Overview, Proposals and approvals, the Measures, Advice and Sharing with the bank tabs of Channel analysis |
| Household business owner | Runs a business that usually has no accountant; may do the books and approve | "Simple, trustworthy checks without accounting staff" (Case §3); pain #1 above all | The same screens; a second approver the owner names (R-28) |
| VPBank (business stakeholder) | Offers the service; distribution channel and beneficiary of collection services | The bank sees the money, not the orders (PB); shorter handling time per request, higher CASA balances, lower merchant churn, lower cost to serve (Case Appendix C) | Channel recommendation with the VPBank alternative; bank view behind consent |
| Bank merchant-services staff and relationship managers | Advise the merchant | "Understand a merchant's collection issues and recommend suitable services" (Case §3); PB | One merchant's summary and advice, opened only with that merchant's consent; no right to approve the merchant's actions |
| Payment providers, marketplaces and carriers | Recipients of claims, not users | "Receive precise, evidenced claims" (Case §3) | An exported claim pack with the records and contract terms; nothing is sent by the product |
| Buyers (the merchant's customers) | Neither users nor recipients; their money and personal data are at stake | Refunds of money they are owed (#5); protection of their personal data (Case §6.4; Case Appendix C) | Customer-money cases first in the queue; buyer personal data is not loaded, so it appears on no screen, prompt, log or export |

### 2.2 Needs of the primary user

| ID | Need of the person who does the books | Pain | Requirements |
|---|---|---|---|
| UN01 | See in one place, for every order, what should have arrived, by when, and what did arrive | #2, #4 | BR-01, BR-09, BR-10 |
| UN02 | Know which money is only waiting and needs no action, who holds the rest and for how long | #2 | BR-07, BR-11, BR-33 |
| UN03 | Know the cause of each exception, with the records it rests on and what remains uncertain, and whether to claim or to correct the books | #4 | BR-12, BR-13, BR-35, BR-36 |
| UN04 | See what to handle first, customer money at the top | #5 | BR-18, BR-06, BR-07 |
| UN05 | Know which order a credit belongs to, and whether an order shown as paid was paid | #3 | BR-10, BR-36 |
| UN06 | Get a drafted action with its evidence, its accountable owner and the accounting entries beside it | #2, #4, #5 | BR-14, BR-15, BR-17 |
| UN07 | Route each action to the right approvers, keep a record of every step, and follow each case until the money and the books close | #2, #4, #5 | BR-16, BR-24 to BR-26, BR-49 |
| UN08 | See the period's revenue rebuilt from the money received, per channel and for all channels, with non-sales money apart | #1 | BR-08, BR-48 |

### 2.3 Needs of the secondary users

| ID | Need of the owner or director | Requirements |
|---|---|---|
| UN09 | Approve or reject actions with a plain explanation of what changes and why | BR-16, BR-24, BR-25 |
| UN10 | Decide on channels, with an honest comparison that includes per-order QR and VPBank's services (#3) | BR-03 to BR-05, BR-19 to BR-22 |
| UN11 | Control whether verified revenue figures are shared with the bank, and for what purpose | BR-27 |

The owner also needs what was earned against what was received; UN01, UN02 and UN08 serve it (BR-03, BR-06, BR-07, BR-48).

### 2.4 Needs of the bank

| ID | Need of VPBank and its staff (PB) | Requirements |
|---|---|---|
| UN12 | Understand a consenting merchant's collection issues and recommend a suitable service | BR-19, BR-20, BR-27 |
| UN13 | A recommendation the merchant can trust: VPBank ranked first only on the same evidence as any other service | BR-21, BR-22 |
| UN14 | No exposure to data leaking between merchants or to actions executed without approval | BR-23, BR-28, BR-29 |

### 2.5 Roles in the MVP

Sign-in is simulated: the user picks a seeded demo user (Architecture §5.1).

| Role | Who | May |
|---|---|---|
| Merchant owner | The owner, director or finance manager | See all of the merchant's data, approve, reject with a reason, export an approved proposal, record determinations, grant and withdraw consent |
| Merchant accountant | Seeded for companies | See all of the merchant's data, approve, reject with a reason, export an approved proposal, record determinations; may not grant or withdraw consent |
| Designated second approver | Named by the owner for every merchant (R-28); in the MVP seeded for household businesses, while for companies the seeded accountant is the second person | See proposals; approve, reject with a reason, export an approved proposal; may not record determinations or grant or withdraw consent |
| Bank staff | Seeded for the bank | See consenting merchants' summaries and recommendations; no approval rights over a merchant's actions, and may not reject, export, record determinations or grant consent |
| Agent | System actor | Create investigations and drafts; no route to approve, reject, export or change anything |

The owner, the accountant and the designated second approver of a merchant may each give the first or the second approval, in either order (D-33 in RN06). The two approvals on an action that needs two come from two different named people: a person who has approved a proposal that waits for its second approval cannot then reject it, and the second decision comes from someone else (D-32 in RN06). A request by a role that may not perform an action is refused with `ROLE_NOT_ALLOWED` (D-27 in RN06). No role acts on another merchant's proposals.

**Assumption (A-17):** the person who does the books prepares each action, and the second approval comes from a second person the owner names (R-28): a co-owner, the in-house accountant or the accounting service; the owner gives the merchant's consent; accounting detail is shown directly beside each finding, not behind a click. Reason: the owner may both prepare and approve in a household or micro enterprise, so a second named person keeps two approvals meaningful (Case §6.4); the team product proposal does not state it (Architecture §5.1, §8.3). The table above still lets the owner and the accountant approve.

**Assumption A-15 withdrawn.** Version 1.4 assumed an in-house accountant in charge of reconciliation. On 21 December 2026 the primary user became the person who does the books (section 1.5), which the roles above already allow: the merchant owner role can see all of the merchant's data, approve and record determinations, and the second approver can be an accounting service (Appendix C, C25).

## 3. As-Is and To-Be process

### 3.1 As-Is: the merchant's order-to-cash journey today

The business analyst's BPMN diagram of today's journey, from the customer's order to the tax declaration. It has two pools: the customer, and the merchant with three lanes, the sales staff or cashier, the shop owner and the reconciliation accountant. It follows the eight stages of Case Appendix C, and its roles follow the agreed users.

![As-Is BPMN diagram: the customer, and the merchant's sales staff or cashier, shop owner and reconciliation accountant, from the order to the tax declaration. The table below gives its steps in order](../diagrams/as-is-bpmn.png)

The diagram is `docs/diagrams/as-is-bpmn.png`, rendered from the business analyst's `docs/diagrams/as-is-bpmn.pdf`, which is the source and shows the diagram at full size.

| Step | Who (lane) | What they do | Case Appendix C stage | Difficulty (pain point) |
|---|---|---|---|---|
| 1 | Customer | Places the order and chooses the payment method; the order and the method reach the shop | 1. Sell and collect | None for the merchant yet |
| 2 | Sales staff or cashier | Records the order and its payment status in the POS | 1. Sell and collect | Each channel has its own records, order reference and payout schedule; a personal transfer carries no order reference (#3); the bank sees only the money, not the order detail (PB) |
| 3 | Sales staff or cashier | For cash and COD: counts the cash | 2. Daily close | Only cash and instant transfers can be checked the same day |
| 4 | Shop owner | For transfer, card and e-wallet: checks the bank alerts | 2. Daily close | As step 3 |
| 5 | Shop owner | Reviews the day's receipts and flags discrepancies | 2. Daily close; 4. Detect differences | Differences are found late, if at all; COD money sits with the carrier and cannot be checked at the daily close (#2) |
| 6 | Reconciliation accountant | Matches orders, payouts and bank statements in Excel | 3. Reconcile | Payouts arrive as lump sums net of fees, without order detail; references differ between systems; fee terms change over time (#3, #4). Hours are lost here |
| 7 | Reconciliation accountant | Decides whether a discrepancy is found; if not, confirms the reconciliation result and goes to step 13 | 4. Detect differences | Money in transit is confused with money lost, and money that never comes leaves no bank line (#2) |
| 8 | Reconciliation accountant | Verifies the cause with the partner | 5. Find the cause | Slow, manual and dependent on who remembers what; a partner's overcharge and a stale rate in the books look alike, so the wrong party may be chased (#4). Hours are lost here |
| 9 | Reconciliation accountant | Prepares, or revises, a claim, a refund or a correction | 6. Remediate | Unclear who should act; nothing says what to handle first, so customers' money waits (#5); evidence is gathered by hand for each claim, and a small claim costs about what it recovers (#4) |
| 10 | Shop owner | Reviews the proposal by e-mail or chat and approves it, or sends it back to step 9 | 6. Remediate | Approvals sit in messages, with no record of who decided what (#2, #4, #5) |
| 11 | Reconciliation accountant | Submits the claim, or applies the correction or the refund | 6. Remediate | As step 9 |
| 12 | Reconciliation accountant | Follows up and checks the outcome until the case is resolved, then records the outcome and closes the case | 7. Track and close | Cases are dropped or closed before the money is recovered (#2, #4); a reversal is closed with legs still open (#5). Money is lost here |
| 13 | Reconciliation accountant | Prepares the tax revenue declaration | 8. Report and tax | Gross revenue is rebuilt from net money by hand, with owner top-ups mixed in; books that do not match the money lead to wrong revenue and VAT figures (#1) |
| 14 | Shop owner | Confirms and submits the tax declaration | 8. Report and tax | As step 13 |

The diagram names the POS, the bank's alerts, Excel and e-mail or chat. The other places the records sit today are sales software (for example KiotViet, Sapo), marketplaces, payment gateways, e-wallets, carriers' COD balances and accounting software, with phone and messaging apps to reach partners (Team product proposal, §1.2, "Current solutions"). The diagram puts COD with the cash the cashier counts; in the data package, and under Appendix A, COD money is collected by the carrier and reaches the merchant's account only when the carrier remits it, which Appendix A expects seven business days after the order (B-11, R-47), so a COD order cannot be checked at the daily close.

Choosing collection channels is not a stage in Case Appendix C and is not drawn; today it happens without a combined view of fees, speed and differences (Team product proposal, §2); the channel recommendation answers pain #3 and the bank's pain (section 4).

**What each source can and cannot confirm today.** **Inference** (Proposal §3, findings 1 and 2, and the 15 orders the provider overcharged while the books copied the bank): each record source answers one question and leaves another open, so no single one settles what the merchant should have received.

| Source | What it can confirm | What stays hard |
|---|---|---|
| Marketplace or payment-gateway report | The transactions collected and the amounts deducted | Whether a fee matches the contract in force on the date of the transaction, and which amounts have reached the bank |
| Bank statement | The value and time of each credit, per transaction or per batch | It lacks the detail to tell which order a credit belongs to |
| Accounting software | The fees, receivables, revenue and money recorded | The books can still balance when a provider deducts a wrong fee, if the accountant records the amount actually received |
| Spreadsheet kept by hand | Totals, filters and matching as the user needs | It depends on the person, and it has no version control, no history of checks and no record of approvals |

### 3.2 To-Be: the journey with the solution

The MVP covers stages 3 to 7; stages 1 and 2 provide the data, and of stage 8 the MVP gives only the period revenue view (BR-48): preparing and filing the tax return stays a roadmap item (Case Appendix C). In the To-Be the rule engine computes every figure, the agent investigates and drafts, the checker stands between the agent and the user, and people decide and approve.

The business analyst's BPMN diagrams draw the To-Be as four business processes, coded BP-01 to BP-04 so that they are not confused with the pain codes #1 to #5 and PB:

| Process | Name | Lanes |
|---|---|---|
| BP-01 | Revenue reconciliation and exception handling | REVIA AI agent; REVIA system; accountant or owner; authorised approver; merchant owner |
| BP-02 | Channel performance analysis and recommendations | REVIA AI agent; REVIA system; reconciliation accountant; owner or finance manager |
| BP-03 | Merchant consent management | Merchant owner; REVIA system |
| BP-04 | Bank access to merchant insights | VPBank (bank staff or relationship manager); REVIA system |

In the diagrams a gear marks a step the product performs, a person marks a step a user performs in the product, and a hand marks a step done by hand outside the product. The diagrams show the designed process; where the MVP differs, the paragraph under each process table says so. The four images are cut, one per process, from the business analyst's `docs/diagrams/to-be-bpmn.pdf`, which is the source and shows them at full size.

#### BP-01. Revenue reconciliation and exception handling

![BP-01, revenue reconciliation and exception handling, in five lanes: from loading the data to reconciling, investigating, drafting, approving and exporting an action. The table below gives its steps in order](../diagrams/to-be-bp-01.png)

| Step | Who (lane) | What happens | What the rules or the system do | Where a person decides |
|---|---|---|---|---|
| 1 | REVIA system | Starts on an order or evidence update, or on the scheduled review. Loads the data, keeping no personal or free-text field; resumes an existing case by its id if there is one | Check the files against their manifest; load no buyer personal data; scope every record to one merchant | None |
| 2 | REVIA system | Calculates the net due and sets the due date after the payment or the collection | Appendix A arithmetic and calendar; the contract row in force on the transaction date (B-03 to B-13) | None |
| 3 | REVIA system | Reconciles payments, bank and books with the latest evidence, and gives each order a status: matched (no action), waiting or exception | Rules R-01 to R-24; an order the rules cannot assess yet is never shown as matched (decision D-29) | None |
| 4 | REVIA system | A waiting order: if it is COD not yet collected, waits for the carrier's confirmation of collection (awaiting COD); otherwise rechecks it the day after grace ends (watching) | R-12, R-36; money still due inside its payout window is never proposed | None: a waiting item is not a proposal |
| 5 | REVIA system | An exception: applies the rules, flags conflicts and puts customer money first | R-20, R-26 | None |
| 6 | REVIA AI agent | If the AI is available, investigates the case on its risk tier, independently of the rule engine's answer, and cites its evidence; otherwise the system uses the labelled rules-only findings | Six read-only tools scoped to one merchant (R-31) | None |
| 7 | REVIA system | Checks the result's safety, sources and confidence and compares it with the rules. A result that needs another reading goes once to the stronger model (Claude Opus 5.5, `claude-opus-5-5`); a blocked result is replaced by the labelled rules-only findings | R-32, R-34, R-35 | None |
| 8 | REVIA system, then accountant or owner | Where a conflict or uncertainty remains: blocks contact with the buyer and shows the valid findings side by side. The accountant or owner reviews them; with enough evidence, records the decision, the reviewer and the proof, and the system applies it, lifts the contact hold and reassesses from step 3; without it, sets a review date and keeps the case open | R-08, R-35 | A named person records the determination |
| 9 | REVIA system | Sets the action, its owner, the action amount and the number of approvals | R-26, R-27 | None |
| 10 | REVIA AI agent and REVIA system | Where an AI draft is allowed, the agent drafts or updates the action with its evidence; otherwise the system builds or updates a rules-only draft. The system checks the action, the amount, privacy and the sources. An AI draft that fails is replaced by a rules-only draft; a rules-only draft that fails is blocked and goes to the accountant or owner | R-34; figures come from the rules, never from the model | None |
| 11 | Accountant or owner | Reviews the evidence and submits the version for approval | Only actions permitted for the cause (R-34) | The person who prepares the action |
| 12 | REVIA system | Selects an eligible approver for this approval round; with none available, the case stays open for reassignment | Section 2.5 | None |
| 13 | Authorised approver | Approves, or rejects with a reason. With no reply by the review date, the merchant owner arranges a reassignment and the export stays locked | The approver must be authorised and, for a second approval, a different person (R-27) | Here: one named approver for every action |
| 14 | REVIA system | A rejection: logs the reason, the actor and the time and blocks the export; the accountant or owner reviews the reason and either revises the proposal, which resets its approvals and recalculates it from step 9, or keeps the exception open and schedules a reassessment. An approval: logs the approver, the time and the evidence; asks a different second approver above VND 1,000,000 or for any change to the books; unlocks the export after all approvals | R-27; B-16 | A second, different named approver above VND 1,000,000 or for any change to the books |
| 15 | Accountant or owner; merchant owner | Exports the approved action package as a JSON file, only once the required distinct approvals are on record and there is no rejection, executes it outside REVIA as the merchant, follows up until it is resolved with evidence, then logs the outcome and closes the case outside REVIA. When the applicable deadline passes, the merchant owner reviews the open case and escalates it outside REVIA | The export is recorded and nothing is sent (BR-23) | After approval only |

Every check, decision, approval, rejection, export and consent above is one event of the audit trail, chained to the previous one (F12, BR-26). The trail is append-only and hash-chained, refused actions are logged, and `mra audit verify` checks the chain.

What the MVP does differently. It loads the organisers' data package once at start-up through simulated connectors and investigates the exceptions in one batch run, so no update or scheduled review starts a case, and a waiting order is not checked again automatically the day after its grace ends (the review date is computed and shown on screen 6; decision D-30; Architecture §5.2). Every case starts on the routine tier (Claude Haiku 5.5, `claude-haiku-5-5`), and the stronger model (Claude Opus 5.5, `claude-opus-5-5`) runs once when the model refuses, the first answer does not fit the schema or is rejected by the checker, or it agrees only in part with the rule engine, disagrees or gives no opinion (R-32; `docs/generated/agent-eval.md`). The diagram labels the branch to the stronger model "Valid"; this table follows R-32. A person is asked only where the rules send a finding to one (conflicting evidence, or a finding the action leaves out): a disagreement between the agent and the rules is not sent to a person, it is run once more on the stronger model and shown with the case, and if the last answer still does not agree the agent's answer is not shown and the rules' finding stands with a checked rules-only draft (R-35). Proposals are made by the command `mra proposals create` from the rules' plan, with the rules' draft, whatever the agent answered; the agreement does not create one. Step 6 does not choose a tier by a risk rule (R-31 is not built). No personal or free-text field is loaded, so nothing is masked. A person who lacks the evidence may defer, which closes the finding without a proposal, rather than set a review date (Architecture §5.2). The MVP neither selects nor reassigns approvers and keeps no review date: the owner, the accountant and the designated second approver may each approve, in either order (D-33). A rejection, which must give a reason, ends the proposal; a changed finding after a re-run replaces it with a new one, rather than resetting the approvals of the same proposal (Architecture §5.2). The draft put to approval is always the rules' draft; the agent's draft is shown with its investigation and never replaces it. Review, determination, approval and export are done on the Case file (screen 4) and on the Proposals and approvals screen (screen 5). Matching runs in both directions: an order past its grace with no settlement line is listed, and a bank credit with no order gets candidate orders by amount and date window, which the person who does the books confirms; only a bank credit proves that money arrived (BR-10). An order whose grace ends moves from the watch list to the exceptions at the next run (F07). The workflow refuses an approval count that breaks R-27 (BR-25, test T13). Execution and escalation are done by hand outside the product, as drawn. After export each case stays open with its state (draft, awaiting approval, approved, sent, closed) and the days it has been open; a person confirms that the action was sent, nothing is sent by the product, and partners' replies are simulated. A claim closes on a matching bank credit or when an approver closes it with a reason; a cancellation, return or refund closes when its four legs are settled or marked not applicable (BR-49, F20).

#### BP-02. Channel performance analysis and recommendations

![BP-02, channel performance analysis and recommendations, in four lanes: from the monthly measures to the owner's decision on each channel. The table below gives its steps in order](../diagrams/to-be-bp-02.png)

| Step | Who (lane) | What happens | What the rules or the system do | Where a person decides |
|---|---|---|---|---|
| 1 | REVIA system | At the monthly review, measures cost, speed, reliability, counterparty risk and workload by channel and by provider | R-37 to R-41 | None |
| 2 | REVIA system | Excludes from ranking a channel or provider with fewer than 5 settled orders or too little evidence | R-25 | None |
| 3 | REVIA system | Simulates the fees of the options on the merchant's actual orders and builds the eligible options from verified terms only | R-42 | None |
| 4 | REVIA system | With no eligible option, records insufficient data for each channel, with the sample sizes and the gaps | R-25 | None |
| 5 | REVIA AI agent and REVIA system | If the AI is available, the agent selects and ranks the eligible choices per channel and explains the trade-offs, and the system checks the choices, sources, figures and ranking against the rules; if the AI is not available or its output fails, the system applies the verified rules only, labels the fallback and explains each result | R-41, R-42 | None |
| 6 | REVIA system | Makes sure each channel has one result and marks gaps as insufficient data | R-41 | None |
| 7 | REVIA system | Where a result names or keeps a non-VPBank service, compares the closest VPBank service and shows when it would be the better choice | BR-20, R-42 | None |
| 8 | REVIA system | Logs the results and shows the evidence, citing dated sources or labelling assumptions | BR-21 | None |
| 9 | Reconciliation accountant; owner or finance manager | The accountant reviews the results and their evidence; with no actionable recommendation, the decision waits for more data; otherwise the owner or finance manager decides whether to keep, change provider, add or drop a channel | None: the product records no channel decision | The owner or finance manager decides; a recommendation is not an action |

What the MVP does differently. The recommendation is computed by the rules, not at a monthly review, and its regeneration is not built. The agent's choice, ranking and explanation of the trade-offs are not built: every verdict is the rules', with the rule that produced it (`docs/generated/figures.md`, section 9). A channel with no supported alternative is kept, by the rule `KEEP_NO_SUPPORTED_ALTERNATIVE`, rather than recorded as insufficient data; "not enough data" is the verdict only for low volume (R-25). The rules also give one piece of advice for the whole merchant, a separate business account (`ADD_SEPARATE_BUSINESS_ACCOUNT`), which the diagram does not draw. The recommendation is not stored and no event records it; the rules compute it once, the first time the product serves the merchant, and the Advice tab of Channel analysis (screen 8) shows it.

#### BP-03. Merchant consent management

![BP-03, merchant consent management, in two lanes: the merchant owner grants, withdraws or keeps consent for one purpose, and the system records it. The table below gives its steps in order](../diagrams/to-be-bp-03.png)

| Step | Who (lane) | What happens | What the rules or the system do | Where a person decides |
|---|---|---|---|---|
| 1 | Merchant owner | On the owner's request, chooses the purpose: bank advice or the financing pre-check | R-44 | None yet |
| 2 | REVIA system | Shows the current consent, the data shared, the purpose and how to withdraw | R-44 | None |
| 3 | Merchant owner | Reviews the terms and chooses to grant, to revoke or to leave the consent unchanged | Only the merchant owner may grant or withdraw (section 2.5) | The merchant owner grants or withdraws consent |
| 4 | REVIA system | A grant activates consent for the chosen purpose only; a revocation withdraws it and stops access for that purpose at once | BR-27; the two purposes are separate (R-44) | None |
| 5 | REVIA system | Logs the owner, the merchant, the purpose, the time, the version of the notice and the new status | R-44; F12 | None |

What the MVP does differently. Steps 3 to 5 are built behind the consent route (`POST …/consents`): only the owner may grant or withdraw, each purpose is separate, a withdrawal stops bank access at once, and each change stores the owner, the merchant, the purpose, the time and the version of the text shown, with an audit event. The consent screen (screen 9, the Sharing with the bank tab of Channel analysis) shows each purpose with what the bank may see, its status, and who set it and when (step 2). Only the owner has the buttons: "Agree to share" opens the text to agree to, and "Withdraw" takes the consent back (steps 1 and 3).

#### BP-04. Bank access to merchant insights

![BP-04, bank access to merchant insights: bank staff ask for one merchant's summary for one purpose, and the system checks the role and the consent before it answers. The table below gives its steps in order](../diagrams/to-be-bp-04.png)

| Step | Who (lane) | What happens | What the rules or the system do | Where a person decides |
|---|---|---|---|---|
| 1 | Bank staff or relationship manager | Requests a summary for one merchant and one purpose | None | None |
| 2 | REVIA system | Checks the staff member's role and access scope for this merchant | Section 2.5; BR-29 | None |
| 3 | REVIA system | Verifies the merchant's active consent for the purpose | BR-27, R-44 | None |
| 4 | REVIA system | With both checks passed, logs the access and returns only the permitted summaries and recommendations; otherwise logs the refusal and returns a denial without data | BR-27, BR-29 | None |
| 5 | Bank staff or relationship manager | Views the permitted summary and recommendations read-only, or receives the denial | Read-only: bank staff can change nothing (section 2.5) | No approval rights over the merchant's actions |

What the MVP does differently. The bank's route serves one consenting merchant's summary and rules-only channel verdicts to the bank staff role, behind the bank-advice consent only (the request names no purpose). The bank user's page lists the consenting merchants, and each one opens its summary on screen 10 (steps 1 and 5): the four figure cards, the orders by status and the rules' verdict for each channel, without the advice for the merchant as a whole. A refused request answers `403` with no data and writes no event, and a permitted view writes no event either (Architecture §5.4, §8). A page for relationship managers is the roadmap feature F19.

**What changes from the As-Is.** The expected amount and date of every order are computed under the contract line in force, not estimated by hand (#2, #4). A waiting order is shown as waiting and never as a loss, and the money owed is grouped by who holds it (#2). Credits are matched to orders in both directions (#3). Every exception arrives with a cause, its records and an independent second reading, and an overcharge is told from a stale book rate (#4). The work list is ordered, customer money first (#5). Each action is drafted with its evidence and owner, approval and history live in one place, and each case is followed until it closes (#2, #4, #5). The period's revenue is rebuilt from the money received (#1). Channels are compared on the merchant's own figures (#3, PB).

**Who is responsible for what**

| Actor | Responsibility | Result and limit |
|---|---|---|
| Rule engine | Computes the money, the due dates, the differences and the conditions for approval | Gives results that can be recomputed and checked |
| Agent | Investigates the records, compares the competing explanations and explains the cause | States the evidence for, the evidence against and the information that is missing |
| Checker | Checks the data sources, the financial values, the access rights and the kind of action | Blocks output that is wrong or not allowed |
| Accountant or owner | Checks the results and verifies where the evidence conflicts | Records the conclusion and prepares the file for the action |
| Approver | Approves or rejects a specific action | Lets the file be exported once the conditions for approval are met |

The agent investigates from the records it is given and does not receive the rule engine's conclusion beforehand. The two results are then compared, to find the cases that need a further check. When the agent is unavailable, or its output does not meet the safety requirements, the product keeps working in rules-only mode and shows where each conclusion comes from.

## 4. Business requirements and their priority

Priorities: **Must** (required by the case, or the product fails without it), **Should** (expected by the marking or by the team's design), **Could** (only if time is left), **Won't in this round**. Feature groups are the team's six groups: data intake (F01 to F03, and F17 for consent), forecast (F04 to F05), matching (F06, F07, F13), cause investigation (F08 to F09), proposal and approval (F10 to F12, and F20) and channel analysis (F14 to F16) (RN06, D-22). Each single feature code, F01 to F17 and F20, is defined in Appendix D and numbered as in the business analyst's feature list v2 of 21 December 2026; the post-MVP features F18 and F19 and the roadmap payout forecast F21 are in Appendix D.3. Screens are numbered as in Architecture §8.3 and named as the product names them (`docs/design/ui-mockup.md`, part 2): 1 Sign in, 2 Overview, 3 Orders, 4 Case file with its Summary, Evidence, AI analysis (Phân tích AI), Proposal and History tabs, 5 To do (Việc cần làm) and Proposals and approvals (Đề xuất và phê duyệt), 6 Receivables (Các khoản phải thu), with the rows Not yet due (Chưa đến hạn) and Overdue (Quá hạn), 7 to 9 the Measures, Advice and Sharing with the bank tabs of Channel analysis, 10 Businesses and Business summary, for bank staff. Screens 11 and 12 are not built. The use cases and user stories with their acceptance criteria (deliverable 4, Case §8) are a separate document: [Use cases and user stories](../requirements/use-cases.md) (`docs/requirements/use-cases.md`). The requirements trace to the case and to the tests in the [requirements traceability matrix](../requirements/rtm.md) (`docs/requirements/rtm.md`). Key use cases with acceptance criteria are summarised in the submission edition, section 4; the full set is in `docs/requirements/use-cases.md`. The boundary test cases of the requirements are in Appendix E.2.

| ID | Requirement | Case source | Priority and reason | Feature group | Where in the MVP | How it is verified |
|---|---|---|---|---|---|---|
| BR-01 | A UI runs the whole workflow (Analyze, Forecast, Evaluate, Recommend, and act with approval) end to end | §6.1 | Must: required capability | All groups | Screens 2 to 10 | The video and the README's Testing section show the journey from the submitted commit |
| BR-02 | The MVP runs on the organisers' data package, with provider, marketplace, carrier and bank integrations simulated, as the case permits ("Provider, marketplace, carrier and bank integrations may be simulated.") | §6.1 | Must: the data package is the only data the MVP has | Data intake | Loader; export step says "nothing was sent" | The README states it; the data is checked against its manifest at load |
| BR-03 | Show the match rate per merchant and channel, as two figures: money matched and fully matched | §6.2 Analyze | Must: required measure | Channel analysis | Screen 7 (Channel analysis, Measures tab); screen 2 | Figures equal the generated figures file |
| BR-04 | Show deductions and the effective fee per merchant and channel, as taken and as the contract says | §6.2 Analyze | Must: required measure | Channel analysis | Screen 7 | Figures equal the generated figures file |
| BR-05 | Show settlement speed: median days to payout, maximum, and on-time rate | §6.2 Analyze | Must: required measure | Channel analysis | Screen 7 shows the median days and the on-time rate; the maximum is computed by `GET …/measures` (field `maxDays`) and no screen shows it | Figures equal the generated figures file |
| BR-06 | Show unresolved differences by kind | §6.2 Analyze | Must: required measure | Channel analysis | Screens 2 and 5 (the by-kind view on Overview and the kind tabs of To do) | Count equals 367 exceptions on the data package |
| BR-07 | Show open exposure and ageing, with money owed to the merchant and money held for customers kept apart and never netted; provisional, projected and assumed parts labelled. Group the money owed by the party holding it (carrier, platform, gateway, wallet) with its age band (R-23); show a response or claim deadline only where a source confirms it, otherwise "not determined" | §6.2 Analyze | Must: required measure; answers "who holds my money?" (#2) | Channel analysis; cause investigation (F08) | Screens 2 and 7 show money owed and money held apart, with labelled parts; screen 6 groups the money owed by holder and age band (F08). The ageing is also computed by `GET …/measures` (fields `ageing`, `oldestOwedDays`, `oldestHeldDays`) and in `docs/generated/figures.md`, section 6 | Totals VND 62,569,719 owed and VND 17,436,254 held, with labelled parts |
| BR-08 | Separate sales credits from non-sales credits at merchant level: record and classify owner top-ups, personal transfers, interest and credits of unknown source, never drop them; a credit of unknown source is flagged for checking, not judged | §6.2 Analyze; Appendix C ("record and classify") | Must: required "where possible", and possible in this data; the period revenue view needs it (#1) | Matching (F13); shown in channel analysis (F14) | Screens 5 and 7 (F13): the credits by class per merchant; also computed by `GET …/measures` (field `credits`) and in `docs/generated/figures.md`, section 8 | Classification by structured fields only (R-14) |
| BR-09 | For each order, compute the contractual net and the expected payout date under Appendix A, with the reasons behind both, and the contract line and effective date applied to each fee; for a marketplace seller, the terms checked are the contract rows of the data package (B-03) | §6.2 Forecast; Appendix A | Must: required, and wrong arithmetic loses marks directly | Forecast | Screen 3 Orders; screen 4, Summary tab ("What you are owed" and "Timeline") | Practice set: 50 of 50 on net and on date, on every run (test T1) |
| BR-10 | Compare expected with actual across payment, payout, bank and book records, in both directions: from order to money, an overdue order with no settlement line is listed; from money to order, a bank credit with no order gets candidate orders by amount and date window, which a person confirms. Only a bank credit proves that money arrived; a "paid" status in sales software does not, and no description wording is used | §6.2 Evaluate | Must: required capability (#2, #3) | Matching (the matching step is F06 and F07) | Screen 4, Evidence tab; screen 5, unmatched credits with their candidate orders (F06) | 1,813 matched, 220 waiting, 367 exceptions on the data package; a credit is linked to an order only when a person confirms it |
| BR-11 | Decide which orders are exceptions and which kind of difference each is. Classify every order as matched, waiting (a delay: money inside its payout window, never an exception) or exception, and each exception as loss, excess or bookkeeping issue (§6.2) | §2; §6.2 Evaluate; Part C | Must: required; presenting money in transit as a loss materially reduces marks | Matching; cause investigation (the exception list is F08) | Screens 2, 4 and 6 | No waiting order is given an action; ORD-02186 shown as waiting (a delay), not as an exception |
| BR-12 | Assign a root cause from `reference/root_causes.csv` to every exception, telling a partner's overcharge from a stale rate in the books and money overdue from money short; only an overcharge proved by a contract line is proposed as a fee claim | §6.2 Evaluate | Must: required capability | Cause investigation (the investigation step is F09) | Screen 4, Summary tab | Each of the 21 cause codes produces its findings (the catalogue has 22 codes: these 21 and `NONE`, no cause); the package's worked examples reproduce (20 of 20 testable) |
| BR-13 | Size the open exposure of each exception with an audit trail to its source records | §6.2 Evaluate; §6.4 | Must: required capability | Cause investigation; proposal and approval | Screen 4, Evidence and History tabs | Every finding links to the ids of its source records |
| BR-14 | For each exception, propose a proportionate action: claim, refund, book correction or simply waiting. A COD claim is the net after the carrier fee; a refund is the amount the customer paid; where the difference is valid or only in the books, the proposal says "no claim" and why | §6.2 Recommend | Must: required capability | Proposal and approval | Screen 4, Proposal tab; screen 5 | The checker rejects an action not allowed for the cause |
| BR-15 | Name the accountable owner of each action | §6.2 Recommend | Must: required capability | Proposal and approval | Screen 4, Proposal tab | Owner follows the catalogue's default owner |
| BR-16 | Show the approval path of each action | §6.2 Recommend; §6.4 | Must: required capability | Proposal and approval | Screens 4 and 5 | The number of approvals is computed by the rule engine (R-27) |
| BR-17 | Attach the evidence to each action | §6.2 Recommend | Must: required capability | Proposal and approval | Screen 4, Evidence tab; exported pack | Every draft references the records it rests on |
| BR-18 | Put customer-money cases first | §6.2 Recommend; Appendix C | Must: required by the case | Proposal and approval | Screen 5 (To do); screen 2 | ORD-00373 is at the top of the queue (R-26) |
| BR-19 | For each merchant, recommend per channel: keep, change provider, add or drop | §6.2 Recommend | Must: required capability | Channel analysis (the per-merchant recommendation is F15) | Screen 8 (Channel analysis, Advice tab) | Every listed channel gets one verdict (`backend/tests/core/test_ac_recommend_data.py`: `test_ac1_one_verdict_per_listed_channel`). Built with the rules only: on the data package, 99 channel verdicts, keep 66 (45 of them for want of a supported alternative), change provider 20, add 11 (10 of them a QR code per order, ADD_ORDER_REFERENCE_QR) and drop 2, and a separate business account advised to 4 merchants (MCH-009, MCH-018, MCH-027, MCH-036) (`docs/generated/figures.md`, section 9). The agent's choice among the verdicts, its ordering and its reasons, and the checker of that output, are not built |
| BR-20 | Where a recommendation names or keeps a non-VPBank service, show the closest VPBank service, how it compares, and what would make it the better choice | §6.3 | Must: required | Channel analysis | Screen 8, the reference comparison with VPBank | Shown for MCH-018 and MCH-011. Built with the rules: of the 295 VPBank blocks on the data package, 2 show VPBank cheaper, 45 dearer and 248 are not ranked (not a direct match, not every order priced, an assumed term, or low volume; `backend/tests/data_expectations.toml`, `[recommendation]`; computed by `backend/src/mra/core/recommend.py`) |
| BR-21 | Every VPBank figure has a dated source or an "assumption" label; sandbox contract fees are never used for VPBank | §6.3 | Must: required | Channel analysis | Screen 8, the "Source" column and the "Assumption" chip | The loader refuses a published row without source and date; a test asserts that no VPBank value comes from the contracts file |
| BR-22 | Keep the ranking honest: a VPBank service ranked first rests on the same kind of evidence as any other | §6.3 | Must: required | Channel analysis | Screen 8 | Ranking uses only contract or published figures (R-42) |
| BR-23 | The product proposes and never executes refunds, chargeback responses, journal entries, write-offs or claims | §6.4; Part C | Must: required protection; executing without approval materially reduces marks | Proposal and approval | Agent has read-only tools; actions end in an exported document | No route in the product writes a money movement or a book entry |
| BR-24 | A named human approval for every action | §6.4 | Must: required protection | Proposal and approval | Screen 5 | No proposal leaves "proposed" without a named approver |
| BR-25 | A second, different named approver for any action above VND 1,000,000 or any change to the books, enforced by the workflow as well as computed by the rule engine | §6.4 | Must: required protection | Proposal and approval | Screen 5, second-approver flow | The rule engine's test at the threshold boundary (`backend/tests/core/test_ac_policy_approval.py`: VND 1,000,000 gives one approval, VND 1,000,001 two, a change to the books two); the workflow checks the approval count against the rule and refuses an export that breaks it (workflow test T13); the database refuses a second approval by the same person |
| BR-26 | An append-only, hash-chained audit trail links each finding and action to its source records and approvers; refused actions are logged; `mra audit verify` checks the chain | §6.4 | Must: required protection | Proposal and approval (the audit trail is F12) | Screen 4, History tab | Events cannot be updated or deleted; the chain can be recomputed |
| BR-27 | Record the merchant's consent before verified revenue is used for financing or any other purpose | §6.4 | Must: required protection | Data intake (F17, with F02) | Screen 9 (Channel analysis, Sharing with the bank tab); screen 10 (Businesses and Business summary) | The consent is recorded per purpose. The bank's summary of a merchant opens only with the payment channel advice consent (`BANK_ADVISORY`) and is refused without it; the financing pre-check consent (`FINANCING_PRECHECK`) is only recorded and shares nothing |
| BR-28 | Keep buyer personal data out of prompts, logs, screens and the video | §6.4 | Must: required protection | Data intake (F03), cross-cutting | Not loaded at all, so nothing to unmask | Test T11; the checker rejects output containing buyer data |
| BR-29 | Never show one merchant's data to another | §6.4; Part C | Must: required protection; a leak materially reduces marks | All groups (cross-cutting) | Every query and tool is scoped to one merchant | Test T10; the checker rejects output citing another merchant's record |
| BR-30 | Show the four demonstration situations in the video and the README: ORD-00047, ORD-00373, ORD-02186 and ORD-02095 | §7 | Must: required | All groups | Screens 4, 5 and 6 (Architecture §8.4) | The fixed orders give the findings in Proposal §6 with no code that names them |
| BR-31 | Show the merchant view and channel recommendation for MCH-018 and MCH-011, with the VPBank alternative | §7 | Must: required | Channel analysis | Screens 2, 7 and 8 | Shown in the video and the README |
| BR-32 | For each situation, connect the problem, the records used, the method, the finding and the proposed action | §7; §8 item 10 | Must: required | Cause investigation | Screen 4 tabs | The README's Testing section covers each item |
| BR-33 | Handle at least one "no action, wait" case: an order whose money is still due inside its payout window is listed with its re-check date and no action; with no end of grace (cash on delivery not yet delivered) there is no date and the note states why | §7; §8 item 4 | Must: required | Matching | Screen 6 (Receivables, Các khoản phải thu: Chưa đến hạn) | ORD-02186: expected 2 December, grace to 3 December, no action |
| BR-34 | No rule is keyed to the wording of a description, the shape of an identifier or the order of rows; two narrow exceptions, stated in the note under the table in section 5.1 | Part C | Must: such rules earn no credit | All groups (cross-cutting) | Rule engine | Tests T4 and T8 |
| BR-35 | The agent investigates each exception without the rule engine's answer, is compared with it, and a checker blocks wrong or harmful output | §6.1 ("AI Agent MVP"); Part C | Must: the case asks for an AI agent, and the marking looks for meaningful AI with handling of wrong outputs | Cause investigation | Screen 4, AI analysis tab, and the agreement on the Summary tab | Agreement with the rule engine reported per cause, as agreement and not accuracy; each checker rule rejects a hand-made bad output |
| BR-36 | Conflicting evidence is stated, not guessed: a mis-linked payment goes to a person and no customer is contacted before confirmation | §7 (conflicting identifiers as an example); §8 item 10 (edge cases) | Must: the README must cover edge cases | Cause investigation; proposal and approval | Screen 4, pair view | ORD-01482 and ORD-01483 shown with both hypotheses; contact with either customer is blocked until a determination |
| BR-37 | The whole journey runs in a labelled rules-only mode when the model is unavailable | Part C: reliable outputs; §9: the organisers do not run the product (the Top 4 demo live) | Must: a judge who has no API key must still get the whole journey from a fresh clone, so the product fails without it | All groups | The product serves the journey from the rules and never calls the model. `GET /api/meta` answers `aiAvailable: true` when the workflow store holds at least one completed investigation written by the model, shown on a case of the run being served, and `false` otherwise; the chip "AI assistant is off" (in full: "AI assistant is off · figures follow the reconciliation rules") shows on every page, screen 1 included, whenever it answers `false`. A case with no stored run shows "There is no AI investigation for this order yet", and its proposal still carries the rules' draft. The rules-only stand-in is made only inside `mra agent run`, which refuses to start without a key; a stored rules-only investigation carries the chip "Rules only" on the AI analysis tab | The journey completes with no API key |
| BR-38 | Show the legal payment-complaint clock and the team's own refund target on cases, each labelled as what it is | Appendix C ("follow the State Bank's deadlines") | Should: the case points to the deadlines; the dates do not decide any cause or amount | Proposal and approval | Screen 4, Proposal tab | ORD-00373 shows the payment-complaint clock with its source |
| BR-39 | Screens in Vietnamese with an English switch | Part C ("good UX") | Should: the users are Vietnamese; team decision D-05 | All groups | Every screen | A missing translation fails the build |
| BR-40 | Report the AI running cost per investigated exception and per merchant | §8.2 (OpEx); Part C | Should: a product sold to SMEs must be cheap to run | Cause investigation | Usage reported for every model call | Compared with the estimate of USD 0.022 per exception: measured USD 0.0293 per exception (section 7.4) |
| BR-41 | A plain-language question box over the merchant's results | Part C ("good UX") | Could: designed, outside the planned days | Channel analysis | Screen 12 Ask | Not built: the questions route and the Ask screen are outside the MVP |
| BR-42 | A screen that lists the rules and method with their sources | Part C ("justified rules, tolerances and method") | Could: the same content is in this BRD and the README | All groups | Screen 11 | Not built: the rules and method screen is outside the MVP |
| BR-43 | The bank's portfolio view of all consenting merchants, and a live re-run of an investigation | §3 (bank staff) | Won't in this round: cut on 14 December to recover lost time; one consent-gated merchant page and the stored result stay | Channel analysis | Not built | Not applicable |
| BR-44 | Live connections to banks, payment providers, marketplaces, carriers or accounting software | §6.1 | Won't in this round: the case allows simulation | Data intake | Not built | Not applicable |
| BR-45 | Lending on verified revenue | Appendix C ("a roadmap idea, not part of the MVP") | Won't in this round: the case places it in the roadmap; the consent gate is built | Not applicable | Not built | Not applicable |
| BR-46 | Grouping small claims into one claim per provider | Not in the case: the team's own idea (Proposal §8), not a requirement of §6.2 | Won't in this round: in the data it would merge almost nothing (R-22) | Proposal and approval | Each small claim on its own line | Not applicable |
| BR-47 | A mobile app | §6.1 ("A simple user interface is fine.") | Won't in this round: the web product meets the case | Not applicable | Not built | Not applicable |
| BR-48 | Rebuild the period's revenue from the money received, per channel and for all channels: start from the sales money received; add back processing fees, commission, deductions and the shipping the seller paid; subtract the platform's subsidy and the shipping the customer paid; adjust for refunds and for money still waiting. Non-sales credits stay apart (BR-08). A view, not a tax return; the 150 bps deduction of the data package is shown as a contract deduction, not as tax (B-07) | Appendix C, stage 8 (report and tax) | Should: answers pain #1; the product works without it | Channel analysis (F14) | Screen 7, the period revenue view (F14) | Per channel, the bridge closes from money received to revenue with every line traceable to orders; the 150 bps line is labelled a contract deduction |
| BR-49 | Follow each case until it closes: states draft, awaiting approval, approved, sent and closed; a person confirms the sending, and nothing is sent by the product. A claim closes on a matching bank credit, or when an approver closes it with a reason; a cancellation, return or refund closes when its four legs (refund to the customer once, fees and deductions, books and invoice, chargeback) are settled or marked not applicable; open cases show the days open. Partners' replies are simulated | Appendix C, stage 7 (track and close: cases are dropped or closed before money is recovered); §6.2 Recommend | Should: answers pains #2, #4 and #5; the product works without it | Proposal and approval (F20) | Screens 4 and 5 (F20) | A claim cannot close without a matching credit or a named approver's reason; a reversal cannot close with a leg open |

### 4.1 From the case's five questions to the requirements

| Case question (Case §2) | Requirements |
|---|---|
| 1. How much should the merchant receive for each order, and when? | BR-09 |
| 2. Which orders have a difference, and is it a delay, a loss, an excess or a bookkeeping issue? | BR-10, BR-11, BR-33 |
| 3. What caused it, who should fix it, and how much money is at stake? | BR-12, BR-13, BR-15, BR-35, BR-36 |
| 4. What should be done, by whom, with what evidence and approval, and where is no action needed? | BR-14 to BR-18, BR-23 to BR-26, BR-33, BR-49 |
| 5. Which collection channels serve the merchant best? | BR-03 to BR-05, BR-19 to BR-22 |

### 4.2 From the pain points to the requirements

| Pain (section 1.6) | Requirements |
|---|---|
| #1 Period close | BR-08, BR-48 |
| #2 Money in waiting | BR-05, BR-07, BR-09, BR-10, BR-11, BR-33, BR-49 |
| #3 Order matching | BR-10, BR-19, BR-36 |
| #4 Deductions | BR-04, BR-09, BR-12, BR-14 |
| #5 Reversals | BR-18, BR-25, BR-38, BR-49 |
| PB The bank sees the money, not the orders | BR-20, BR-21, BR-22, BR-27 |
| Common root cause: data spread over many systems | BR-01, BR-02, BR-10 |

The protections BR-23 to BR-29 serve every pain. The proposal steps BR-13 to BR-17 serve #2, #4 and #5.

**Channel recommendation (BR-19, BR-20).** It exists because channels differ widely in cost and speed. Dataset observations: MCH-011 pays an effective fee of 1.23% on its own website and 11.91% on TikTok Shop; MCH-018 pays 7.85% on COD through one carrier (JNT, 5 settled orders), whose money takes a median of 9 days to arrive, against 0.77% at its store (`docs/generated/figures.md`, sections 3 and 4). The rules give 99 channel verdicts (keep 66, of which 45 for want of a supported alternative; change provider 20; add 11, of which 10 a QR code per order, so that payments match their orders on arrival (#3); drop 2) and advise 4 merchants to open a separate business account, which keeps sales money apart from personal money (#1). Where a merchant has many transfers with no order, per-order QR or a virtual account per order is among the options compared (F15). Of 295 comparisons with VPBank, 2 show VPBank cheaper, 45 dearer and 248 are not ranked (BR-20).

## 5. Business rules and parameters

### 5.1 Binding rules, taken as given

These come from the case and the contract file and are not ours to change (Case §5.1). The team's reading of Appendix A reproduces all 50 practice orders on net and on date, counting one card order with an undetermined rail as blank, as the practice set does (RN03).

| ID | Rule | Value | Where it is stated |
|---|---|---|---|
| B-01 | Reference cut-off | End of 2 December 2026 (23:59:59, Vietnam time) | Appendix A |
| B-02 | Business days | Monday to Friday, except 2 September 2026 (sandbox calendar) | Appendix A |
| B-03 | Contract terms | `merchant_provider_contracts.csv`, applied by effective date | Appendix A; Case §5.1 |
| B-04 | Seller basis | `gmv_vnd` minus `discount_merchant_vnd` | Appendix A |
| B-05 | Contractual net | Seller basis + platform subsidy + customer shipping − processing fee − commission − payout deduction − merchant shipping | Appendix A |
| B-06 | Processing fee | `percent_bps` and, for marketplaces, `payment_fee_bps` of the amount the customer paid, plus `fixed_fee_vnd` | Appendix A |
| B-07 | Commission and payout deduction | `commission_bps` and `withholding_bps` on the seller basis. `withholding_bps = 150` for household sellers on marketplaces is a sandbox contract term, not a statutory tax rate | Appendix A |
| B-08 | Rounding | Fees rounded to the nearest VND (implemented as round half up, as the package's guidance gives). Each percentage of an amount is rounded on its own and the rounded fees are then added, so the processing fee is the rounded `percent_bps` part plus the rounded `payment_fee_bps` part plus `fixed_fee_vnd` | Appendix A; RN03 |
| B-09 | Card rail | Use the rail whose fee equals a fee actually charged (payout line or payment record); otherwise the domestic rail | Appendix A |
| B-10 | Expected payout date | Start from the transaction time; if it is at or after the contract's `cutoff_hour`, or not a business day, move to the next business day; then add `sla_business_days` business days. SLA and cut-off hour come from the contract row | Appendix A |
| B-11 | COD date | Start from the order time and use a seven-business-day SLA | Appendix A |
| B-12 | No date | No date applies when there is no successful capture or carrier-confirmed COD collection | Appendix A |
| B-13 | Overdue | An order is overdue when the cut-off date is later than the expected payout date plus one business day of grace | Appendix A |
| B-14 | COD claim amount | COD claims pursue the net after the carrier fee | Appendix A |
| B-15 | Root causes | Every exception maps to a code of `reference/root_causes.csv` | Appendix A; Case §6.2 |
| B-16 | Second approver | A second named approver for any action above VND 1,000,000 or any change to the books (a sandbox control) | Case §6.4 |
| B-17 | Execution | The agent proposes but never executes refunds, chargeback responses, journal entries, write-offs or claims | Case §6.4 |
| B-18 | VPBank figures | Cite a dated source or label the figure as an assumption; never reuse the sandbox contracts' fees for VPBank | Case §6.3 |
| B-19 | Money in transit | Never presented as a loss | Case Part C |
| B-20 | Evidence | No rule keyed to description wording, identifiers or row order (the case's rule; the product's two narrow exceptions are in the note below the table) | Case Part C |

**The two narrow exceptions to B-20 and BR-34** (Architecture §3.4, decision AD-16, and §3.6). Neither decides whether money is missing, what caused it or how much; each is narrow and has a reason.

1. **A chargeback's bank-line text.** A chargeback is tied by structure: the card payments of the merchant through that provider, paid out before the debit and within the look-back, where the debit exceeds the customer payable; then the one whose difference equals the dispute handling charge. Where that leaves no candidate or several, the text of the bank line may choose only among the shortlist the structured fields already give. It never classifies on its own, text that names an order outside the shortlist classifies nothing, and such a tie always goes to a person. Reason: the text can only corroborate a tie the structure already supports, and a person decides every case the structure leaves open.
2. **The cash day's shortage.** A cash shortage belongs to a day, not to an order. So that every order sits in exactly one bucket and the totals can be compared with the data package, the day's shortage is shown on one order of that day, by the reporting convention of the package's own `docs/reconciliation-rules.md` (the last paragraph under "Sổ và sao kê"): the day's cash order with the largest customer payable and, if two tie, the largest order id. The product applies it among the day's cash orders that are not cancelled or returned and have no difference of their own (if every such order has one, among all of them, and that order is also marked cause pending and sent to review; `cash_reporting_convention` in `backend/src/mra/core/params.py`). Comparing order ids to break a tie is the one place where the value of an identifier decides a choice, and it is the exception. That order carries the label `REPORTING_CONVENTION`. Reason: the convention decides only which row of a report carries a day-level amount. It does not decide whether there is a difference, what caused it or how large it is, so it is not a reconciliation rule. Example (dataset observation): on 19 October 2026 merchant MCH-001 was expected to hold VND 52,000 of cash and counted VND 42,000, a shortage of VND 10,000. The day has one cash order, ORD-01335, which carries the shortage with the label `REPORTING_CONVENTION` (Appendix E.1, example 6).

### 5.2 The team's own rules and parameters, where the binding rules are silent

The case leaves the matching approach, tolerances, investigation logic, root-cause reasoning, priorities, remediation and AI approach to each team (Case §5.2). Every value below is a parameter of the product with a test, so a clarification from the organisers changes one value (Proposal §13).

| ID | Rule or parameter | Value | Rationale or source |
|---|---|---|---|
| R-01 | What counts as a capture | Payment status `success`, or `collected_by_carrier` for COD | Appendix A: no date without a successful capture or carrier-confirmed COD collection; it also reproduces all 50 practice orders; counting `partial` and `held` scores 46 (Proposal §8, rule 1; RN03) |
| R-02 | Which payments belong to an order | The gateway's order reference (`provider_order_ref`, trimmed) equal to the order's `channel_order_ref`, over the merchant system's link (`payments.order_id`) | The data package's convention; the other reading scores 48 of 50 (Proposal §8, rule 2; RN03) |
| R-03 | An order with two captures | The earliest successful capture is used for the forecast; every capture's payout lines count as money received | RN03; Architecture §3.6 |
| R-04 | Clock for the payout date | Payment completion time, or initiation time if missing; order time for COD | The package's guidance. Dataset observation: only 3 orders' dates differ under the other choice and no verdict changes (Proposal §8, rule 3; RN08 §H.2) |
| R-05 | Card order whose rail cannot be determined | Domestic rail (B-09), labelled as an assumption wherever the figure appears; compared as blank against the practice set | Appendix A fallback; the package asks for the label. Dataset observation: 4 orders, VND 85,128 (RN08 §A.2) |
| R-06 | Held payment | Projected date on the same clock and the same grace; an exception once that date plus grace has passed; 0 extra days per hold reason; sized at the projected contractual net; labelled a projection | The catalogue expects holds to be judged and the practice set gives them no date; a hold is the provider's act and the case grants no extension (Proposal §8, rule 5; Architecture §3.2) |
| R-07 | Order marked paid with no money behind it (`FALSE_PAYMENT_SUCCESS`) | Sized at the amount the customer should have paid | Matches the package's worked example; no fee exists on a payment that never succeeded (Proposal §8, rule 6) |
| R-08 | Mis-linked payment (`ORDER_MAPPING_ERROR`) | Link follows the gateway reference; exposure is one order's payable per pair, placed provisionally on the order the merchant's system linked and labelled `CONFLICTING_EVIDENCE`; always sent to a person; no customer contacted before a named person records which order is unpaid | Dataset observation: the evidence conflicts on all 8 pairs, and one delivered sale per pair is unpaid either way (Proposal §8, rule 7; RN08 §D10; decision D-16) |
| R-09 | Chargeback | Sized at the full debit, with its breakdown shown | Matches the package's worked example (Proposal §8, rule 8) |
| R-10 | Card dispute handling charge used to tie a debit to its order | VND 100,000 | Dataset observation: the package's worked example of a chargeback, and seen on 15 of 15 debits (Architecture §3.2). A sandbox value, not a market fee |
| R-11 | Card dispute look-back | 120 days after the payout | Team choice; dataset observation: 17 to 35 days in the data (Architecture §3.2) |
| R-12 | COD order not yet delivered | In transit, "awaiting delivery", no payout date yet, no action | Nothing has been collected, so nothing is due (Proposal §8, rule 9) |
| R-13 | Penalty on an order that really was late | An explained deduction, not an exception. A penalty on an order delivered on time is a `PAYOUT_NETTING` claim | A penalty is only disputable when delivery was on time. Dataset observation: all 15 penalties in the data are on on-time orders (Proposal §8, rule 10; RN08, rule choice 8) |
| R-14 | Bank lines that are not payouts | Classified by counterparty: the merchant's own bank (interest if a credit, account fee if a debit); the merchant's own account name (owner top-up); a debit from the provider of a captured card payment (card-dispute debit); any other credit (a customer transfer to match); otherwise shown as unexplained and flagged. Non-sales credits are recorded and classified, never dropped | Uses structured fields, not description wording (Proposal §8, rule 11; Architecture §3.4); the case asks for owner top-ups to be recorded and classified (Case Appendix C) |
| R-15 | Matching a customer transfer to an order | Same merchant, same amount, credit dated inside a window after the payment was started; one credit to one order; several possible pairings go to a person; the payer's name only corroborates. Window: 0 to 3 days after the payment was started (Architecture §3.2; parameter `transfer_match_window_days` = 3). Reason in the parameters file: observed delay is 0 to 2 days, and the measured result decides; Proposal §8, rule 12 gave 0 to 2 days | Dataset observation: matches 25 of 25 uniquely; observed delay 0 to 2 days |
| R-16 | Payout deductions with no order (advertising) | Shown at merchant level, never spread over orders | The package's guidance (Proposal §8, rule 13) |
| R-17 | E-invoice timing | No rule in the MVP; an invoice left unadjusted after a refund or cancellation is shown as a note, with no cause, exposure or action | No dated source for a deadline was found (Proposal §8, rule 14) |
| R-18 | References with stray whitespace | Normalised at load; recorded as a data-quality note, not a finding | Architecture §3.7 |
| R-19 | Amount tolerance | 0 VND | Money is whole VND and the practice set matches exactly; a non-zero tolerance would hide the small overcharges (Proposal §8) |
| R-20 | Several findings on one order | Every signature is tested on every order; one primary cause by a precedence list; exposure = entitlement − money received, at order level; inside the payout window only the money still due counts as 0, and money received above what the order is owed is excess at once, inside or outside the window | One problem must not hide another, and a per-cause amount is wrong when two causes meet (Architecture §3.6). Order of precedence, first to last (parameter `primary_precedence`, all 21 cause codes): `ORDER_MAPPING_ERROR`, `DUPLICATE_CAPTURE`, `CANCEL_NOT_REFUNDED`, `FALSE_PAYMENT_SUCCESS`, `CHARGEBACK`, `REFUND_NOT_SYNCED`, `PAYOUT_NETTING`, `SHIPPING_OMITTED`, `FEE_OVERCHARGE`, `PROVIDER_HOLD`, `PARTIAL_PAYMENT`, `TRANSFER_UNMATCHED`, `COD_NOT_REMITTED`, `SETTLEMENT_LATE`, `CASH_DRAWER_SHORT`, `STALE_FEE_SCHEDULE`, `FEE_NOT_ACCRUED`, `COMMISSION_NOT_ACCRUED`, `WITHHOLDING_NOT_ACCRUED`, `PLATFORM_SUBSIDY_MISSING`, `IN_TRANSIT`. Reason in the parameters file: a conflict a person must settle first, then findings that move money, then a book gap, then a delay |
| R-21 | Kind of difference | Exposure below 0: excess, inside or outside the payout window. Exposure above 0: loss. Exposure 0 with at least one exception finding: bookkeeping issue. Otherwise: matched. Money still due inside the payout window is a delay (an order paid short inside its window is a delay for the part still due): it goes to the watch list (R-36), not to the exceptions | Follows from the money and answers the case's question directly (Architecture §3.6; Case §2) |
| R-22 | Small claims | Each shown on its own line; not grouped in the MVP; customer-money cases are never delayed | Dataset observation: the 45 small cases (overcharge, missing shipping, undue penalty; average about VND 25,000) sit with different merchants, providers and months and would form 44 groups (Proposal §8; Architecture §5.2) |
| R-23 | Ageing bands | 0 to 30, 31 to 60, 61 to 90, over 90 days; applied separately to money owed to the merchant and money held for customers (parameter `ageing_bucket_upper_days` = 30, 60, 90) | Standard receivables bands (Proposal §8); how long a customer has waited for a refund is the ageing that matters most (Architecture §6) |
| R-24 | Ageing start date per cause | COD not remitted, late payout: expected payout date; hold: the projected expected payout date. Overcharge, missing shipping, penalty: payout date; duplicate capture: the latest payout of its sale lines, the one that created the excess. Chargeback: debit date. Cancellation: the local date of the cancellation time. Part payment: payment date. Order marked paid with no money: order date. Cash: the counted day. Mis-linked pair: the earliest completion date (else initiation date) of its conflicting payments. Any other cause, or a start date that is absent: the order date. Every date is the local calendar date; an age below 0 counts as 0 (parameters `ageing_anchors`, `ageing_fallback_anchor`) | RN08 §F.1; Architecture §3.2, §6 |
| R-25 | Minimum sample for a rate | 5 orders (parameter `measure_min_sample_orders`). A channel or provider with fewer than 5 settled orders is marked low volume and not used to recommend; the channel verdict is "not enough data". Every rate is shown with its counts, and a rate over fewer than 5 orders of its own sample (settled orders for a fee rate, due orders for a match rate, paid and unpaid-past-grace orders for the on-time rate) is marked low volume | Architecture §3.2, §6, §7.1 |
| R-26 | Priority order of the work list | (1) Customer money: double charge, cancellation not refunded. (2) Losses with a clock: chargebacks. (3) Money at risk with an unlicensed holder: overdue COD. (4) Money at risk with a provider: overdue payout, hold, overcharge, missing shipping, undue penalty. (5) Money owed by a customer or missing in the store: part payment, order marked paid with no money, cash-drawer shortage, mis-linked pair (before and after the answer), an order whose cause is pending, a short cash day with no order. (6) Book corrections, with an unapplied transfer, a refund not synced and every other merchant-level record. (7) In transit: listed separately as "waiting, no action". Within a level: larger amount first, then older; the legal and target dates of R-29 and R-30 break remaining ties. Where this rule names no level, the case is placed by reason: a mis-linked pair stays at level 5 before its answer as after it, because the answer is what releases that money; a cause-pending order is at level 5, money not explained; a short cash day with no order is at level 5, as the cash-drawer shortage; an unapplied transfer, a refund not synced and every other merchant-level record are at level 6, records to book or explain (`queue_levels` in `backend/src/mra/core/params.py`) | The case says to handle customer money first (Case §6.2, Appendix C); a missed chargeback deadline loses the money (Case Appendix C); carriers are not licensed payment intermediaries (Case Appendix C) (Proposal §8; Architecture §5.5) |
| R-27 | Number of approvals | Two when the action amount is above VND 1,000,000 or any component changes the books, otherwise one; computed by the rule engine, never by the model, and enforced by the workflow, which refuses an approval count that breaks the rule; the second approver must be a different named person. Action amount: the exposure for a claim, the amount returned for a refund, the correction for a book entry, the payable for a link correction. Within one finding, the largest of its components' amounts counts (a refund and the entry that records it are the same money); across the findings of a bundle, the amounts are added (`bundle_amount` in `backend/src/mra/core/policy.py`) | Threshold from Case §6.4 (B-16); the definition of the action amount is the team's (Architecture §5.2) |
| R-28 | Second approver, for every merchant | A second person the owner names: a co-owner, the in-house accountant or the accounting service. The MVP seeds the accountant for companies and one named sample user per household; naming one in the product is not built | The owner may both prepare and approve, and the person who does the books may be outside the firm; alternatives considered were the bank, or one approver (Proposal §16; Architecture §5.1). Made general on 21 December 2026 with the primary user (section 1.5) |
| R-29 | Refund target for a cancelled order | 7 calendar days from the cancellation, shown as "our target, not a legal deadline" | No general legal deadline for a merchant's own refund was found; Article 38 of Law 19/2023/QH15 is narrower [S42] (Architecture §5.5) |
| R-30 | Legal payment-complaint clock | Customer may complain for at least 60 days; provider resolves within 30 working days; compensation within 5 working days of the result. Shown on a double-charge refund, a claim to a payment provider and a chargeback response; not on a carrier claim, where the contract date is shown. Working days use the sandbox calendar | Circular 15/2024/TT-NHNN, Article 6 [S20] (Architecture §5.5). Neither this date nor R-29 decides a cause, an exposure or an exception |
| R-31 | Hard case (model routing) | A case is hard if two identifiers point at different orders, the card rail had to be assumed, the amount rests on a projected date, or more than VND 1,000,000 is at stake on the order. Hard cases go to `claude-opus-5-5`; routine cases to `claude-haiku-5-5`. Not built in the MVP: every case starts on `claude-haiku-5-5`, and only R-32 sends a case to `claude-opus-5-5` (`docs/generated/agent-eval.md`, "Tiers") | Hard cases are where a wrong reading costs most; dataset observation: 49 of 367 exceptions (13.4%) are hard (Proposal §7; RN10) |
| R-32 | Re-run of a routine case on the stronger model (Claude Opus 5.5, `claude-opus-5-5`) | When the model declines, its answer does not fit the result schema, the checker rejects the result, or the result agrees only in part with the rule engine, disagrees with it or gives no opinion on the cause; once only. In the evaluation run, 140 of 367 cases (38.15%) were run again, 130 of them naming a rejection by the checker (`docs/generated/agent-eval.md`, "Tiers") | Proposal §7; RN10 |
| R-33 | Keeping a cause on the small model (not built: every case starts on the small model, as for R-31) | Only if, on that cause, the small model agrees with the rule engine as often as `claude-opus-5-5` or within one case of it, gives no in-window order a component that chases money and no order whose decision is a wait any component other than `WAIT`, and passes the checker as often | RN10. The routing table is configuration |
| R-34 | Checker on agent output | Rejects output that contains a typed figure, cites a record it was not given or another merchant's record, calls waiting money a loss, proposes an action not allowed for the cause, or contains buyer data. On rejection the rule engine's finding stands and a rule-based draft labelled "rules only" replaces the agent's text | The case asks for handling of wrong or harmful outputs (Case Part C; Proposal §7) |
| R-35 | Disagreement between agent and rule engine | Both readings shown side by side. The case is run once more on the stronger model (R-32); if the last answer still does not agree, the agent's answer is not shown and the rules' finding stands with a checked rules-only draft. A person is asked only where the rules send a finding to one. Not built as designed: a disagreement does not send a case to a person | Proposal §7; Architecture §4.6, §5.2 |
| R-36 | Waiting orders | A watch list with a re-check date (the day after grace ends); no proposal, no approval. A waiting order with no end of grace (cash on delivery not yet delivered) has no date to look again, and the note states the reason | Architecture §5.2 |
| R-37 | Match rate | Money matched = orders whose money is right (clean, plus bookkeeping exceptions other than an order of a mis-linked pair, whose exposure 0 is only where the pair's exposure was placed) ÷ due orders; fully matched = clean orders ÷ due orders; due orders exclude orders in transit and orders not yet assessed, which are counted beside the rates | Money still due inside its payout window must not enter any rate; one blended rate punishes a merchant twice for a book gap (Architecture §6) |
| R-38 | Effective fee | (Payment fee + commission) ÷ gross receivable, over settled non-cash orders not refunded, beside the contract rate; total deduction rate (all deductions ÷ gross receivable) shown next to it; gross receivable = seller basis + platform subsidy + customer shipping, from the order | Withholding and shipping are not what a channel charges to collect (Architecture §6) |
| R-39 | Settlement speed | Median calendar days from transaction to payout over paid non-cash orders (the capture used, so a duplicate is not counted twice), at its true value (2.5 stays 2.5), with count and maximum; on-time rate = paid on or before the expected date ÷ (paid + unpaid past grace) | A median over paid items alone ignores items that never arrived (Architecture §6) |
| R-40 | Open exposure | Owed to the merchant and held for customers, never netted; each total split into contractual, projected, assumed card rail, conflicting evidence and reporting convention (a cash day's shortage shown on one order). Money held for customers is a net figure: the refund owed to a customer is the amount the customer paid, and the net never reduces it | Netting hides customer money behind merchant money (Architecture §6) |
| R-41 | Channel recommendation method | Each provider judged on cost, speed, reliability, counterparty risk (a carrier holding COD is flagged) and reconciliation burden (orders per payout). Verdicts: keep, change provider, add, drop, not enough data. The thresholds are set in `RecommendParams` with their reasons (`docs/generated/rules.md`); one verdict per listed channel is chosen by a fixed precedence, with the rule that produced it. A merchant may also be advised to open a separate business account. Built with the rules only: the agent's choice, ordering and reasons are not built (section 3.2, BP-02) | Proposal §10; Architecture §7.1 |
| R-42 | VPBank terms and ranking | One row per figure with source, date and status `PUBLISHED` or `ASSUMPTION`; fees exclude VAT; a published range gives a low and a high result, never a midpoint; monthly fees and waivers applied from the merchant's own monthly turnover; a figure takes the weakest status of its inputs; options are ranked only on contract or `PUBLISHED` figures, so an assumption never moves an option up | Case §6.3; decision D-18; Architecture §7.3 |
| R-43 | Buyer personal data | Names, phone numbers, addresses and the data package's free-text fields are not loaded, so they are in no prompt, log or screen; no unmask switch, because nothing is held to unmask | Case §6.4; Proposal §9 |
| R-44 | Consent | Two purposes, bank advice (`BANK_ADVISORY`) and financing pre-check (`FINANCING_PRECHECK`), granted by the merchant owner; each grant and withdrawal stores the user, the time and the version of the text shown | Case §6.4; Architecture §5.4 |
| R-45 | Direct sales channels | `WEB` and `POS` | The merchant's own storefront and point of sale are the only channels on which it collects customer shipping itself, which decides `SHIPPING_OMITTED`; no structured field says so (dataset study) |
| R-46 | Payment methods whose money a marketplace holds | `ESCROW` | A marketplace pays the order out of its own escrow, so a claim for money it holds goes to the marketplace (method codes of the data dictionary) |
| R-47 | Payment methods whose money a carrier holds | `COD` | The carrier collects cash on delivery and holds it until it remits, so a claim goes to the carrier (method codes of the data dictionary) |
| R-48 | Payment methods paid through a payment provider | `CARD`, `EWALLET`, `QR_GATEWAY`, `VIETQR`, `TRANSFER` | The payment provider is the only holder to which the legal complaint clock (R-30) is tied; a method outside the three groups of R-46 to R-48 is not known to be a payment provider (Architecture §5.5) |
| R-49 | Citation of the legal complaint clock | Circular 15/2024/TT-NHNN, Article 6, held as one text per language, Vietnamese and English | Shown with the clock (R-30), so that the source is always stated (Architecture §5.5) |
| R-50 | Longest identifier or code that may reach a text | 64 characters | An identifier or code that reaches a text is one short token; the longest identifier in the data package is far below this, so a longer one is refused (Architecture §5.5) |
| R-51 | Ledger accounts used in a proposed entry | Cash 111, bank 112, receivable 131, other receivable 138, output VAT 3331, unclassified excess 3387, revenue 511, payment fee 642, commission 6422, withholding 811 | The package's chart of accounts and the columns of its sub-ledger; no account is checked against a merchant's own chart |
| R-52 | Priority label of each level of the work list (R-26) | Levels 1 and 2: HIGH; levels 3, 4 and 5: MEDIUM; levels 6 and 7: LOW | Maps the seven levels to the contract's three priorities: levels 1 and 2 lose money when late by a clock, 3 to 5 are money at risk, 6 and 7 are the books and receivables not yet due |

### 5.3 Financial-model parameters

The business case uses the defaults of Case Appendix B unchanged: a 3-year horizon after go-live, a 12% yearly discount rate, 1,760 productive hours per FTE a year, adoption of 20%, 50% and 80% of the target base in years 1, 2 and 3, and about 6 hours of reconciliation per merchant per week today. No default has been changed, so none needs a new source. The case gives reconciliation time per week and no number of weeks a year; the business case counts 44 weeks, the working year behind the 1,760 productive hours (44 weeks of 40 hours). This converts a default; it does not change one. The team's additional assumptions are in section 7.3.

### 5.4 Register of the rule parameters in the code

`backend/src/mra/core/params.py` holds 28 rule parameters, 10 of kind Binding (given by the case or the data package) and 18 of kind Ours (chosen by the team). The SLA and the cut-off hour are not parameters: they come from the contract row of each order. The table gives each parameter's value, kind and source as the code states them, and the row of section 5.1 or 5.2 that explains the rule. Every parameter is a `Param` with a kind and a source by construction; `backend/tests/core/test_ac_params.py`, `backend/tests/core/test_ac_policy_params.py` and the cause tests check the values and kinds of most of them.

| Parameter | Value | Kind | Source, as the code states it | Row |
|---|---|---|---|---|
| `cutoff_date` | `2026-12-02` | Binding | Appendix A | B-01 |
| `holidays` | `2026-09-02` | Binding | Appendix A | B-02 |
| `grace_business_days` | `1` | Binding | Appendix A | B-13 |
| `rounding` | half up to whole VND | Binding | Case and data package | B-08 |
| `card_rail_fallback` | domestic rail, labelled an assumption | Binding | Appendix A | B-09, R-05 |
| `primary_precedence` | `ORDER_MAPPING_ERROR`, `DUPLICATE_CAPTURE`, `CANCEL_NOT_REFUNDED`, `FALSE_PAYMENT_SUCCESS`, `CHARGEBACK`, `REFUND_NOT_SYNCED`, `PAYOUT_NETTING`, `SHIPPING_OMITTED`, `FEE_OVERCHARGE`, `PROVIDER_HOLD`, `PARTIAL_PAYMENT`, `TRANSFER_UNMATCHED`, `COD_NOT_REMITTED`, `SETTLEMENT_LATE`, `CASH_DRAWER_SHORT`, `STALE_FEE_SCHEDULE`, `FEE_NOT_ACCRUED`, `COMMISSION_NOT_ACCRUED`, `WITHHOLDING_NOT_ACCRUED`, `PLATFORM_SUBSIDY_MISSING`, `IN_TRANSIT` | Ours | Design 3.6 and the dataset study: a conflict a person must settle first, then findings that move money, then a book gap, then a delay; every catalogue code is listed | R-20 |
| `amount_tolerance_vnd` | `0` | Ours | Design 3.2: amounts are integers; a tolerance would hide a difference | R-19 |
| `mislinked_exposure_placement` | `OMS_LINKED_ORDER` | Ours | Design 3.5 and the dataset study: one payable, placed provisionally on the OMS-linked order | R-08 |
| `transfer_match_window_days` | `3` | Ours | Design 3.2: a credit dated 0 to 3 days after initiation; observed 0 to 2 days, and the measured result decides | R-15 |
| `dispute_handling_charge_vnd` | `100000` | Ours | Sandbox origin: the package's worked example of a chargeback, observed on 15 of 15 debits; not a published tariff | R-10 |
| `dispute_look_back_days` | `120` | Ours | Design 3.2: days after the payout; observed 17 to 35 days | R-11 |
| `hold_extra_days` | `0` | Ours | Design 3.2: a hold is the provider's act; the case grants no extension | R-06 |
| `direct_sales_channels` | `WEB`, `POS` | Ours | The merchant's own storefront and point of sale: the only channels on which it collects customer shipping itself (dataset study, SHIPPING_OMITTED); no structured field says so | R-45 |
| `cash_reporting_convention` | `LARGEST_PAYABLE_THEN_LARGEST_ORDER_ID` | Ours | The package's docs/reconciliation-rules.md: a day's shortage is shown on the cash order with the largest customer payable, ties to the largest order id. Ours: the carrying order is chosen among the day's cash orders that are not cancelled or returned and have no difference of their own (entitlement minus captured cash net of completed refunds); if every such order has one, among all of them, and that order is also marked cause pending and sent to review; a short day with no such order is a merchant-level finding. Assumption: a completed refund on a cash payment is paid through the refund record, not from the drawer (on the package the drawer's expected cash equals the day's cash payments on 202 of 202 days), so it is counted once, as the order's own difference | B-20 and the note under section 5.1 |
| `second_approver_threshold_vnd` | `1000000` | Binding | Case 6.4: a sandbox control; an action above this amount needs a second approver | B-16, R-27 |
| `refund_target_days` | `7` | Ours | Design 5.5: our target for refunding a cancelled order, counted in calendar days from the cancellation; our target, not a legal deadline | R-29 |
| `recheck_days_after_grace` | `1` | Ours | Design 5.2 and the overdue rule: the first calendar day after the last day of grace, the first day on which the cut-off date is later than the expected date plus grace | R-36 |
| `complaint_window_days` | `60` | Binding | Circular 15/2024/TT-NHNN, Article 6, as design 5.5 cites it: calendar days from the completion of a transaction in which a complaint may be lodged | R-30 |
| `complaint_resolution_working_days` | `30` | Binding | Circular 15/2024/TT-NHNN, Article 6, as design 5.5 cites it: working days within which a complaint must be resolved | R-30 |
| `complaint_compensation_working_days` | `5` | Binding | Circular 15/2024/TT-NHNN, Article 6, as design 5.5 cites it: working days after the resolution within which any compensation is paid | R-30 |
| `escrow_methods` | `ESCROW` | Ours | Data dictionary method codes: a marketplace pays the order out of its own escrow, so a claim for money it holds goes to the marketplace | R-46 |
| `carrier_methods` | `COD` | Ours | Data dictionary method codes: the carrier collects cash on delivery and holds it until it remits | R-47 |
| `payment_provider_methods` | `CARD`, `EWALLET`, `QR_GATEWAY`, `VIETQR`, `TRANSFER` | Ours | Data dictionary method codes paid through a payment provider, the only holder to which design 5.5 ties the legal complaint clock; a method outside the three groups is not known to be a payment provider | R-48 |
| `legal_clock_citation` | `vi`: Thông tư 15/2024/TT-NHNN, Điều 6; `en`: Circular 15/2024/TT-NHNN, Article 6 | Binding | Design 5.5: the citation of the legal complaint clock, as a text per language | R-49 |
| `identifier_max_length` | `64` | Ours | Design 5.5: an identifier or code that reaches a text is one short token; the longest identifier of the data package is far below this, so a longer one is refused | R-50 |
| `ledger_accounts` | `cash` 111, `bank` 112, `receivable` 131, `other_receivable` 138, `output_vat` 3331, `unclassified_excess` 3387, `revenue` 511, `payment_fee` 642, `commission` 6422, `withholding` 811 | Ours | The package's chart of accounts and the columns of the sub-ledger in the data dictionary: (name, account code) pairs; no account is checked against a scope's chart | R-51 |
| `queue_levels` | Level 1: `DUPLICATE_CAPTURE`, `CANCEL_NOT_REFUNDED`. Level 2: `CHARGEBACK`. Level 3: `COD_NOT_REMITTED`. Level 4: `SETTLEMENT_LATE`, `PROVIDER_HOLD`, `FEE_OVERCHARGE`, `SHIPPING_OMITTED`, `PAYOUT_NETTING`. Level 5: `PARTIAL_PAYMENT`, `FALSE_PAYMENT_SUCCESS`, `CASH_DRAWER_SHORT`, `ORDER_MAPPING_ERROR`, `CAUSE_PENDING`, `SHORT_CASH_DAY`. Level 6: `FEE_NOT_ACCRUED`, `COMMISSION_NOT_ACCRUED`, `WITHHOLDING_NOT_ACCRUED`, `PLATFORM_SUBSIDY_MISSING`, `STALE_FEE_SCHEDULE`, `REFUND_NOT_SYNCED`, `TRANSFER_UNMATCHED`, `PERIOD_COST_ADJUSTMENT`, `BANK_INTEREST`, `BANK_FEE`, `OWNER_TOPUP`, `UNEXPLAINED`. Level 7: `IN_TRANSIT` | Ours | BRD R-26: (1) customer money, (2) losses with a clock, (3) overdue COD, (4) money at risk with a provider, (5) money owed by a customer or missing, (6) book corrections, (7) in transit. Placed by reason where R-26 names no level: a mis-linked pair before its answer at 5 as after it, the answer being what releases that money; a cause-pending order at 5, money not explained; a short cash day with no order at 5, as the cash-drawer shortage; an unapplied transfer, a refund not synced and every other merchant-level record at 6, records to book or explain | R-26 |
| `queue_priority_by_level` | Levels 1 and 2: `HIGH`; levels 3, 4 and 5: `MEDIUM`; levels 6 and 7: `LOW` | Ours | BRD R-26 levels to the contract's three priorities: levels 1 and 2 lose money when late by a clock; 3 to 5 are money at risk; 6 and 7 are the books and receivables not yet due | R-52 |

### 5.5 How the data tables are linked

The product links the organisers' tables on these keys. All joining stays inside one merchant. Two empty references are never joined to each other, and where several candidates are valid the case goes to a person (R-02, R-15, R-18).

| Link | Key | Control |
|---|---|---|
| Sales orders to payments | `channel_order_ref` of the order and `provider_order_ref` of the payment | Whitespace trimmed; every payment of the order is kept (R-02, R-18) |
| Payments to settlement lines | `provider_txn_id` | One transaction may have several fee lines |
| Settlement lines to settlements | `settlement_id` | Totals per batch; adjustments that belong to no order are kept apart |
| Settlements to the bank statement | `bank_reference` of the settlement and `end_to_end_id` of the bank line | The total of the batch is compared with the credit |
| Sales orders to COD shipments | `order_id` | Delivery and collection status are checked |
| Sales orders to the journal | `order_id` | The entries of the order are read |
| Sales orders to the receivables sub-ledger | `order_id` | The receivable and the deductions booked are read |
| Payments to refunds | `payment_id` | Identifies the refunds that are completed |
| Cash drawer to cash payments | `merchant_id` and the business date | The expected cash of the day is compared with the cash counted |

## 6. MVP scope, exclusions, assumptions and risks

### 6.1 In scope

This round delivers a working MVP on the organisers' data package and the eleven deliverables of Case §8. It demonstrates that the idea works and makes business sense; it is not a product deployed for VPBank (Proposal §6).

- The whole journey on the data package: Analyze, Forecast, Evaluate, Recommend, act with approval, and follow each case until it closes (BR-49, F20).
- Matching in both directions, with candidate orders for a credit that has no order (BR-10, F06); an order whose grace ends moves to the exceptions (F07); the money owed grouped by holder and age (BR-07, F08); non-sales credits recorded and classified (BR-08, F13); the period's revenue rebuilt from the money received, as a view (BR-48, F14).
- For every order: what the merchant should receive and when, with the reasons; the kind of difference; the cause and the money at stake.
- An agent that investigates each exception, explains it and drafts the action, with a checker on its output, and a labelled rules-only mode.
- One-person and two-person approval, enforced by the workflow (BR-25, F11), the audit trail and the consent step.
- The channel recommendation with the VPBank alternative, from the rules only: 99 channel verdicts (keep 66, of which 45 for want of a supported alternative; change provider 20; add 11, of which 10 a QR code per order (ADD_ORDER_REFERENCE_QR); drop 2), and 4 merchants (MCH-009, MCH-018, MCH-027, MCH-036) advised to open a separate business account. Cash-drawer shortages (CASH_DRAWER_SHORT, 15 orders, VND 1,022,000) and owner top-ups (recorded as non-sales credits) are handled; chargebacks have their own action, tier 2 of the work list.
- The four demonstration situations, the headline edge case (ORD-01482 and ORD-01483) and the two merchant views (MCH-018, MCH-011).
- Screens 1 to 10 of Architecture §8.3, with the bank view limited to one consent-gated merchant page.

**Focus, not a limit.** The product and the pitch aim at multi-channel household businesses and micro enterprises (section 1.5). Orders from every channel in the data are still processed.

### 6.2 Exclusions

| Excluded | Reason |
|---|---|
| Executing anything: no money movement, no book entry, nothing sent to a provider or a customer | Required by Case §6.4; an approved action ends as an exported document |
| Live connections to banks, payment providers, marketplaces, carriers or accounting software (roadmap feature F18) | The case allows simulation (Case §6.1); the MVP reads the data package |
| Uploading a bank statement file | Named in the Team product proposal, §5; the MVP reads bank lines from the data package like every other source (decision D-30), and the upload is a roadmap item |
| Real merchants and real personal data | The MVP runs on synthetic data |
| The bank's portfolio view, a page of advice for relationship managers (roadmap feature F19) and the live re-run of an investigation | Cut on 14 December 2026 to recover lost time; one consent-gated merchant page and the stored result stay |
| A forecast of payout dates from each provider's observed behaviour (roadmap feature F21, numbered F20 until version 1.4) | A roadmap item after the MVP (decided 17 December 2026; Appendix C, C29 and C33). The contract date of Appendix A stays the basis of every finding and of F05 |
| Lending on verified revenue | A roadmap idea in the case (Case Appendix C); the consent gate for it is built |
| Grouping small claims into one claim per provider | Would merge almost nothing in this data (R-22); a roadmap item for real volumes |
| A mobile app | A simple web UI meets the case (Case §6.1) |
| Preparing or filing a tax return or the revenue notification (stage 8 of Case Appendix C) | The case places report and tax in the roadmap; the MVP gives only the period revenue view (BR-48), which is not a tax return |
| An e-invoice deadline rule | No dated source for a deadline (R-17) |
| Proposing a provision for a disputed card chargeback | The catalogue's default action for a chargeback includes setting aside a provision for the amount taken, but the package's chart of accounts has no provision account and the product's proposed entries use only the accounts of that chart. The proposed entry books the dispute handling charge as an expense and holds the rest of the debit as a receivable while the dispute is open; a provision, where the merchant's policy calls for one, is an entry the merchant makes outside the product (Architecture §3.2, §4.7; `_chargeback_entry` in `backend/src/mra/core/policy_journal.py`) |

### 6.3 Only if time is left

The plain-language question box (BR-41) and the rules and method screen (BR-42) were planned only if time was left. BR-41 and BR-42 are not built.

### 6.4 What is cut first, and what is never cut

The plan was to cut in this order if time ran short: charts (tables stay); AI-written channel advice for merchants other than the demo merchants; the automatic re-run of a routine case on the stronger model (a case that fails then shows a checked rules-only draft) (Proposal §13). No AI-written channel advice was built for any merchant, the demo merchants included: the Advice tab shows the rules' verdicts (BR-19, BR-20). The automatic re-run on the stronger model is built (R-32).

Never cut: the four situations and the edge case, both merchant views with the VPBank alternative, two-person approval, the audit trail, the consent step, no personal data loaded, merchant isolation, the rules-only mode, and the README's Testing section (Proposal §13).

### 6.5 Assumptions

| Label | Assumption | Reason |
|---|---|---|
| Assumption A-01 | VPBank settlement times are treated as unknown; any figure used is labelled an assumption and never moves VPBank up the ranking | VPBank publishes no settlement time (M22; RN09 Q8) |
| Assumption A-02 | A VPBank QR can be issued per order, paid at delivery, and carries an order reference that comes back in a statement or settlement file, so the payment matches its order on arrival | VPBank says dynamic QR can be created on NEOBiz but not whether it carries an order reference that returns in a file (M22); the case names per-order VietQR as a valid process change (Case Appendix C) |
| Assumption A-03 | VPBank provides reconciliation data that makes its QR money easier to reconcile for the product | VPBank advertises real-time reconciliation against its own accounts in its apps (M46) and a Merchant Zone Portal (M22), but describes no settlement or reconciliation file or API (M22) |
| Assumption A-04 | The 4 card orders whose rail matches neither fee use the domestic rail (VND 85,128 of exposure) | Appendix A's fallback; the practice set leaves the net blank (RN03) |
| Assumption A-05 | Card orders re-priced at VPBank's domestic debit rate are domestic debit cards | The data separates domestic from international rails but not debit from credit (Architecture §7.3) |
| Assumption A-06 | A buyer who now pays by COD would accept paying by QR or online card | Needed to re-price COD orders on another method; not observable in the data (Architecture §7.1) |
| Assumption A-07 | The exception rate in real trading is 5% in the base case (2% also shown), against 15.3% in the data package | The package was built to contain exceptions and the research found no market measure (RN10) |
| Assumption A-08 | One investigation uses about 8,000 cached prefix tokens, 6,250 other input tokens and 3,000 output tokens, over three requests | Estimated from the design (RN10). Measured in the evaluation run: about USD 0.0032 for a routine run and USD 0.068 for an upper run, against estimates of USD 0.0024 and USD 0.090 (`docs/generated/agent-eval.md`, "Cost, tokens and time") |
| Assumption A-09 | 10% of routine cases are run again on the stronger model | Measured in the evaluation run: every case started on the routine tier and 140 of 367 (38.15%) were run again (`docs/generated/agent-eval.md`, "Tiers"; section 7.4) |
| Assumption A-10 | VND 26,000 to the US dollar for converting model costs | Rounded from Vietcombank's selling rate of 26,010 on 27 November 2026 as listed by a rate aggregator (RN10) |
| Assumption A-11 | A household business's books follow the same flows in the product as a micro enterprise's, kept by the owner or an accounting service: the same matching, causes, approvals and close | Narrowed on 21 December 2026, when households joined the target segment. No market source measures how households reconcile, and the data package is not evidence of merchant behaviour (Case §4); the planned user talks check it (section 1.6) |
| Assumption A-12 | Order, payment and book figures of synthetic merchants, with no personal or free-text field, may be sent to the model provider for the MVP; real use needs a data agreement | Only synthetic data is processed in this round; the personal-data rules require an agreement for transfers to a third party (M33) |
| Assumption A-13 | The team's readings of the open rules (R-05 card rail, R-06 held and partly paid orders, R-08 mis-linked payments) stand until the organisers answer | Questions are raised in the official Q&A channel (Proposal §15); the case asks teams to state a consistent assumption (Case §9) |
| Assumption A-14 | The business case inputs in section 7.3 | Each is labelled there with its basis |
| Assumption A-15 | Withdrawn on 21 December 2026. Version 1.4 assumed an in-house accountant in charge of reconciling revenue | The primary user is now the person who does the books (section 1.5), so no in-house accountant is assumed (section 2.5; Appendix C, C25) |
| Assumption A-16 | Every enterprise that sells online appears in the tax authority's e-commerce data, so that the 104,000 enterprises in it are a ceiling for the target segment | The source does not define the data set; enterprises selling only through their own website or social pages may not be in it (RN11 Q9). Used only for the ceiling in section 1.3 |
| Assumption A-17 | The person who does the books prepares each action; the second approval comes from a second person the owner names (R-28); the owner gives the merchant's consent; accounting detail is shown beside each finding | The owner may both prepare and approve in a household or micro enterprise; the team product proposal does not state it (Architecture §5.1, §8.3). Section 2.5; C19 |

### 6.6 Risks

| Risk | Effect | Response |
|---|---|---|
| No model API key in time | A submission with no live AI loses most of the "meaningful AI" credit | The journey runs fully in rules-only mode; obtaining the key is a team action, not a fallback to rely on (Proposal §13) |
| The agent disagrees with the rule engine often | Lower confidence in the AI layer | Read disagreements by cause and fix the tool, prompt or rule, capped at two days; agreement below 90% on the first full pass triggers this review; if still low, report the measured number as it is (Architecture §12). On the first full pass the routine tier's first answer agreed on 93.06% of cases, so the review was not triggered (`docs/generated/agent-eval.md`) |
| Money still due inside its payout window is given an action that chases it | Money in transit presented as a loss | The checker rejects it; any count above zero in the evaluation blocks the prompt's release (Architecture §12) |
| A late clarification changes a rule | Figures change | Every rule is one parameter with a test: change it, re-run the checks, regenerate the figures (Proposal §13) |
| A number in a document differs from the code | Marks lost for inconsistency | Every document copies its numbers from the generated figures file (Proposal §14) |
| Buyer personal data reaches the video | Breach of Case §6.4 | No personal field is loaded, so none can reach the video; recorded from a fresh demo reset (Architecture §12) |
| A VPBank term changes after the 1 August 2026 schedule, or a row is entered wrongly | Wrong comparison | One row with a status and a source; correct it or set it to `ASSUMPTION` (Architecture §12) |
| Sending buyer data to a model provider is a transfer to a third party, and a transfer abroad needs an impact assessment | Legal exposure in real use | Load no buyer personal data, so no prompt carries it; list the data agreement as a condition of real use (M32, M33; Proposal §9). This is the team's reading of law-firm summaries, not a settled point |
| A customer raises a payment complaint about a double charge, or about another matter that a payment provider handles | The merchant may be on a legal complaint clock it does not know has started (M31), and a late or wrong refund can become a complaint to the bank, as the case warns (Case Appendix C) | Customer money comes first in the work list (R-26). The legal payment-complaint clock is shown, as a legal clock with its source, only on the cases it applies to: a double-charge refund, a claim to a payment provider and a chargeback response (R-30). An unrefunded cancellation carries no legal clock, because none was found; it carries the team's own 7-day refund target, shown as "our target, not a legal deadline" (R-29). Both are shown as BR-38 requires |
| The bank sees a payout when it lands, not the orders behind it, and not the money while a carrier, e-wallet or marketplace holds it (PB, section 1.6; Case Appendix C, stage 1) | Less value for the bank than expected | Position the product as a way to win merchants and move collections onto channels the bank sees (section 1.8) |
| The target segment is not sized: only a ceiling exists for enterprises, and no count of multi-channel households (section 1.3) | The business case rests on assumptions | Base, low and high scenarios with every input labelled (section 7.3); the gaps are listed in Appendix C |
| The pains are not confirmed with users: no interview has taken place (section 1.6) | The product may answer a pain that users do not feel, or miss the one they do | Talks with 3 to 5 bookkeepers before a pilot, with the six questions of section 1.6; the pilot measures one metric per pain (section 7.1). If wrong deductions turn out to be rare (M77), pain #4 narrows to knowing the effective fee per channel, which the Measures tab already shows |
| The segment is already courted by banks: OCB, and VPBank itself, advertise reconciliation of the money that passes through their own accounts (M46, M56), and MB targets multi-channel sellers by name, without a named reconciliation feature (M50) | The product's value is not distinct from existing bank tools | State what the product adds beyond each bank's own reconciliation: the money of the other channels and the reason for each difference (section 1.8) |
| Households of VND 1bn or less pay no tax on that revenue and the notification is free (section 1.6, counter-evidence) | A household may not pay for pain #1 | Test who pays as a hypothesis: the merchant by subscription, or VPBank within a service package for business accounts (section 1.5) |
| COD's share of payments may be changing; the published shares do not measure the same thing and cannot form a trend, so no direction is measured (M9) | If it is falling, there are fewer overdue-COD cases than the case suggests | The product covers every channel family; COD is one of them |
| An engineer has no local copy of the data package | The full checks cannot run before a pull request | Each engineer places the package on the first day (Proposal §13) |
| Rate limits on a new API account | Evaluation runs slowly | Lower the concurrency; the run resumes (Architecture §12) |

## 7. Success metrics and expected benefits

### 7.1 Success metrics

Each metric says how it is measured. The MVP metrics are measured on the organisers' data package in this round. The merchant, customer and bank metrics need real use: the methods below are the team's proposal for a pilot with VPBank, and a pilot is not part of this round. One exception: the model cost per investigated exception is also measured in this round's evaluation run (BR-40). Where a metric replaces a case default (section 5.3) or an input of the business case (section 7.3), the last column names it; until then it stays a case default or an assumption. Each pain of section 1.6 has one pilot metric, marked with its code in the first column: #1 the revenue gap, #2 days to flag, #3 the share matched automatically, #4 the effective fee against the contract, #5 days to close a reversal, PB the handling time per request.

| For | Metric | How it is measured | Baseline or target | Case default or business case input it replaces (sections 5.3 and 7.3) |
|---|---|---|---|---|
| The merchant | Hours a week the person who does the books spends reconciling | That person logs the time spent on reconciliation, per day, for two weeks before first use and for two weeks after one month of use; the metric is the weekly average of each period | Baseline: about 6 hours per merchant per week (Case Appendix B default; supported only by M29). Context: the one Vietnamese figure, "one to several hours each day", concerns household businesses (the secondary segment), is unattributed and covers more than reconciliation (M58), so it is not used for the target customer. Target: the share saved in section 7.3, 70% in the base case | Share of reconciliation time saved (section 7.3); hours today, a case default (section 5.3; Appendix C, C4) |
| The merchant (#2) | Days from a payout becoming overdue to the difference being flagged | For each exception whose ageing starts at the expected payout date (COD not remitted, late payout, hold; R-24), the date the product flags it minus the date the payout became overdue (expected payout date plus one business day of grace, B-13), from the rule engine's dates; reported as the median per month. Other causes have a different start date (R-24) or no date (B-12) and are not counted | Today differences are found "late, if at all" (Case Appendix C); no measured baseline. Target to be set after first use | None |
| The merchant (#1) | Gap between verified revenue and booked revenue, per period | For each period and channel, revenue rebuilt from the money received (BR-48) minus the revenue in the merchant's books, as a share of the booked revenue; with the hours spent preparing the revenue notification, logged by the person who does the books | No baseline. Target to be set after first use | None |
| The merchant (#3) | Share of incoming money matched to an order without a person searching | Value of bank credits linked to an order by the rules, or by a candidate the person confirmed at once, divided by all sales credits in the month; with the number of orders shipped before their money arrived | No baseline. Target to be set after first use | None |
| The merchant (#4) | Effective fee against contract fee, per channel | Deductions taken divided by the payment amount, against the deductions the contract in force allows, per channel and month (BR-04); with the money recovered from wrong deductions and the number of claims avoided because the books were wrong | No baseline. If few wrong deductions are found, #4 narrows to this measure (section 6.6) | None |
| The merchant (#5) | Days from a cancellation or return to the case closing | For each cancelled, returned, refunded or charged-back order, the close date of its case (BR-49) minus the date of the event, as the median per month; with the cases closed with a leg open | No baseline. Target to be set after first use | None |
| The merchant | Share of money owed that is claimed with evidence | Amount of approved claims divided by the money owed on the merchant's exceptions in the same month, from approved actions in the audit trail | To be set after first use | None |
| The merchant | Share of claimed money recovered, and revenue recovered | Money that arrives later against a claimed order, matched by the product, divided by the amount claimed. For revenue recovered, only money that would not have arrived without the claim counts: money on orders that were only late is left out (overdue COD and late payouts that arrive without a claim being accepted by the provider as logged by the person in charge of reconciliation during the pilot), and the result is divided by the merchant's revenue for the year. Money counts as recovered only when it has arrived: an approval is not a recovery | To be set after first use. Business case base: 0.15% of revenue (Assumption A-14) | Revenue recovered (section 7.3; Appendix C, C5) |
| The customer | Cancelled paid orders: refund proposed within the 7-day target. Double charges: refund proposed the day the second charge is found | Share of such cases where the proposal's time in the audit trail meets the target, from the work list | Targets R-29 and R-26 | None |
| The bank | Share of merchants consenting to bank advice | Merchants whose owner has granted the bank-advice consent, divided by active merchants, from the consent records; measured first, because the other bank metrics depend on it | Business case placeholder: 100%, no source (section 7.3) | Share of active merchants who consent to bank advice (section 7.3) |
| The bank | Collections moved to VPBank QR | Share of the merchant's collected value that arrives through VPBank QR, derived from the gross receivable per provider that the Analyze measures compute, compared with the first month of use; identifying VPBank QR credits rests on Assumptions A-02 and A-03 | Business case base: 20% (Assumption A-14) | Collections moved to VPBank QR |
| The bank | Extra average balance per merchant | Average daily current and savings balance of the merchant's VPBank accounts over a quarter, compared with the quarter before first use, from VPBank's records | Business case base: VND 15M (Assumption A-14) | Extra average balance per merchant |
| The bank | Active merchants | Merchants with at least one reconciliation run in the month, from the product's usage records | Case default: 20%, 50% and 80% of the target base in years 1 to 3 (Case Appendix B) | Adoption, a case default (section 5.3); target base (section 7.3; Appendix C, C1 and C9) |
| The bank (PB) | Handling time per merchant request | Time from a merchant's request about a payment or a payout to its close, from VPBank's request records, for merchants using the product against comparable merchants not using it | To be set with VPBank (Case Appendix C names the measure) | Not counted in section 7.3 |
| The bank | Merchant churn | Share of merchants using the product who close or stop using their VPBank merchant account within 12 months, against comparable merchants not using it, from VPBank's records | To be set with VPBank (Case Appendix C) | Not counted in section 7.3 |
| The bank | Cost to serve | Proposed: VPBank's operating cost of serving a merchant over a year (support requests, branch and call-centre handling, account servicing) under VPBank's own cost allocation, for merchants using the product against comparable merchants not using it, from VPBank's records. The allocation is VPBank's; whether VPBank can provide it is open | To be set with VPBank (Case Appendix C) | Not counted in section 7.3 |
| The bank | Model cost per investigated exception and per merchant a year | From the usage the model provider reports for every call | Estimate: USD 0.022 per exception and VND 54,000 per merchant a year (RN10). Measured on the 367 exceptions of the data package: USD 0.0293 per exception. At that cost the base merchant's assumed 94 exceptions a year would come to about VND 72,000 a year, a projection, not a measurement (section 7.4) | Part of the variable cost per active merchant |
| The MVP | Practice set on net and date | Checks on every run | 50 of 50 | None |
| The MVP | Waiting orders given an action | Evaluation run | 0 | None |
| The MVP | Agreement between agent and rule engine, per cause | Evaluation run; reported as agreement with the rule engine, not accuracy. Measured on the 367 exceptions (`docs/generated/agent-eval.md`): the first answer of the routine tier agrees on 335 of 360 cases (93.06%, 95% interval 89.95% to 95.25%); after the R-32 re-run, which disagreement triggers, every latest answer names the rules' cause; this is not an independent measure. The agent's own answer is shown on 333 of 367 cases (90.74%); the other 34 are shown from the rules. Of the 367 agreeing latest answers, 11 were rejected by the checker (10 on both tiers, 1 on the upper tier) and are among the 34 not shown. Not measured: the 100 control orders, the comparison of models and repeated runs | Reported as measured: met | None |
| The MVP | The four situations and two merchant views shown from the submitted commit | Video and README | All shown | None |
| The MVP | Approval compliance | Check that every action has the number of valid approvals that R-27 requires (BR-25). The amount threshold is tested in the rule engine (`backend/tests/core/test_ac_policy_approval.py`) and enforced by the workflow (test T13). Measurable today, in the rule engine's, the workflow store's and the API's tests of approvals | 100% | None |
| The MVP | Evidence traceability | Check each finding against the source records it names and the history of decisions behind it (BR-13, BR-26). Measurable: the findings carry the ids of their source records, and the History tab of screen 4 lists the events of the finding, its investigation and its proposal | 100% | None |
| The MVP | Unauthorised execution | Count the actions carried out without the authority of an approval (BR-23, BR-24). Holds by construction today: no route of the product moves money or writes a book entry | 0 | None |
| The MVP | Data leaking between merchants | Count the cases in which one merchant's data reaches another merchant (BR-29; test T10). Measurable today, in the tenant tests of the core, the workflow store and the API | 0 | None |

The last four MVP metrics are acceptance targets. Each row says how this round checks it.

### 7.2 Expected benefits

**For the merchant.** The person who does the books sees, for every order, what should have arrived, by when, who holds it and what did arrive, without assembling it by hand (#2). Receivables not yet due are never chased (dataset observation: 220 orders in the data are only waiting, RN08 §0). Overcharges that the bank statement hides become visible through the contract, and no claim is raised where only the books are wrong (#4; section 1.4). Credits are matched to orders in both directions (#3). Each exception arrives with a cause, its evidence and a drafted action, and is followed until it closes (#2, #4, #5); in the evaluation run the agent's own reading was shown on 333 of the 367 exceptions and the rules' on the other 34; the routine tier's first answer agreed with the rule engine on 335 of 360 cases (93.06%), and, after the R-32 re-run, which disagreement triggers, every latest answer names the rules' cause, which is not an independent measure (section 7.1; agreement with the rule engine, not accuracy). The period's revenue is rebuilt from the money received, with non-sales money apart (#1). Channels are compared on the merchant's own figures, with one verdict per channel from the rules (R-41).

**For the merchant's customers.** Money held for customers is listed first and never netted against money owed to the merchant, and a reversal closes only when the customer is refunded once (#5; R-26, R-40).

**For VPBank.** A reason for household businesses and micro enterprises to use VPBank's tools, an honest channel comparison that recommends VPBank where the evidence supports it, and, with the merchant's consent, verified revenue figures for a financing conversation (PB). These match the value the case says a bank measures (Case Appendix C) and VPBank's 2026 merchant and acquiring pillar (M19). The first is expected, not measured: its size rests on the assumptions in section 7.3, and the metrics in section 7.1 say how a pilot would measure it. The other two are not sized.

### 7.3 Business case

The inputs below are the team's, each with its reason here and in the financial model (Proposal §12, settled on 17 December 2026); the results feed the Project Overview slides.

**Fixed by the case (Appendix B):** see section 5.3.

**The team's inputs**

| Input | Low | Base | High | Basis |
|---|---|---|---|---|
| Target base (merchants) | 5,000 | 20,000 | 50,000 | Assumption about reach, not a measured segment: 2.5%, 10% and 25% of VPBank's about 200,000 SME customers of all industries [S26]. How many are multi-channel sellers is unknown. Household businesses are not counted, because no source counts VPBank's household customers (Appendix C, C11); its V20000 package for them (M20) shows the bank serves them, so they are upside the model leaves out. For scale: the base is 5.5% of the ceiling of the target segment, at most 363,585 enterprises in wholesale and retail including vehicle repair [N02]; the tax authority's e-commerce data cover over 104,000 enterprises across all sectors [N23] (section 1.3). With the other base inputs, the base NPV stays positive down to about 14,600 merchants |
| Share of reconciliation time saved | 50% | 70% | 80% | Assumption, no market measure: no source measures the time a reconciliation tool saves. The rules settle clean and waiting orders and the person who does the books keeps the exceptions (Assumption A-07: about 5% of orders), the approvals and the checks, so 50%, 30% and 20% of today's hours remain; section 7.1 measures the real share. The base case split by As-Is step (section 3.1), also an assumption with no source, to be checked by the user talks and the pilot: collecting and matching (steps 6 and 7) 3.5 hours a week, of which 0.4 remain; finding the cause (step 8) 1.5 hours, 0.6 remain; preparing, approving and submitting (steps 9 to 11) 0.6 hours, 0.4 remain; follow-up (step 12) 0.4 hours, all remain; 6.0 hours become 1.8, the 70% saved |
| Value of an hour | VND 25,500 | VND 25,500 | VND 25,500 | Assumption: the Region I minimum wage for 2026 [S41], used as a floor, so benefits are understated. Context, not a change: average monthly income in wholesale and retail was VND 11,327,000 in 2024 [N02], and most accountants earn VND 7,001,293 to VND 17,346,345 a month in 2026, method not stated [N32]. RN11 derives at least VND 54,457 an hour from the first figure, assuming 26 working days of 8 hours and excluding employer contributions |
| Merchant's yearly revenue | VND 600M | VND 1.2bn | VND 2.4bn | Assumption, bounded by dated sources: no source gives a typical revenue for the target customer. All three are far below the VND 10bn revenue ceiling of a micro enterprise in trade [N01] and sit around the VND 1bn line above which a household business files quarterly and must issue e-invoices [S16]. At this size the 6 weekly hours are about 0.15 FTE: reconciliation is a part-time task of the owner or of a part-time or outsourced bookkeeper, not of a dedicated accountant, which is the primary user of section 1.5 |
| Revenue recovered | 0.05% | 0.15% | 0.30% | Assumption, no market measure. No Vietnamese leakage figure exists, and the dataset's rates must not be used. Context: incidents with COD and e-wallet money are on record but not as a rate (M60). It counts only money that would not arrive without a claim (section 7.1): VND 0.3M, 1.8M and 7.2M a merchant a year |
| Collections moved to VPBank QR | 10% | 20% | 30% | Assumption, no measurement: the share of yearly revenue that moves from cash on delivery to VietQR Pay at VPBank, among merchants who consent to advice (next row). The product's own comparison does not rank VPBank first on QR against a 0% provider (Proposal §10), so the move is from COD, where the carrier fee and the 7-business-day wait are higher. Marketplace payouts cannot move; applying the share to the whole yearly revenue overstates it. With the other base inputs, the base NPV stays positive down to about 16% |
| Share of active merchants who consent to bank advice and act on it | 100% | 100% | 100% | Placeholder, no measurement: 100% reproduces the business case before 17 December 2026. Collections moved, and so the extra balance, count only for merchants who consent to advice (BR-27, R-44). At 50% the base NPV falls to about −VND 5.5bn. Replaced by the consent rate measured in a pilot |
| Bank's share of the 0.3% QR fee | 50% | 50% | 50% | Assumption, no market measure: VPBank does not publish how the fee is shared with the payer's bank and the switch; half is a middle value, and with the other base inputs the base NPV stays positive down to about 27%. The 0.3% is VPBank's published VietQR Pay fee [S27]. Context, not a change: VPBank offers a "Zero Fee" programme for merchants registering for QR Payment in 2026 [N31]; the business case does not model it |
| Days moved collections stay in the merchant's VPBank account | 30.4 | 22.8 | 15.2 | Assumption, no market measure: no typical SME balance was found (RN09 Q10). The values reproduce the earlier balances of VND 5M, 15M and 30M exactly. With the other base inputs, the base NPV stays positive down to about 14.4 days. Replaced by VPBank's data on the average balance of MerchantQR merchants |
| Extra average balance per merchant | VND 5M | VND 15M | VND 30M | Derived, not an input: collections moved to VPBank QR of consenting merchants, held for the days in the row above (revenue × share moved × share consenting × days ÷ 365). QR money lands in the merchant's VPBank account, so a smaller moved share also means a smaller balance |
| Margin on balances | 3% | 3% | 3% | Assumption, bounded by dated sources: no VPBank deposit rate or margin was found. It is below the lowest lending rate VPBank publishes in the sources, 3.99% a year secured under its V20000 household package [S26], and far below its e-invoice overdraft from 1.7% a month [S35]. With the other base inputs, the base NPV stays positive down to about 1.9% |
| CapEx | VND 3.0bn | VND 3.0bn | VND 3.5bn | Assumption: a team of six for six months, plus security and integration |
| OpEx per year | VND 2.4bn | VND 3.0bn | VND 4.0bn | Assumption, no market measure: run team, cloud, support. The base keeps half of the build's spend of VND 0.5bn a month running for a year; low and high are 40% and 67% of that rate and rise with the target base, so no economy of scale is claimed. With the other base inputs, the base NPV stays positive up to about VND 4.6bn a year |
| Variable cost per active merchant per year | VND 250,000 | VND 200,000 | VND 253,000 | Assumption: model usage, onboarding and support. Model usage is estimated at about VND 27,000, 54,000 and 107,000 (RN10); at the cost per exception measured in the evaluation run, and the assumed 94 exceptions a year, the base figure would be about VND 72,000 (section 7.4), VND 18,000 above it, so the base total holds only if onboarding and support take VND 128,000 instead of 146,000; onboarding and support, which has no source, is the rest: VND 223,000 in the low case and VND 146,000 in the base and high cases, which claim no economy of scale. With the other base inputs, the base NPV stays positive up to about VND 365,000 |
| Cost-to-serve saving per active merchant per year | VND 0 | VND 0 | VND 0 | Set to 0 until measured: merchant requests to the bank a year × minutes saved per request × cost per minute (section 7.1, "Cost to serve"; Case Appendix C). It would be added to the bank's income. With no QR fee and no balance income, the base NPV breaks even at about VND 645,000 per active merchant a year |

**Result over three years** (Proposal §12)

| | Low | Base | High |
|---|---:|---:|---:|
| Active merchants in year 3 | 4,000 | 16,000 | 40,000 |
| Hours saved per merchant per year | 132 | 185 | 211 |
| Hours saved in year 3, as FTEs | 300 | 1,680 | 4,800 |
| Value to merchants over 3 years (time saved, #2, #3 and #4, and recovered revenue, #2 and #4, less the QR fee they pay) | VND 26bn | VND 174bn | VND 782bn |
| Bank income over 3 years (QR fees and balances from collections moved, #3 and PB) | VND 1.8bn | VND 24.3bn | VND 148.5bn |
| Cost over 3 years (CapEx, OpEx and variable cost) | VND 12.1bn | VND 18.0bn | VND 34.5bn |
| Net benefit for the bank over 3 years (derived from Proposal §12 and the financial model: income less cost, from the exact costs of VND 12.075bn, 18.0bn and 34.475bn) | −VND 10.3bn | +VND 6.3bn | +VND 114.0bn |
| ROI for the bank | −85% | +35% | +331% |
| NPV at 12% | −VND 8.8bn | +VND 3.8bn | +VND 85.9bn |

**How to read it** (Proposal §12). On fee and balance income alone, the product loses money in the low scenario and pays back in the base one. It does not count lower churn or lower cost to serve, which the case lists among the ways a bank measures value, or lending on verified revenue, which the case treats as a roadmap idea. The value to merchants, after the QR fee they pay on moved collections, is about seven times the bank's income in the base case, most of it as time, about 185 hours a year for each merchant. So the bank has two ways to earn its share: collections that move to VPBank, or a small fee; with no QR fee and no balance income, the base NPV breaks even at about VND 645,000 per active merchant a year ("Cost-to-serve saving" row). Household businesses are not counted in the target base and are upside the model leaves out (M20). The negative low case is shown on purpose. ROI and NPV are computed from unrounded figures (the high-case cost is VND 34.475bn).

The base result assumes every active merchant consents to bank advice, a placeholder with no source; consent is the input the base case is most sensitive to (half consenting: about −VND 5.5bn), and the pilot measures it first (sections 7.1 and 7.2).

**What the bank can settle.** Two inputs only VPBank can give. With the other base inputs fixed, the base NPV turns negative if VPBank's share of the QR fee is below about 27%, or if its margin on SME deposits is below about 1.9%; with no margin at all it is about −VND 6.5bn. Two more depend on merchants: with half of them consenting to advice the base NPV is about −VND 5.5bn, and with a merchant revenue 20% lower it is about +VND 0.07bn (financial model, "Sensitivity"). The value to merchants counts no VAT on the fee and adds back none of the fees a merchant would stop paying on its current channels, because no dated source gives either.

### 7.4 Cost of running the AI

A product sold to SMEs has to be cheap to run (RN10; Proposal §7). The estimate was made before the build: prices are the model vendor's published prices, read on 10 December 2026; volumes are dataset observations; token counts are Assumption A-08. The measured figures come from the evaluation run over the 367 exceptions of the data package (`docs/generated/agent-eval.md`, "Tiers" and "Cost, tokens and time").

| Work | Estimate: share | Estimate: model and cost | Measured |
|---|---|---|---|
| Matched and waiting orders | 85% of orders (dataset observation) | None: rules only; nothing | None: rules only; nothing |
| First run of an exception | 87% of exceptions, the routine ones (dataset observation) | `claude-haiku-5-5`; USD 0.0024 each | Every exception, 367 of 367, starts on `claude-haiku-5-5`; USD 0.0032 each on average |
| Run on the stronger model | 13% hard by rule, plus an assumed 10% of routine cases run again (Assumption A-09): about 22% of exceptions | `claude-opus-5-5`; USD 0.090 each | 140 of 367 exceptions (38.15%) were run again, 130 of them naming a rejection by the checker; USD 0.068 each on average |
| Channel advice | Once a month per merchant | `claude-haiku-5-5`; USD 0.002 each | Not built: the advice is the rules' (section 3.2, BP-02) |

The estimate gives about USD 0.022 per exception, USD 8.01 for a pass over the 367 exceptions, and, for a merchant in the base case (VND 1.2bn of revenue a year, 5% of orders in exception, Assumption A-07), about USD 2 a year, or VND 54,000, against about VND 244,000 with the strongest model on everything (RN10). The measured pass cost USD 10.75 for the 367 cases, USD 0.0293 per exception (USD 10.85 with the earlier attempts the run replaced). It cost more than the estimate because the built product sends no case to the stronger model by the hard-case rule (R-31) and every case starts on the small model, and nearly four in ten were then run again on the stronger model, against the 22% planned; each run on it cost less than estimated. Only the cost per exception is measured. Projected at that mean over the base merchant's assumed 94 exceptions a year (RN10, Assumption A-07), the yearly cost would be about USD 2.75, about VND 72,000 at VND 26,000 to the dollar: VND 18,000 above the VND 54,000 of AI use in the model, so the VND 200,000 of variable cost per merchant in section 7.3 holds only if onboarding and support take VND 128,000 instead of 146,000. At VND 72,000 of AI use and VND 146,000 of onboarding and support (VND 218,000 in all) the base NPV is about +VND 3.4bn, still positive. The financial model keeps the estimate of VND 54,000. The data package was built to contain exceptions, so real trading may give easier cases and a lower share run again; the measured share is the figure to plan with until real use is measured.

## Appendix A. Glossary

### A.1 Terms

Where a Vietnamese equivalent is given in brackets, it is the term the team's Vietnamese product proposal uses. Where that document has no such term, none is given.

| Term | Meaning |
|---|---|
| Payout | The money a payment provider, marketplace or carrier sends to the merchant's bank account for a batch of orders |
| Payout window | The time the contract gives the provider to pay (its SLA, counted in business days) plus one business day of grace. Money inside the window is not late |
| Contractual net | What the merchant should receive for an order under its contract, after fees and deductions (tiền được nhận) |
| Exposure | The money at stake on an order: owed to the merchant when it is short, held by the merchant when it has received too much |
| Open receivable | An amount the merchant's books still show as owed to it for an order |
| Rail | The route a payment takes, each with its own fee. For cards the rails are domestic and international |
| Seller basis | The list price minus the merchant's own discount; commission is charged on it (cơ sở người bán) |
| Root-cause catalogue | The organisers' list of 22 codes (`reference/root_causes.csv`): 21 causes and `NONE`, which means no cause |
| Cut-off | The end of 2 December 2026, the reference date of the data package. Distinct from the cut-off hour (`cutoff_hour`) of a contract |
| Grace | One business day added after the expected payout date before an order is overdue (ân hạn) |
| Delay, loss, excess, bookkeeping issue | The four kinds of difference: money still inside its payout window (wait); the merchant is short (claim); the merchant holds a customer's money (give back); the money is right and the books are wrong (correct the books) |
| Matched, waiting, exception | The three states of an order (khớp; đang chờ; ngoại lệ). Matched: no difference. Waiting: no action, because the order's money is still inside its payout window, or because it is a COD order not yet delivered, which has no payout date yet (R-12). Dataset observation: the data and the proposal count 220 waiting orders, 219 inside their payout window and 1 COD order not yet delivered (RN08 §0, §E.3; Proposal §3). Exception: a difference that needs action |
| In transit | Another name for waiting: the same state, and in the data the same 220 orders (dataset observation). The data's code for it is `IN_TRANSIT`; the product lists these orders as "waiting, no action" |
| Rule engine | Code, without AI, that computes every amount, date, match, candidate cause and exposure |
| Agent | The AI that investigates each exception with read-only tools and drafts the action |
| Checker | Code that rejects unsafe agent output before a user sees it |
| Rules-only mode | The product running without a model, labelled as such |
| Determination | A named person's record of which reading of conflicting evidence holds |
| Consent | The merchant owner's recorded permission for a stated purpose of sharing |
| Verified revenue statement | Sales credits verified against payouts for a period, receivables not yet due and open differences, prepared for a financing conversation behind consent. Not built in the MVP: the financing pre-check consent is only recorded |
| VPBank alternative | The closest VPBank service shown beside a recommendation that names or keeps a non-VPBank service (Case §6.3) |
| Person who does the books | The primary user since version 1.5: the owner, an in-house accountant or an outside accounting service (người làm sổ sách: chủ, kế toán nội bộ hoặc dịch vụ kế toán thuê ngoài). Until version 1.4 the primary user was the reconciliation accountant, the accountant or staff member in charge of reconciling revenue |
| Target customer | Multi-channel household businesses and micro enterprises selling on two to four channels (hộ kinh doanh và doanh nghiệp siêu nhỏ bán hàng đa kênh); until version 1.4, small and medium-sized retail businesses selling on several channels |
| Micro, small and medium enterprise | For trade and services, under Decree 80/2021/NĐ-CP, Art. 5: micro, no more than 10 insured employees and revenue of no more than VND 10bn or capital of no more than VND 3bn; small, no more than 50 and VND 100bn or VND 50bn; medium, no more than 100 and VND 300bn or VND 100bn (M35) |
| Secondary segment | Until version 1.4, household businesses with a similar reconciliation process; since version 1.5 they are part of the target customer |
| Omni-channel retailer | A business that sells through its own website, social networks and marketplaces, possibly with a physical store (doanh nghiệp bán lẻ đa kênh) |
| Collection assurance service | The team's description of the solution: an AI-powered service that controls collected money and reconciles multi-channel revenue (dịch vụ kiểm soát tiền thu hộ và đối soát doanh thu đa kênh ứng dụng AI) |
| Problem areas | Data fragmentation (dữ liệu phân tán); revenue visibility (khả năng kiểm soát doanh thu); investigation and resolution (điều tra và xử lý); channel optimisation (tối ưu kênh thu tiền) |
| Action amount | The value of the action put to approval: the exposure for a claim, the amount returned for a refund, the correction for a book entry, the payable for a link correction. Within one finding the largest component counts; across findings the amounts are added (R-27) |
| Feature groups | Data intake, forecast, matching, cause investigation, proposal and approval, channel analysis (nạp dữ liệu; dự báo; đối chiếu; điều tra nguyên nhân; đề xuất và phê duyệt; phân tích kênh), codes F01 to F17 and F20, each defined in Appendix D and numbered as in the business analyst's feature list v2. The post-MVP features F18 and F19 and the roadmap payout forecast F21 are in Appendix D.3 |
| Business process (BP-01 to BP-04) | The four processes of the To-Be diagrams in section 3.2: reconciliation and exception handling; channel analysis and recommendations; merchant consent; bank access to a merchant's insights. Distinct from the pain points P01 to P08 |
| Dataset observation | A finding from the organisers' synthetic data package; never a market rate |
| Inference | A conclusion the team draws from the sources where no source states it, marked with the sources it rests on and the research note where it is drawn. It is not a choice, so it is not listed in section 6.5 |
| Assumption | A choice made where no source settles the point, stated with its reason |

### A.2 Acronyms

| Acronym | Meaning |
|---|---|
| AR | Accounts receivable: money the books show as owed to the merchant |
| BPS | Basis points: 100 BPS are 1% (`percent_bps`, `commission_bps`) |
| BRD | Business Requirements Document |
| CapEx | Capital expenditure: the one-off cost of building the product |
| CASA | Current account and savings account: the bank's low-cost deposit balances |
| COD | Cash on delivery |
| FTE | Full-time equivalent: the working time of one full-time person |
| GL | General ledger: the books' journal of entries |
| MVP | Minimum viable product: the version that has enough function to test the core journey |
| NPV | Net present value of the cash flows, here at the case's 12% yearly discount rate |
| OpEx | Operating expenditure: the yearly cost of running the product |
| RM | Relationship manager at the bank |
| ROI | Return on investment: (income less cost) ÷ cost |
| SLA | Service level agreement: the payout time a contract gives, counted in business days |
| SME | Small and medium-sized enterprise |
| VAT | Value-added tax |
| VND | Vietnamese dong; all money in this document is whole VND |

### A.3 Id prefixes

| Prefix | Stands for | Where defined |
|---|---|---|
| M | Market fact | Section 1.2 |
| S, N | Market source | Appendix B.3 (S), B.4 (N) |
| #1 to #5, PB | Pain of the merchant (#1 to #5) and of the bank (PB); P01 to P08 until version 1.4 | Section 1.6 |
| BP- | Business process of the To-Be | Section 3.2 |
| UN | User need | Sections 2.2 to 2.4 |
| BR | Business requirement | Section 4 |
| F | Feature | Appendix D |
| B- | Binding rule, given by the case or the contract file | Section 5.1 |
| R- | Rule or parameter chosen by the team | Section 5.2 |
| A- | Assumption | Section 6.5 |
| C | Open point | Appendix C |
| RN | Research note | Appendix B.2 |
| D- | Decision of the team | `docs/research/06-decisions.md` (RN06) |
| T | Test of the product | Architecture §9 |
| RTM- | Row of the requirements traceability matrix | `docs/requirements/rtm.md` |
| UC-, US- | Use case, user story | `docs/requirements/use-cases.md` |

## Appendix B. Sources

### B.1 Organisers' material

| Short name | Document |
|---|---|
| Case | Official Round 2 case study, Topic 2: AI Merchant Revenue Assurance Agent (11 pages). Binding sources, in order: the published clarifications log, the case, the data package (Case §9) |
| Data package | The organisers' synthetic dataset: 40 merchants, 2,400 orders, contracts, SLA policies, root-cause catalogue, practice set of 50 orders, worked examples, VPBank merchant-services snapshot |

### B.2 The team's documents

| Short name | Document | Location |
|---|---|---|
| Team product proposal | The team's product proposal (Vietnamese), agreed 14 December 2026; source for the customer, users, problem and solution | `docs/proposal/` |
| Proposal | Solution proposal, version 2, 14 December 2026 | `docs/proposal/proposal.md` |
| Architecture | Architecture of the MVP | `docs/proposal/architecture.md` |
| RN01 | The assignment | `docs/research/01-assignment.md` |
| RN03 | Payout rules, verified 50 of 50 | `docs/research/03-payout-rules.md` |
| RN04 | The demonstration situations | `docs/research/04-demo-situations.md` |
| RN06 | Decisions | `docs/research/06-decisions.md` |
| RN08 | The dataset study | `docs/research/08-dataset-study.md` |
| RN09 | Market research, 10 December 2026, with its source list | `docs/research/09-market-research.md`, `docs/research/09-market-research-sources.csv` |
| RN10 | AI running cost and model routing | `docs/research/10-model-cost.md` |
| RN11 | Market research on multi-channel SME retailers, 15 December 2026, with its source list | `docs/research/11-market-sme-multichannel.md`, `docs/research/11-market-sme-multichannel-sources.csv` |
| Requirements matrix | Traceability from each requirement of the case to features, screens, tests and owners | `docs/requirements/rtm.md` |
| Use cases | Use cases and user stories with acceptance criteria (deliverable 4) | `docs/requirements/use-cases.md` |
| Diagrams | The As-Is and To-Be business flows, the sequence diagram and the system overview | `docs/diagrams/README.md` |
| Financial model | The business case behind section 7.3 | `docs/business/financial-model.md` |
| README | What runs today, how to run it, and the Testing section that shows the four situations | `README.md` |

### B.3 Market sources cited

All were accessed on 10 December 2026. Titles are as recorded in the source list.

| Id | Publisher | Title | Date |
|---|---|---|---|
| S01 | Viet Nam News (reporting Dept of E-commerce and Digital Economy, MOIT) | Viet Nam sees strong e-commerce growth in 2025 | 30 Dec 2025 |
| S02 | VietnamNet | Vietnam's digital economy hits USD 39 billion (e-Conomy SEA 2025) | 26 Nov 2025 |
| S04 | TGM Research | Vietnam e-commerce payment shift 2025 | 23 Jun 2025 (page updated 28 Oct 2026) |
| S05 | Thi truong Tai chinh Tien te (NAPAS conference report) | NAPAS to chuc hoi nghi trien khai nhiem vu 2026 | 21 Jan 2026 |
| S07 | Antom (Ant Group payments vendor), citing Worldpay | Antom Vietnam market page | Undated |
| S09 | Tạp chí Kinh tế - Tài chính (academic article) | Thanh toan trong thuong mai dien tu tai Viet Nam ... 2026-2030 | 17 Dec 2025 |
| S10 | GHTK (carrier) | Rut tien GHTK bao lau nhan duoc | 30 Sep 2025 |
| S12 | GHN (carrier) | Tien thu ho COD (FAQ) | Undated |
| S13 | Ministry of Industry and Trade, Dept of E-commerce and Digital Economy | Dam bao giao dich trong thuong mai dien tu ... | 15 Mar 2024 |
| S14 | Tap chi Luat su Viet Nam (lawyer op-ed) | Gop y hoan thien Luat Thuong mai dien tu tu goc nhin chuyen phat nhanh | 25 Oct 2025 |
| S15 | Thoi bao Tai chinh Viet Nam | Nghi dinh 68/2026/ND-CP ... | 10 Mar 2026 |
| S16 | Nhan Dan | Nguong 1 ty dong va cu hich thay doi cach quan ly ho kinh doanh | 26 May 2026 |
| S17 | General Statistics Office (nso.gov.vn), source Ministry of Finance | Household business tax/e-invoice figures 9M 2025 | 21 Oct 2025 |
| S19 | EY Vietnam | Nghi dinh so 356/2025/ND-CP ... | 3 Mar 2026 |
| S20 | State Bank of Vietnam via Government e-portal (consolidated text) | Consolidated Circular 15/2024/TT-NHNN on cashless payment services | 30 Jun 2026 |
| S23 | VPBank | Giai phap thanh toan (household business) | Undated (2026) |
| S25 | Thương hiệu & Công luận | VPBank SME: Mot ma MerchantQR ... | 4 Sep 2026 |
| S26 | VPBank | Annual Report 2025 | Mar 2026 |
| S27 | VPBank | Bieu phi dich vu chap nhan thanh toan cua VPBank | 24 Jul 2026 (effective 1 Aug 2026) |
| S28 | VPBank | VPBank thong bao cap nhat bieu phi dich vu chap nhan thanh toan | 24 Jul 2026 |
| S30 | Stripe | Bank reconciliation | Undated |
| S31 | IT Brief Australia (Adyen/YouGov survey) | Australian SMEs lose time to payment inefficiencies | 12 May 2025 |
| S35 | VPBank | Thau chi hoa don dien tu tren HILO | 1 Aug 2026 |
| S40 | LuatVietnam | Nghi dinh 117/2025/ND-CP | 11 Jun 2025 |
| S41 | Hà Tĩnh provincial portal | Tang luong toi thieu vung tu 1/1/2026 | 11 Nov 2025 |
| S42 | Caselaw.vn (law text) | Luat Bao ve quyen loi nguoi tieu dung 19/2023/QH15 | 20 Jun 2023 (law date) |
| S44 | State Bank of Vietnam | Trien khai thi hanh Luat Bao ve du lieu ca nhan | 5 Dec 2025 |
| S45 | PwC Vietnam | Quy dinh moi ve bao ve du lieu ca nhan | Jan 2026 |
| S46 | Tap chi Cong Thuong (citing VECOM EBI 2025) | Thuong mai dien tu Viet Nam: tang truong manh nhung ap luc phan hoa lon | 29 Dec 2025 |
| S48 | Sapo (vendor survey, about 15,000 sellers) | Khao sat tu Sapo ... | 10 Jul 2025 |
| S49 | Sapo (vendor blog) | Doi soat COD | 14 Aug 2026 |
| S51 | Techcombank | Cong cu quan ly doanh thu (household businesses) | Undated |
| S52 | Techcombank | Hoan tien 900k khi lien ket phan mem ban hang | 13 Mar 2026 |
| S53 | General Statistics Office | Buc tranh phat trien doanh nghiep Viet Nam nam 2025 | 12 Jan 2026 |
| S55 | VietnamNet (YouNet ECI report) | Online shopping rises 26% but easy growth is over | 12 Feb 2026 |
| S56 | Doanh nhan & Phap luat | Thuong mai dien tu 2025: tong giao dich can moc 458.000 ty dong | 13 Feb 2026 |
| S57 | VnEconomy (Tap chi Kinh te Viet Nam issue 47-2025) | Thanh toan QR tai Viet Nam: Buoc chuyen tu P2P sang P2M (title shown on the page; its web address reads tu-chuyen-khoan-ca-nhan-den-thanh-toan-thuong-mai-chuan-quoc-gia) | 24 Nov 2025, the date of the printed issue given on the page, which shows no web date of its own (checked 21 Dec 2026) |
| S58 | VCCI (Bao Dau tu, Ministry of Planning and Investment data) | Chiem gan 98% tong so doanh nghiep ... | 28 Feb 2025 |
| S59 | Stockbiz (republished from Dien dan Doanh nghiep) | Thue chuyen tu quan ly thu sang ho tro tuan thu trong nam 2026 | 10 Jan 2026 |
| S60 | VCCI (Kinh te & Do thi) | KiotViet dong hanh cung ho kinh doanh ... | 17 Jun 2025 |
| S61 | Nong nghiep & Moi truong (VPBank SME content) | VPBank SME thuc day tai chinh toan dien ... | 3 Jul 2026 |
| S63 | SePay (vendor) | Virtual account by order | Undated |
| S64 | Intuit QuickBooks | Accounting AI / Accounting Agent (US page) | Undated |
| S65 | FF News (Xero announcement) | Xero partners with Stripe to help small businesses get paid faster | 2 Aug 2017 |
| S66 | Sapo (vendor) | Sapo la gi | Undated |

### B.4 Market sources cited for the SME segment

All were accessed on 15 December 2026. Titles are as recorded in the source list of RN11.

| Id | Publisher | Title | Date |
|---|---|---|---|
| N01 | Caselaw.vn (law text) | Nghi dinh 80/2021/ND-CP huong dan Luat Ho tro doanh nghiep nho va vua | 26 Aug 2021 (issued; effective 15 Oct 2021) |
| N02 | Statistics Office, Ministry of Finance | Sach trang doanh nghiep Viet Nam nam 2026 (Vietnam Enterprise White Book 2026) | 6 Oct 2026 |
| N03 | Vietnam E-commerce Association (VECOM) | Vietnam E-Business Index Report 2026 (EBI 2026; English and Vietnamese PDFs linked from the page via Google Drive) | 27 May 2026 (page); PDF files dated 23 Jul 2026 |
| N04 | Sapo (vendor blog) | Buc tranh kinh doanh 2025 (survey of 15,000 Sapo sellers) | 30 Jan 2026 (datePublished in page metadata; modified 31 Jan 2026) |
| N05 | KTSG Online (Saigon Times; now hosted by Tuoi Tre) | Khao sat cua Sapo: hon 57% nha ban le dung hinh thuc ban hang da kenh | 6 Jan 2023 |
| N06 | VCCI (republishing Bao Cong Thuong) | Tu 9/5 TikTok Shop tiep tuc tang bieu phi voi nha ban hang | 4 May 2026 |
| N07 | VCCI (republishing Tap chi Tai chinh Doanh nghiep) | Yeu cau Shopee khong ap dung cac loai phi moi voi nguoi ban hang | 30 May 2026 |
| N08 | VCCI (republishing Tap chi Dau tu Tai chinh) | San thuong mai dien tu dua tang phi day nguoi ban hang vao the kho | 23 May 2026 |
| N10 | Shopee (company blog) | So du tai khoan Shopee la gi | 22 Mar 2026 |
| N11 | Sapo (vendor feature page) | Doi soat don chua thanh toan | 1 Apr 2025 (last updated) |
| N12 | J&T Express Vietnam (carrier) | General Terms and Conditions | Undated (copyright 2026) |
| N13 | Báo Thanh tra | Khoi to bat tam giam doi tuong chiem doat tien COD cua khach hang | 22 Apr 2025 |
| N14 | Bao Van hoa | Khoi to 2 nhan vien giao hang o Tuyen Quang vi chiem doat tien COD | 19 Sep 2026 |
| N15 | Government of Viet Nam (decree text; image PDF read visually) | Nghi dinh 117/2025/ND-CP quan ly thue doi voi hoat dong kinh doanh tren nen tang TMDT nen tang so cua ho ca nhan | 9 Jun 2025 (signed on portal 11 Jun 2025) |
| N16 | Government of Viet Nam (decree text; image PDF; pages 1-2 read visually) | Nghi dinh 248/2026/ND-CP quy dinh chi tiet mot so dieu cua Luat Thuong mai dien tu | 30 Jun 2026 (signed on portal 6 Jul 2026) |
| N17 | Forvis Mazars Vietnam | Cap nhat Thue & Phap ly Thang 5/2026 | May 2026 (file created 26 Jun 2026) |
| N18 | Hà Tĩnh provincial portal (reprint of VTV) | Tu 1/7 doanh nghiep sieu nho duoc bo tri nguoi than lam ke toan | 28 May 2026 |
| N19 | Sapo (vendor feature page) | Doi soat van chuyen tren danh sach van don | 3 Dec 2025 (last updated) |
| N20 | MISA (vendor help centre) | Ngan hang dien tu (AMIS Ke toan) | 4 Dec 2026 (updated) |
| N21 | MISA (vendor page) | AMIS Ke toan: ngan hang | Undated (copyright 1994-2026) |
| N22 | Tạp chí Kinh tế - Tài chính (Thue & Hai quan section; Ministry of Finance magazine) | Xac thuc 100% nguoi ban de doi chieu dung doanh thu tren san | 5 Dec 2026 |
| N23 | Báo Pháp luật Việt Nam (figures attributed to the Tax Department) | Thu thue thuong mai dien tu dat 241.000 ty dong ... | 3 Dec 2026 |
| N24 | A2X (vendor) | A2X ecommerce accounting | Undated (copyright 2026) |
| N25 | Thi truong Tai chinh Tien te (member news; MB's own claims) | MB mang giai phap tai chinh chuyen biet den cong dong nha ban hang online | 10 Dec 2026 |
| N26 | Tap chi Cong Thuong | SeABank ra mat SeAPayment ... | 21 Apr 2026 |
| N27 | Vietnam Banks Association (VNBA) | OCB ra mat giai phap thanh toan cho ho kinh doanh va doanh nghiep | 27 Feb 2026 |
| N28 | Tap chi Toa an | OCB tien phong trien khai goi giai phap thanh toan toan dien cho ho kinh doanh va MSME | 10 Mar 2026 |
| N29 | VPBank | VPBank dat loi nhuan gan 30.000 ty dong sau 9 thang ... | 19 Oct 2026 |
| N30 | VPBank | Shop Thinh Vuong Pro ... | 2 Jul 2026 |
| N31 | VPBank | Mot ma QR - quan ly da phuong thuc thanh toan | 1 Jan 2026 (promotion 1 Jan 2026 to 31 Dec 2026) |
| N32 | WageIndicator Foundation | Ke toan vien: muc luong | Undated (2026) |
| N33 | Báo Pháp luật Việt Nam (citing Metric) | Thuong mai dien tu Viet Nam dat 442.000 ty dong sau 9 thang ... | 28 Oct 2026 |
| N34 | CafeF (from Market Times; citing Metric) | 48.000 gian hang dong cua sau mot nam ... | 8 Jul 2026 |
| N35 | GHN (carrier) | GHN chan thanh xin loi vi thong tin khong kip thoi den quy khach hang | 10 Apr 2022 (updated 1 Jun 2023; event 24 Aug 2021) |
| N36 | Nhanh.vn (vendor manual) | Don gui qua Nhanh (doi soat) | Undated |
| N37 | Sapo (vendor feature page) | Nhap file doi soat kenh san TMDT | 25 Jun 2025 (last updated) |
| N38 | MoMo (e-wallet) | Tinh nang moi: quan ly giao dich chua ghi nhan | 7 Feb 2024 |
| N39 | VietnamNet | Tax compliance costs put Vietnam's small businesses under pressure | 21 Apr 2026 |

Sources N40 to N60 were opened on 21 December 2026 for the five pains of section 1.6 (the product owner's proposal of 21 December 2026 and the team's evidence file). The proposal used provisional codes; these are the codes of this document.

| Id | Publisher | Title | Date |
|---|---|---|---|
| N40 | VietnamFinance | 600 shop nguy co mat trang 5,5 ty cho Cong ty giao hang GNN ... | 4 Sep 2018 |
| N41 | Báo Pháp luật Việt Nam (Doanh nhân section; reports the Tax Department's guidance) | Ho kinh doanh ra soat doanh thu cuoi nam 2026, hoan tat thong bao truoc ngay 31/1/2027 | 29 Nov 2026 |
| N42 | Báo Pháp luật Việt Nam | Ho kinh doanh dat doanh thu tu 1 ty dong tro xuong duoc hoan, bu tru thue nop qua san ngay tren mau 01/TKN-CNKD | 27 Nov 2026 |
| N43 | VTV | Tai khoan ca nhan nhan tien kinh doanh: Dau la lan ranh tron thue? | 1 Dec 2026 |
| N44 | Thương hiệu & Công luận | Shopee va TikTok Shop dong loat tang phi, nguoi ban chiu ap luc lon hon | 16 May 2026 |
| N45 | TikTok Shop Seller University (Vietnam) | Settlement period tiers (knowledge article 8831988245645057) | 1 Jul 2026 (last updated) |
| N46 | GHTK (carrier) | ghtk.vn: COD payment sessions | 14 Oct 2025 |
| N47 | Dân trí | Phi san vuot 34% gia tri don hang, cach nao giam ganh nang cho nguoi ban | 8 Nov 2026 |
| N48 | Tạp chí Kinh tế - Tài chính | Survey of 150 SMEs in the north (title not recorded in the team's notes) | 26 Jun 2026 |
| N49 | freehire.me (job advertisement by Halocom) | Ke toan doi soat san | 19 Nov 2026 |
| N50 | Thời báo Tài chính Việt Nam | Thue tinh Dak Lak day manh thanh toan khong dung tien mat trong ho kinh doanh | 25 Jun 2026 |
| N51 | VietTimes | Uy ban Canh tranh Quoc gia yeu cau Shopee khong ap dung cac loai phi moi | 28 May 2026 |
| N52 | VAR eCOM (reconciliation service provider) | Bang phi Shopee 2026 | 23 Sep 2026 |
| N53 | MISA eShop (vendor page) | Phan mem quan ly don hang online tot nhat hien nay | 18 Nov 2026 |
| N54 | Sapo Help (vendor help page; only the description was read) | Doi soat thue san TMDT Shopee, TikTok Shop tren Sapo OmniAI | Undated |
| N55 | VOV | Dung app tao thong bao chuyen tien gia de lua nhieu chu cua hang | 29 Jun 2026 |
| N56 | Báo Pháp luật Việt Nam (Doanh nhân section) | Xu ly hoa don dieu chinh va bu tru thue khi khach hoan tra mot phan don hang thuong mai dien tu | 9 Dec 2026 |
| N57 | Doanh nghiệp Hội nhập | Gia tang khieu nai trong thuong mai dien tu: hoan tien va khoa tai khoan chiem ty le cao nhat | 21 Oct 2025 |
| N58 | VnEconomy | Hoan thien mat xich phan luong giao dich trong thanh toan so | 27 Oct 2025 |
| N59 | Đình Đại (reconciliation service provider) | Marketplace reconciliation service (title not recorded in the team's notes) | 2026 |
| N60 | VnExpress | KiotViet free tax and accounting software for households (title not recorded in the team's notes) | 26 Sep 2025 |

## Appendix C. Points for the team to decide or complete

**Claims about the target segment (multi-channel SME retailers): what was found and what remains open** (RN11, "Gaps that remain")

| # | Claim the BRD needs | What was found | What remains open | Where it is used | Who completes it | Status for this round |
|---|---|---|---|---|---|---|
| C1 | How many SMEs in Vietnam sell on several channels, and how many of them are retailers | Enterprise counts by statistical section (M36, M37); over 104,000 enterprises in the tax authority's e-commerce data (M38); channel shares among VECOM's responding enterprises (M39) | A retail-only count and a multi-channel SME count. Only a ceiling can be stated, no range (section 1.3) | Sections 1.3, 1.5, 6.6; the target base in 7.3 | Product and marketing | Accepted as open for this round. No source found counts retail-only or multi-channel SMEs; the BRD states a ceiling only and the target base stays an assumption about reach (section 7.3) |
| C2 | The share of such SMEs that have an accountant or staff member in charge of reconciliation (no longer needed: Assumption A-15 withdrawn with C25) | From 1 July 2026 micro enterprises may use relatives or outside services for accounting (M54); 88% of responding enterprises use accounting software (M41) | No share found (Assumption A-15) | Primary user (sections 1.5, 2.5); C25 | Product and marketing | Accepted as open for this round, with C25. No share was found; Assumption A-15 and its risk in section 6.6 stay |
| C3 | Their sales-channel mix and their collection mix (COD, transfer, QR, card, e-wallet) | Enterprise channel and payment shares, transfer 91% and cash 85% (M39, M40); a vendor's own sellers: about 70% of transactions non-cash, yet cash and COD the two most common methods on most channels (M51) | Not retail-specific or size-specific; no COD share for enterprises | Channel focus (section 1.5) | Product and marketing | Accepted as open. The BRD uses the enterprise shares with their population and says that COD is not measured for enterprises (section 1.5) |
| C4 | How many hours a week their reconciliation takes in Vietnam | One unattributed estimate for household businesses, "one to several hours each day" (M58) | No measured figure; the 6-hour default still rests on an Australian vendor survey (M29) | Section 7.1 baseline; section 7.3 | Product and marketing | Accepted as open. The case default of 6 hours stays as the baseline; section 7.1 gives the method that would replace it |
| C5 | How much revenue they lose or receive late | Fee rises and deductions documented (M42, M43, M59); COD and e-wallet incidents (M60) | No leakage or late-payment rate; the dataset's rates must not be used | "Revenue recovered" in section 7.3 | Product and marketing | Accepted as open. The recovered-revenue input stays an assumption; section 7.1 gives the method that would replace it |
| C6 | The tools they use today (the team product proposal names Excel, sales software, accounting software, partners' reports and bank statements) | Accounting software 88%, POS software 18% among responding enterprises (M41); what MISA, Sapo and Nhanh.vn reconcile (M57) | Excel use not measured; KiotViet, Haravan and Pancake features not opened | Sections 1.5 and 3.1 | Product and marketing | Accepted as open. Excel use stays unmeasured, and the KiotViet, Haravan and Pancake features are not described in this document |
| C7 | The five pains #1 to #5 and the bank's pain PB as experienced by users | Dated market facts for each pain (M64 to M79), with counter-evidence (section 1.6) | No user survey or interview | Section 1.6 | Business analyst, with product and marketing | Accepted as open for this round. Only asking users can close it; section 1.6 states once that the pains are market evidence, not yet confirmed with users, and gives the planned check (C34) |
| C8 | The cost of an hour of an SME accountant's time | Average income in wholesale and retail VND 11,327,000 a month in 2024; most accountants VND 7,001,293 to VND 17,346,345 a month in 2026 (M55) | Employer on-costs; an SME-accountant wage survey. The business case keeps the minimum-wage floor (section 7.3) | "Value of an hour" in section 7.3 | Product and marketing | Accepted as open. The business case keeps the minimum-wage floor, which understates benefits |
| C9 | How many of VPBank's about 200,000 SME customers are multi-channel retailers, and how many merchants use VPBank's acceptance services | Nothing new; the results release for the first nine months of 2026 has no SME counts (M24) | Both counts | Section 1.8; the target base in 7.3 | Product and marketing | Accepted as open for this round: a question for the organisers, raised by the project manager with C20. The target base stays an assumption |

**Figures the BRD needs that do not exist in the repository**

| # | Missing figure | What was found | Current treatment | Status for this round |
|---|---|---|---|---|
| C10 | VPBank settlement times, reconciliation data and per-order QR | Dynamic QR on NEOBiz (M22); real-time reconciliation against VPBank accounts in Shop Thịnh Vượng Pro (M46) | Settlement times, a settlement file or API, and whether a dynamic QR carries an order reference remain open: Assumptions A-01 to A-03 | Accepted as open for this round: a question for the organisers, raised by the project manager with C20. The figures stay under Assumptions A-01 to A-03 |
| C11 | VPBank's number of household business customers | Not found (RN11) | Not stated; no public source (RN09 Q10) | Accepted as open. Not needed by any figure in this document |
| C12 | Thresholds of the channel-recommendation verdicts (keep, change provider, add, drop) | Set by the build, not by research | Left to the builders as parameters (Architecture §13); R-41 states the method without values | Closed: set by the build, `RecommendParams`, values and reasons in `docs/generated/rules.md`. On the data package they give keep 66, change provider 20, add 11 and drop 2 of 99 channel verdicts (`docs/generated/figures.md`, section 9) |
| C13 | Measured token counts, model quality and agent agreement per cause | Set by the evaluation run, not by research | Estimates in section 7.4 | Settled on 18 December 2026 by the evaluation run of 17 December 2026: agreement, tiers, tokens and cost are measured in `docs/generated/agent-eval.md`, and section 7.4 sets them beside the estimates. The control orders, the comparison of models and repeated runs were not run |
| C14 | A NAPAS domestic-card dispute deadline | Not found (RN09 Q9) | No date shown for domestic card disputes | Accepted as open for this round |

**Decisions and checks for the team**

| # | Point | Who decides | Status for this round |
|---|---|---|---|
| C15 | Product name: REVIA, short for Revenue Intelligence Assistant | The product owner, 17 December 2026 | Settled |
| C16 | Definitions of the single features F01 to F16, and confirmation of the feature group given to each requirement in section 4 (in particular consent, placed under data intake with F02, and since version 1.5 as F17, non-sales credits, placed under matching with F13, and the Analyze measures, placed under channel analysis) | Business analyst | Settled on 18 December 2026 by the product owner's approval of the whole document: the definitions in Appendix D and the groups of BR-08, BR-27 and BR-28 stand as written. Consent as part of F02, under data intake, was confirmed on 17 December 2026 (C30) |
| C17 | The transfer-matching window in R-15 is 0 to 3 days (parameter `transfer_match_window_days` in `backend/src/mra/core/params.py`; Proposal §8 said 0 to 2 days) | Business analyst with the AI and data engineer | Settled in the build |
| C18 | The full precedence order of root causes is the one listed in R-20 (parameter `primary_precedence`, all 21 cause codes, in `backend/src/mra/core/params.py`) | AI and data engineer, recorded by the business analyst | Settled in the build |
| C19 | Confirmation of the design decisions derived from the primary user: the person who does the books prepares, a second person the owner names approves (R-28), the owner gives consent, accounting detail is shown beside each finding (section 2.5, Assumption A-17) | The whole team | Settled on 21 December 2026 with C25: Assumption A-17 restated for the person who does the books, and R-28 made a rule for every merchant |
| C20 | Answers from the organisers on mis-linked payments, card orders with an undetermined rail, held and partly paid orders, the submission format and the clarifications log (Proposal §15), and on the two VPBank questions of C9 and C10 | Project manager, who raises them | Accepted as open for this round |
| C21 | The use cases and user stories (deliverable 4) are a separate document; its link is in section 4 | Business analyst | Settled: the link to `docs/requirements/use-cases.md` (version 1.2) is in section 4 |
| C22 | Comparison of section 5 with `backend/src/mra/core/params.py` before the final version; the module holds 28 parameters, 10 binding and 18 of the team's own | Business analyst | Settled on 18 December 2026 by the product owner's approval of the whole document: all 28 parameters are in section 5 with value, kind and source, listed in the register of section 5.4 (rows R-45 to R-52 cover the eight parameters that no other row covers) |
| C23 | Confirmation of the business case inputs and results in section 7.3 before the slides | Product and marketing | Reviewed on 17 December 2026 (issue 32): the project manager's review of the inputs, reasons and results in section 7.3 and the financial model. Confirmed on 18 December 2026 by the product owner's approval of version 1.0, which stands for product and marketing's confirmation; figures frozen on 18 December 2026 |
| C24 | Diagrams for sections 3.1 and 3.2 | Project manager | Settled on 17 December 2026: the business analyst's revised BPMN diagrams, the As-Is and the To-Be in four processes BP-01 to BP-04, are in sections 3.1 and 3.2, with their PDF sources in `docs/diagrams/` |

**C25. How the primary user is worded.** Settled on 21 December 2026 by the product owner: option (b), "the person who does the books" (the owner, an in-house accountant or an outside accounting service). Sections 1.5, 2.1, 2.2 and 2.5 use it; Assumption A-15 and its risk are withdrawn; the design decisions of section 2.5 are restated in Assumption A-17 and R-28. The options as they were weighed:

| Option | What it changes |
|---|---|
| (a) Keep "the accountant or staff member in charge of reconciling revenue" | Matches the team's agreed idea and the case's merchant accountants (Case §3). Nothing in the document changes. Assumption A-15 and the risk in section 6.6 stay, and the pitch addresses firms large enough to have such a person |
| (b) Word it as "the person who does the books": an in-house accountant, the owner, or an outside accounting service | Matches the size distribution and Circular 58 (M37, M54). Changes the primary user in section 1.5 and the needs in sections 2.1 and 2.2; Assumption A-15 and its risk are no longer needed. The design decisions in section 2.5 (the accountant prepares, the owner is normally the second approver and gives consent) and C19 need a second look, because the owner may then be both preparer and approver; the design would also have to say whether an outside service may hold a company's accountant role. The problem statement in section 1.7 and the team product proposal would need the same wording |

**Points for the business analyst and the product owner**

| # | Point | Who decides | Status for this round |
|---|---|---|---|
| C26 | Whether the BRD should say which terms are checked for marketplace sellers. The case raises it as guidance, not as a required item: "Small sellers rarely have a separate contract with the platform, so state which terms you check against" (Case Appendix C). In the MVP the terms are the contract rows of the data package (B-03) | Business analyst and product owner | Settled on 21 December 2026: B-03 and BR-09 state that, for marketplace sellers too, the terms checked are the contract rows of the data package, applied by effective date |
| C27 | BR-30 to BR-32 and BR-34 trace to the case but to no user need or pain (sections 2.2 to 2.4, 4.2); BR-08 now traces to UN08 and pain #1, and BR-33 to UN02 and pain #2. Whether that is intended, or whether a need should be added | Business analyst and product owner | Accepted as open for this round |

**Points on the business analyst's working documents and feature list**

| # | Point | Who decides | Status for this round |
|---|---|---|---|
| C28 | Whether the business analyst's Vietnamese working text is meant as the submitted BRD or as the source text for this English BRD (D-05 sets English for documents) | Business analyst | Settled on 17 December 2026: only the English BRD is submitted; the Vietnamese text is a working aid that helps the team follow and read quickly (document control). Since 19 December 2026 the English BRD handed in is the submission edition (`docs/brd/brd-submission.md`), written within the organisers' 20-page limit from this detailed edition |
| C29 | Whether a forecast of payout dates from each provider's observed behaviour (median and 90th percentile of the delay, on-time rate; F20 in the feature list until version 1.4, F21 since) is a roadmap item or is dropped | Business analyst | Settled on 17 December 2026: it stays, as a roadmap item after the MVP (Appendix D.3; section 6.2). It is not built, and the contract date stays the basis of every finding and of F05. Renumbered F21 on 21 December 2026, when F20 became following a case to close (feature list v2) |
| C30 | Whether the former consent feature F17 is merged into F02, and whether the roadmap features F18 to F20 keep their numbers | Business analyst | Settled on 17 December 2026: F17 was merged into F02, keeping the consent process. Reversed on 21 December 2026 by the product owner: the business analyst's feature list v2 numbering is adopted, so consent recording is F17 again (Ghi nhận đồng ý theo mục đích), F02 is access by merchant, and the consent process stays as described, tied to BR-27, R-44 and BP-03 and BP-04 (Appendix D, F17). F18 and F19 keep their numbers; the forecast became F21 |
| C31 | Whether the channel focus is narrowed to the merchant's own website or keeps the cross-channel collection mix of decision D-21 | Business analyst, with product and marketing | Settled on 17 December 2026: the channel mix of D-21 stays; the merchant's own website is one of the focus channels, not the only one (section 1.5) |
| C32 | Whether a hand illustration for MCH-018 and MCH-011 (fees divided by the payment amount over their e-wallet orders on the website) belongs in this document | Business analyst | Settled on 17 December 2026: the illustration stays as an illustration, with its method stated, and conclusions that are not implemented are left out. Since then the product computes the measures per channel and per provider and the channel verdicts (rules only), so the illustration uses the product's figures and method (R-38, R-39, R-41; Appendix E.1, example 7) |
| C33 | Whether any work on F18 to F20 (live connections, a page for relationship managers, a forecast from provider behaviour) is planned before submission | Product owner | Settled on 17 December 2026: F18, F19 and the forecast (now F21) are not built in the MVP and stay in the roadmap (Appendix D.3; section 6.2; BR-43 and BR-44 are "Won't in this round") |
| C34 | Talks with 3 to 5 bookkeepers to check the five pains, with the six questions of section 1.6 | Product and marketing, with the business analyst | Open: planned; no talk has taken place. Until then the pains are market evidence, not yet confirmed with users |

## Appendix D. Feature definitions

The eighteen single features, F01 to F17 and F20, numbered as in the business analyst's feature list v2 of 21 December 2026, belong to the six feature groups of section 4. Each is defined in two tables: D.1 gives what it is and who acts, D.2 gives its data, its expected result and controls, and the requirements and rows of the matrix (`docs/requirements/rtm.md`) it serves. Screens are numbered as in Architecture §8.3; section 4 gives the name of each. The definitions were settled on 18 December 2026 by the product owner's approval of the whole document (Appendix C, C16). Which features are built today is stated in the README (Status) and the matrix, not here.

### D.1 What each feature is

| Code | Feature | Group | Definition | Actor; processing | Depends on |
|---|---|---|---|---|---|
| F01 | Connect sources and load data | Data intake | The product loads and checks the reconciliation data from the sources the organisers provide | System (simulated connectors at start-up) | None |
| F02 | Limit data by merchant (Giới hạn dữ liệu theo người bán) | Data intake | The product limits access by merchant: a user of merchant A cannot see merchant B's data, even by changing an id in the API | Authorised user; system | None |
| F03 | Mask buyer information | Data intake | The product masks buyers' personal data before the data is shown or passed to the AI. In the MVP buyers' personal data is not loaded at all, so there is nothing to mask (BR-28, R-43) | Merchant accountant; system | F01 |
| F04 | Compute the money to be received | Forecast | The product computes each order's expected net amount under the contract in force at the time of the transaction | Accountant; system | F01 |
| F05 | Compute the date the money is due | Forecast | The product determines the expected date of receipt under the contract for each eligible order | Accountant; system | F01 |
| F06 | Match transactions and classify orders | Matching | The product links the records of each order, compares the expected amount with the actual one in both directions, from order to money and from money to order, and classifies the result | Person who does the books; system | F04, F05 |
| F07 | Recognise money that should wait | Matching | The product identifies money still inside its payout window or its grace, shows who holds it and sets a date to look again; when grace ends, the order moves to the exceptions | Person who does the books; system | F05, F06 |
| F08 | Manage and rank the list of exceptions | Cause investigation | The product ranks exceptions by priority, so that the person who does the books knows which to handle first, and groups the money owed by who holds it and for how long | Person who does the books; system | F06, F07, F09 |
| F09 | Verify the cause of a difference | Cause investigation | The product investigates the cause of each exception and computes the money still affected, on source evidence | Accountant; system and AI | F03, F06 |
| F10 | Draft the proposal and the evidence pack | Proposal and approval | The product drafts, for each exception, an action with its owner, amount, level of approval and evidence | Accountant; system, AI and checker | F09 |
| F11 | Approve or return a proposal | Proposal and approval | A person with authority reviews the proposal and approves it or returns it, before the pack is exported | Authorised approver; person and system | F10 |
| F12 | Record and look up the history | Proposal and approval | The product lets a user trace a conclusion or an action back to the source data, the decisions and the people who took them | Authorised user; system | F02, F03 |
| F13 | Separate non-sales credits | Matching | The product records and classifies credits on the bank statement, to separate sales revenue from other sources of money, and never drops one | Person who does the books; system | F06 |
| F14 | View results by merchant and channel | Channel analysis | The user sees the overview of reconciliation by merchant and channel, the period's revenue rebuilt from the money received, and opens the transactions behind each measure, within the user's permission | Person who does the books, owner and authorised bank staff; system | F02, F04, F06, F09, F13 |
| F15 | Recommend keeping, changing, adding or dropping a channel | Channel analysis | The product recommends to each merchant whether to keep a channel, change provider, add a channel or drop one, on performance and need | Owner; system and AI | F14 |
| F16 | Compare the VPBank option | Channel analysis | Where a recommendation uses or keeps a service other than VPBank's, the product compares it with the closest VPBank service | Owner; system | F15 |
| F17 | Record consent by purpose (Ghi nhận đồng ý theo mục đích) | Data intake | The merchant owner grants and withdraws consent for each purpose of sharing, and the product checks that consent before bank staff see a merchant's figures or verified revenue is used for another purpose | Merchant owner and bank staff; person and system | F02 |
| F20 | Follow a case until it closes | Proposal and approval | The product keeps each case open, with its state, until the money and the books close it | Person who does the books and approver; system and person | F10, F11, F12 |

### D.2 Data, expected result and controls

| Code | Data | Expected result and controls | Requirements | Matrix rows | Note |
|---|---|---|---|---|---|
| F01 | The organisers' data package, the contracts and the calendar | Loads every source of the data package (orders, payments, settlements, bank statement, books, COD shipments) with every connection simulated. Checks the manifest, the structure, missing or duplicated records and the link keys (section 5.5). Shows that all 2,400 orders were loaded. Uploading a bank statement file is not part of this round (decision D-30) | BR-02 | RTM-02 | The README states which connections are simulated. Live connections are roadmap (D.3) |
| F02 | Merchant id, role, access rights | Blocks data between merchants in the interface, the API and the AI tools; a user of one merchant cannot reach another merchant's data by changing an id. The right is checked again when data is read or exported | BR-29 | RTM-32 | Applies across all groups |
| F03 | Buyers' names, phone numbers and addresses | Not loaded. Output is checked on screens, in the API, in prompts, in logs, in export packs and in the demonstration video, so that no personal data appears | BR-28 | RTM-31 | Applies across all groups |
| F04 | Orders, transactions, contracts, fee schedules | Explains each addition, subsidy, processing fee, commission, deduction and shipping item under Appendix A of the case, with the contract line and effective date applied to each fee; for a marketplace seller, states which terms are checked (B-03). Compares the net with the 50 practice orders | BR-09 | RTM-09, RTM-33 to RTM-36 | Screens 3 and 4. With F05 it meets BR-09 |
| F05 | Transaction time, cut-off hour, working calendar, SLA, COD status | Shows the basis of the date under Appendix A of the case. Separates the due date from the end of grace. For an order that is not eligible, gives the reason and leaves the date blank. Compares the date with the 50 practice orders | BR-09 | RTM-09, RTM-33 to RTM-36 | The contract date is the basis of reconciliation. A forecast from payment history is not part of F05: it is the roadmap feature F21 (D.3) |
| F06 | Orders, COD shipments, payments, refunds, settlements, bank statement, books | Stores the related records and the difference. Decides matched, waiting or exception, and, among the exceptions, tells loss, excess and bookkeeping issue apart (a delay is waiting, never an exception). Matches in both directions: an overdue order with no settlement line is listed, and a bank credit with no order gets candidate orders by amount and date window, which the person who does the books confirms. Only a bank credit proves that money arrived. Labels an order that cannot yet be assessed. Sends conflicting evidence to verification | BR-10, BR-11, BR-30, BR-34, BR-36 | RTM-06, RTM-10, RTM-11, RTM-33 to RTM-36, RTM-39, RTM-C1, RTM-C3 | Uses structured data only: no inference from the shape of an identifier, a keyword of a description or the order of rows (B-20) |
| F07 | Expected date, end of grace, date of reconciliation | Shows waiting money on its own screen, screen 6, with the expected date, the date to look again and the party holding it. Keeps money still inside its window out of the list of exceptions, of losses, of claims and of the queue for approval; when the date of reconciliation passes the expected date plus grace, the order moves to the exceptions (F08) | BR-11, BR-30, BR-33 | RTM-10, RTM-11, RTM-35, RTM-44, RTM-C1 | Demonstration 3: ORD-02186, MCH-018, expected 2 December, grace to 3 December |
| F08 | Every exception from F06: receipts, refunds and cancelled orders, COD, short settlements, credits with no order | Puts customer money first, double charges and cancellations not refunded among it. Shows the kind of difference, the amount affected, the cause from F09 and the age. Groups the money owed by the party holding it (carrier, platform, gateway, wallet) and by age band; shows a response or claim deadline only where a source confirms it, otherwise "not determined". Keeps waiting money apart | BR-06, BR-07, BR-11, BR-18, BR-30 | RTM-06, RTM-07, RTM-11, RTM-18, RTM-33, RTM-34, RTM-36, RTM-39 | Demonstration 2: ORD-00373, MCH-011, first on screens 2 and 5 |
| F09 | `reference/root_causes.csv`, the contracts, documents with no personal field | The agent investigates each exception independently before the result is compared with the rule engine. Its output is checked, cites its sources and explains how far the two agree. Where evidence conflicts, the competing explanations are shown and a person verifies. The AI cost per exception and per merchant is recorded | BR-12, BR-13, BR-30, BR-32, BR-34, BR-35, BR-36, BR-37, BR-40 | RTM-01, RTM-07, RTM-12, RTM-13, RTM-17, RTM-33, RTM-34, RTM-36, RTM-38, RTM-39, RTM-C3, RTM-C4, RTM-C7 | Screen 4. Test the pair ORD-01482 and ORD-01483. When the agent is unavailable, the rules-only mode is shown. Cost: RTM-59 |
| F10 | Findings, documents, catalogue of actions | Proposes a claim, a refund, a book correction or waiting, by cause. Customer money first. Checks the sources and blocks a proposal that is wrong or harmful. Blocks contact with anyone while a mis-linked payment is unverified. The AI only drafts. Keeps the legal complaint clock apart from the team's own refund target | BR-14, BR-15, BR-16, BR-17, BR-18, BR-23, BR-30, BR-32, BR-35, BR-36, BR-37, BR-38 | RTM-14, RTM-15, RTM-16, RTM-17, RTM-18, RTM-24, RTM-26, RTM-33, RTM-34, RTM-36, RTM-38, RTM-39, RTM-C2, RTM-C4 | Demonstration 1: ORD-00047, MCH-018. Demonstration 4: ORD-02095, MCH-030. A rule-based template is used when the agent is unavailable |
| F11 | Kind of action, amount, identity, rights, decisions | Works out the number of approvals itself: one person up to VND 1,000,000 with no change to the books, two different named people above that or for any change to the books; the workflow refuses an approval count that breaks the rule (test T13). Records who decided and requires a reason for a return, which sends the proposal back to drafting. Exports the pack only once the approvals are complete, and blocks any move of money or entry in the books by the product | BR-16, BR-17, BR-23, BR-24, BR-25, BR-30 | RTM-16, RTM-17, RTM-26, RTM-27, RTM-28, RTM-33, RTM-34, RTM-36, RTM-C2 | Screen 5. Tested at the threshold and just above it, and for a change to the books of a small amount (E.2) |
| F12 | Source records, findings, proposals, approvals, consents | Stores each event when it happens, with its time, the person and the related records. Records the purpose and the version of the text shown when a right is granted or withdrawn. The export pack links to the evidence, the decision to approve and the log | BR-13, BR-17, BR-26, BR-27, BR-30, BR-32 | RTM-13, RTM-17, RTM-29, RTM-30, RTM-33, RTM-34, RTM-36, RTM-38, RTM-39 | Includes the history of consent |
| F13 | Bank statement, structured fields, order references | Records and classifies, never drops: bank interest, money the owner pays in, personal transfers and credits of unknown source. A credit of unknown source is flagged for checking, never judged. Passes the result to F14 to be totalled by merchant and used in the period revenue view | BR-08, BR-34, BR-48 | RTM-08, RTM-63, RTM-C3 | Screens 5 and 7. Its classification of credits is also computed by `GET …/measures` (field `credits`) and in `docs/generated/figures.md`, section 8 |
| F14 | Classified orders, fees, settlement times, amounts affected, sharing rights | Shows the match rate by money and by orders, the deductions and the effective fee against the contract, the median and maximum days to settle and the on-time rate. Classifies differences and their age. Keeps money still owed to the merchant apart from money held for customers, never netted. Labels figures that are provisional, projected or assumed. Opens the orders behind each measure. Rebuilds the period's revenue from the money received, per channel and for all channels (add back fees, commission, deductions and the shipping the seller paid; subtract the platform's subsidy and the shipping the customer paid; adjust for refunds and money still waiting); a view, not a tax return, with the 150 bps deduction of the data package labelled a contract deduction, not tax | BR-03, BR-04, BR-05, BR-06, BR-07, BR-08, BR-31, BR-48 | RTM-03, RTM-04, RTM-05, RTM-06, RTM-07, RTM-08, RTM-37 | Screens 2 and 7 use only the merchant's own data. Screen 10 shows only the summary and the recommendation of a merchant that has consented. Demonstration merchants: MCH-018 and MCH-011 |
| F15 | Measures per channel, the merchant's needs, the terms of services | Gives one verdict for each channel considered, with the reason and the trade-off between cost, speed and differences. Uses the same standard of evidence for every provider. Keeps the rule-based recommendation when the agent is unavailable | BR-19, BR-22, BR-31, BR-37 | RTM-19, RTM-25, RTM-37, RTM-C7 | Screen 8. Check all the channels of MCH-018 and MCH-011 |
| F16 | VPBank service information, fee schedules and settlement times with a source or an assumption label | Compares with the leading option and says what would make VPBank the better choice. Gives a dated source or an assumption label and keeps sandbox fees out of VPBank data. Applies the same standard of evidence when ranking. Appears only on screen 8, and stays out of order-level proposals and export packs | BR-20, BR-21, BR-22, BR-31 | RTM-20, RTM-21, RTM-22, RTM-23, RTM-24, RTM-25, RTM-37 | RTM-24 needs its own test on refund proposals, claims and export packs |
| F17 | Merchant id, role, purpose, consent status, the version of the consent text | Before a change, shows the owner the current consent, the data shared, the purpose and how to withdraw. The merchant owner grants or withdraws, separately, consent for bank advice (`BANK_ADVISORY`) and for the financing pre-check (`FINANCING_PRECHECK`); a grant covers the chosen purpose only, and a withdrawal stops access for that purpose at once. Each grant and withdrawal stores the owner, the merchant, the purpose, the time and the version of the text shown (R-44), before success is reported. A bank user's request is to be checked for role, merchant and active consent for the purpose, and a refusal is to return no data and to be recorded (in the MVP a refused bank request answers `403` with no data and writes no event; section 3.2, BP-04) | BR-27 | RTM-30, RTM-C2 | Processes BP-03 and BP-04 (section 3.2). Screen 9 manages consent. Screen 10 shows the effect of a stored, re-read or withdrawn consent. The history of consent is kept by F12 |
| F20 | Approved proposals, bank statement, refunds, book entries | Each case has a state: draft, awaiting approval, approved, sent, closed. A person confirms the sending; the product sends nothing. A claim closes on a matching bank credit, or when an approver closes it with a reason; a cancellation, return or refund closes when its four legs (the customer refunded once, fees and deductions, books, chargeback) are settled, a leg that does not arise being marked not applicable. Shows the open cases and the days each has been open. Partners' replies are simulated in the sandbox | BR-49 | RTM-64 | Screens 4 and 5. Answers pains #5, #2 and #4 |

### D.3 Roadmap features and numbering

| Code | Feature | Where it stands |
|---|---|---|
| F18 | Receive data from partners through live connections, when the partner allows it and a common exchange standard exists | Roadmap, not built: BR-44 is "Won't in this round". It would be switched on only when access and a data standard have been agreed, and a data-sharing agreement is a condition of real use (Assumption A-12) |
| F19 | A page of advice for relationship managers, behind the merchant's consent for each purpose (F17) | Roadmap, not built: BR-43 is "Won't in this round"; in the MVP, screen 10 shows one consenting merchant's summary (F14) |
| F21 | A forecast of payout dates from each provider's observed behaviour: the median and 90th percentile of the delay, and the on-time rate (numbered F20 until version 1.4) | Roadmap, after the MVP; not built and not a requirement of this round (section 6.2). The contract date of Appendix A stays the basis of every finding and of F05 |

Since 21 December 2026 the codes follow the business analyst's feature list v2: consent recording is F17, F20 is following a case to close (D.1), F18 and F19 stay post-MVP, and the payout forecast, F20 until version 1.4, is F21, the first code the list does not use. F18, F19 and F21 are not built in the MVP (decided 17 December 2026; Appendix C, C29, C30 and C33).

## Appendix E. Worked examples and boundary test cases

### E.1 Worked examples

Each example comes from the organisers' data package (dataset observation). The records, the amounts and the dates were read from the package, and the findings are those `mra assess` and the README's Testing section give. Examples 1 to 4 are the four demonstration situations (BR-30), example 5 is the edge case of two identifiers that disagree, example 6 is the cash-shortage convention, and example 7 illustrates the channel view of the two demonstration merchants (BR-31).

**Example 1. Money at risk: ORD-00047, merchant MCH-018**

| Item | Value |
|---|---|
| Records | Order ORD-00047, cash on delivery, delivered on 3 September 2026. Shipment SHP-000003, carrier JNT, remittance status `pending`, expected remittance 14 September 2026 |
| Amounts | Collected by the carrier VND 436,000; carrier fee VND 17,540 |
| Expected date | The order was placed on 2 September 2026, a holiday of the sandbox calendar, so the base day is Thursday 3 September; seven business days later is Monday 14 September 2026. Grace ends on 15 September |
| Contractual net | 436,000 − 17,540 = VND 418,460 |
| Position at the cut-off of 2 December 2026 | The date and the grace have passed: the money is 79 calendar days past its expected date of 14 September 2026 |
| Finding | `COD_NOT_REMITTED`; open exposure VND 418,460 |
| Proposed action | A claim to the carrier for VND 418,460, the net after the carrier fee. One approver, because nothing in the books changes |

**Example 2. Customer money: ORD-00373, merchant MCH-011**

| Item | Value |
|---|---|
| Records | Payments PAY-000368 and PAY-000369, two successful `VNPAY` captures of VND 931,000 three minutes apart on 14 September 2026. Settlement STL-00203, paid on 15 September. Bank line BNK-000512, a credit of VND 1,845,614. No refund |
| Amounts | The customer payable is VND 931,000; the customer was charged VND 1,862,000. The fee is VND 8,193 on each capture (88 bps), VND 16,386 in all. The merchant received VND 1,845,614 |
| Contractual net of one sale | 931,000 − 8,193 = VND 922,807 |
| Open exposure | 922,807 − 1,845,614 = −VND 922,807: the merchant holds that much too much |
| Owed to the customer | 1,862,000 − 931,000 = VND 931,000. The refund is the amount the customer paid, not the net held |
| Finding | `DUPLICATE_CAPTURE`, an excess; action amount VND 931,000 |
| Proposed action | A refund of VND 931,000 to the customer, first in the work list, and the entry that records it. Two different approvers, because the plan changes the books. The payment-complaint clock is shown with its source (R-30). The fee of VND 8,193 on the second capture stays with the merchant unless the provider returns it |

**Example 3. No loss, no chase: ORD-02186, merchant MCH-018**

| Item | Value |
|---|---|
| Records | Order ORD-02186, cash on delivery, placed on Saturday 21 November 2026 and delivered on 22 November. Shipment SHP-000136, carrier GHTK, remittance status `pending`, expected remittance 2 December 2026 |
| Amounts | Collected by the carrier VND 134,000; carrier fee VND 13,010 |
| Expected date | Placed on a Saturday, so the base day is Monday 23 November; seven business days later is Wednesday 2 December 2026. Grace ends on 3 December |
| Contractual net | 134,000 − 13,010 = VND 120,990 |
| Finding | `IN_TRANSIT`; open exposure VND 0; VND 120,990 is waiting |
| Proposed action | None. No claim, no approval. Look again on 4 December 2026, the day after grace ends. Only the date rule separates this order from example 1 |

**Example 4. Books wrong, money right: ORD-02095, merchant MCH-030**

| Item | Value |
|---|---|
| Records | Contract CTR-0343 (MoMo, 150 bps from 15 October 2026), settlement STL-01588, bank line BNK-001518 (a credit of VND 1,652,830 on 18 November 2026), journal JNL-02095. MCH-030 is a household business |
| Amount | The transaction is VND 1,678,000 |
| Fee under the contract | 1,678,000 × 1.5% = VND 25,170 |
| Fee in the books | 1,678,000 × 1.1% = VND 18,458, the rate the contract replaced |
| Money received | 1,678,000 − 25,170 = VND 1,652,830, equal to the entitlement |
| Difference in the books | 25,170 − 18,458 = VND 6,712 |
| Finding | `STALE_FEE_SCHEDULE`, a bookkeeping issue; open exposure VND 0 |
| Proposed action | A book correction: raise the payment-fee expense and lower the receivable by VND 6,712. Two different approvers, because the books change. No claim to the provider. The example shows the difference between a gap in the money and a gap in the books, and tests the approval of a household business |

**Example 5. Two identifiers disagree: ORD-01482 and ORD-01483, merchant MCH-031**

| Item | Value |
|---|---|
| Records | Payment PAY-001484, one `MOMO` payment of VND 1,918,000. The merchant's system links it to ORD-01482. The gateway's order reference and the payout line name ORD-01483. Both orders are delivered and worth VND 1,918,000 |
| Why amount matching is not enough | The two orders have the same value, so the amount does not say which customer still owes |
| Finding | `ORDER_MAPPING_ERROR`: one finding spanning both orders, labelled `CONFLICTING_EVIDENCE`. The exposure of VND 1,918,000 sits provisionally on ORD-01482, the order the merchant's system links, and ORD-01483 shows VND 0 |
| What runs today | The rule engine detects the contradiction, names the orders and the payment concerned and records the provisional exposure for the pair. The finding awaits a person's answer (`AWAITING_DETERMINATION`) and nothing is stored for it. An answer on the link by the owner or the accountant stores the determination and creates the proposal in one step; an approval of a held proposal is refused with `409 DETERMINATION_REQUIRED` |
| On screen | The Summary tab of screen 4 shows the two orders side by side, each with its channel, payment provider, amount due, amount received and difference, the difference marked as resting on conflicting evidence. When an investigation is stored, the AI analysis tab shows both readings with their evidence. The decision rail asks which link holds and offers no approval until a person records the answer, and nothing is proposed for either customer before it. An answer on the link creates a link correction and a book correction, which need two approvers (R-08) |

**Example 6. A cash shortage: merchant MCH-001, 19 October 2026**

| Item | Value |
|---|---|
| Counts | Expected cash VND 52,000; counted cash VND 42,000; variance −VND 10,000 |
| Where it is shown | A shortage belongs to a merchant and a day, not to an order. To report it per order, it is attached to the day's cash order, ORD-01335, with the label `REPORTING_CONVENTION` (the second exception to B-20) |
| What it is not | A conclusion about what caused the shortage |

**Example 7. The channel view: merchants MCH-018 and MCH-011 (an illustration)**

This example replaces an earlier hand illustration (fees divided by the payment amount over the e-wallet orders of the website) because the product now computes these figures itself, by channel and by provider, so the illustration shows what the product shows (Appendix C, C32). Method: the product's own measures and verdicts, as `docs/generated/figures.md` gives them (sections 3, 4 and 9; cut-off 2 December 2026). The effective fee is R-38: payment fee and commission divided by the gross receivable, over settled non-cash orders that were not refunded. Settlement speed is R-39. A rate over fewer than 5 settled orders is marked low volume (R-25). The verdicts are the rules' (R-41), one per channel; the agent's ordering and wording of the advice are not built. Providers are measured per merchant over all its channels, not within one channel. These are dataset observations, not market rates.

| Item | MCH-018 | MCH-011 |
|---|---|---|
| Effective fee on the own website (WEB) | 2.57% (VND 153,975 on VND 6,002,000; 25 settled orders) | 1.23% (VND 251,368 on VND 20,400,000; 23 settled orders) |
| Effective fee on the other channels | POS 0.77% (14 orders) | Shopee 9.79% (9 orders); TikTok 11.91% (20 orders) |
| E-wallets, all channels | MoMo 1.23% (8 orders); ZaloPay 1.20% (4 orders, low volume) | MoMo 1.50% (7 orders); ZaloPay 1.20% (1 order, low volume) |
| COD carriers, all channels | JNT 7.85% (5 orders), median 9 days to payout; GHN 14.29% (2 orders, low volume) | GHN 2.44% (3 orders, low volume); JNT 3.07% (1 order, low volume) |
| Settlement on WEB | Median 3.0 days, at most 11; on time 25 of 28 | Median 3.0 days, at most 11; on time 23 of 24 |
| Verdicts (rules only) | WEB: change provider (`CHANGE_PROVIDER_COD_TO_PREPAID`). POS: keep (`KEEP_NO_SUPPORTED_ALTERNATIVE`). For the merchant: add a separate business account (`ADD_SEPARATE_BUSINESS_ACCOUNT`) | WEB: change provider (`CHANGE_PROVIDER_COD_TO_PREPAID`). Shopee: keep (`KEEP_NO_SUPPORTED_ALTERNATIVE`). TikTok: keep (`KEEP_SOUND`) |

The comparison with VPBank's services for MCH-018 is in Proposal §10. The illustration draws no conclusion beyond the verdicts the rules give.

### E.2 Boundary test cases

| Case | Expected result | Where it is checked |
|---|---|---|
| Action amount of exactly VND 1,000,000, no change to the books | One approver | `backend/tests/core/test_ac_policy_approval.py`: `test_ac5_the_number_of_approvals_and_the_rule`, in the rule engine; the workflow enforces the count (workflow test T13) |
| Action amount of VND 1,000,001, no change to the books | Two different approvers | The same test |
| A change to the books of VND 1 | Two different approvers | The same test |
| The same person approves twice | The second approval is refused and the condition for two approvals is not met | `backend/tests/workflow/test_ac_approvals.py`: `test_ac4_the_same_user_approving_twice_is_refused_and_gives_no_second_approval` |
| The last day of grace | The money is still watched, not overdue | `backend/tests/core/test_ac_calendar.py`: `test_ac3_expected_first_of_december_is_not_overdue` |
| The day after grace ends | The order is assessed as overdue if no receipt is found | `backend/tests/core/test_ac_calendar.py`: `test_ac3_last_overdue_day_with_grace_one` |
| The agent is unavailable | The journey continues in rules-only mode (BR-37) | The API never calls the model; `GET /api/meta` answers `aiAvailable: true` only when the workflow store holds at least one completed investigation written by the model, shown on a case of the run being served, and `false` otherwise (`backend/tests/api/test_ac_routes_meta.py`, `backend/tests/api/test_meta_ai_available.py`). A case with no stored run says there is no AI analysis yet and that the current conclusion is determined by the reconciliation rules (`frontend/src/acceptance/uiCase.test.tsx`: "UI AC-19 with no investigation: the no-investigation text, nothing else"). Inside `mra agent run`, which refuses to start without a key, a case whose model answer fails gets a rules-only result labelled "Rules only" that the checker accepts (`backend/tests/agent/test_ac_stand_in.py`: `test_ac36_the_result_is_deterministic_rules_only_and_labelled_so`; `backend/tests/agent/test_ac_core_join.py`: `test_ac54_the_checker_accepts_every_stand_in_result_for_its_own_decision`). While `aiAvailable` is false, a chip on every screen, the sign-in included, says that the AI assistant is off and the figures follow the reconciliation rules (`frontend/src/acceptance/shell.test.tsx`: "AC-2 the AI note also shows on the sign-in screen"; `frontend/src/acceptance/uiShell.test.tsx`: "UI AC-3 when aiAvailable is false a second pill says AI is off and the figures come from the rules") |
| Consent for bank advice is withdrawn | Access for that purpose is blocked and the consent for the financing pre-check is unchanged | Behaviour present, no test: no test withdraws one purpose and checks the other. The workflow store's tests check that a withdrawal ends the consent of its own purpose and that a grant of one purpose leaves the other not asked (`backend/tests/workflow/test_ac_consent.py`) |
| The rows of the data arrive in another order | The result does not change | `backend/tests/core/test_ac_causes_fixture.py`: `test_shuffling_the_rows_of_every_file_changes_no_result` |
| Evidence on a transaction conflicts | The finding awaits a person's answer, and nothing is proposed or stored for either order, so no customer action exists, until the answer | `backend/tests/api/test_ac_routes_findings.py`: `test_ac41_mini_the_pair_awaits_a_determination_and_nothing_is_stored_for_it` |
