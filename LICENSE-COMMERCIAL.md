# Commercial License & Community Grant (`LICENSE-COMMERCIAL.md`)

**Copyright (c) 2026 Serhii Kupriienko (`dora-roi-xbrlcsv-gate`). All rights reserved.**

This repository operates under an **Open-Core Dual-Contour Model** combining an open-source core (**`Apache-2.0`**, [`LICENSE`](LICENSE)) with a commercial **Common Paper Software License Agreement (Version 1.0)** Cover Page and RegTech Additional Conditions (`$189/mo` Enterprise tier).

---

## 1. Permanently Open-Source Core (`Apache-2.0`)

The following core components remain permanently free and open-source under the **Apache License, Version 2.0** ([`LICENSE`](LICENSE)), including for distribution via **PyPI**, **conda-forge**, and open-source CI pipelines:

- Local CLI commands (`dora-roi-lint validate`, `lei`, `benchmark`, `healthcheck`)
- Stateless 15-table `DoraRoiValidator` (`ITS (EU) 2024/2956` / EBA DPM 4.0)
- `ISO 17442` LEI checksum engine (`validate_lei_checksum`) and `GleifClient` (`httpx2`)
- Optional Rust/PyO3 core (`rust/src/lib.rs`, `dora_roi_core`)

---

## 2. Common Paper Software License Agreement (v1.0) — Cover Page & Commercial Tiers

For all commercial, enterprise, and Control Plane usage outside Section 1, this document serves as the **Cover Page** incorporating by reference the **Common Paper Software License Agreement Standard Terms Version 1.0** (`https://commonpaper.com/standards/software-license-agreement/1.0/`, the *"Standard Terms"*). In the event of any conflict, this Cover Page and the Additional Conditions in Section 3 prevail over the Standard Terms.

### 2.1 Community Seed Grant (`$0/mo`, `< 200` Employees — Free)
Subject to compliance with this Agreement, Licensor grants a **no-cost Community Seed License** for self-hosted internal use of the FastAPI Control Plane (`api.py`) and local `LicenseVault` (`storage.py`) (`DORA_GATE_ENFORCE_LICENSE=0`) exclusively to:
1. Individual developers, open-source maintainers, and non-profit academic researchers; OR
2. Commercial organizations that, together with all corporate affiliates, employ **strictly fewer than 200 employees** (`< 200` total headcount) AND generate **less than $10M USD** in annual gross revenue, provided the deployment is for internal compliance/engineering use only and is **not** resold as a hosted SaaS, MSP, or multi-tenant GRC gateway.

### 2.2 Commercial Enterprise Subscription (`$189.00/mo` per Workspace / Gateway)
A paid commercial subscription (**`$189.00/month` per workspace/gateway**, provisioned via Merchant-of-Record [`/v1/webhooks/mor`](src/dora_roi_xbrlcsv_gate/api.py) with an active `dora_gate_live_...` token supplied in header `X-DORA-Gate-License` when `DORA_GATE_ENFORCE_LICENSE=1`) is **mandatory** where ANY of the following applies:
1. **200+ Employee Threshold:** Customer (including parent, subsidiary, or affiliated entities) has **200 or more employees** (`>= 200`) or **`>= $10M USD`** annual gross revenue.
2. **Regulated NCA Pre-Submission & Paid MCP Governance:** Production use of team-wide FastAPI/Docker `xBRL-CSV` ZIP gating (`POST /v1/validate/zip`), Paid MCP tool execution (`POST /mcp` `tools/call`), or SHA-256 WORM validation ledger reports (`/v1/audit/summary`).
3. **Commercial Multi-Tenant / Managed Hosting:** Offering `dora-roi-xbrlcsv-gate` Control Plane or validation APIs to third parties as a hosted SaaS or embedded GRC service.

### 2.3 General Cap Amount (Limitation of Liability)
To the maximum extent permitted by applicable law, Licensor's total cumulative liability arising out of or relating to this Agreement or the Software shall not exceed the **General Cap Amount**, equal to **100% of the subscription fees actually paid by Customer to Licensor (or its Merchant-of-Record) in the twelve (12) months immediately preceding the event giving rise to liability** (or **$100.00 USD** aggregate for `$0` Community Seed or evaluation use).

### 2.4 Enforcement & Fulfillment
- Unlicensed commercial calls to Pro/Enterprise endpoints under `DORA_GATE_ENFORCE_LICENSE=1` return `HTTP 402 Payment Required`.
- Subscriptions are processed automatically through our **Merchant-of-Record (currently Paddle; `$189/mo`, EU B2B Reverse-Charge VAT & global taxes handled automatically)**, which triggers a signed `HMAC-SHA256` webhook (`/v1/webhooks/mor`) to issue an instant `dora_gate_live_...` license key with zero manual onboarding.
- Supported verification modes include online key validation (`POST /v1/license/verify`) and offline cryptographically signed tokens (`Ed25519` / `JWT`) for air-gapped banking VPCs.
- *Note: Specific Merchant-of-Record or payment fulfillment providers may be updated over time as billing infrastructure evolves.*

---

## 3. Additional Conditions (RegTech Non-Reliance, `"AS IS"` Disclaimer & Exclusion of Regulatory Fines)

1. **Technical Pre-Flight Aid Only (No Legal or Regulatory Guarantee):** `dora-roi-xbrlcsv-gate` is an automated technical linter and pre-flight validation utility. A passing report (`valid: true`) does **not** constitute legal, compliance, or audit advice, nor does it guarantee acceptance of any filing by a National Competent Authority (NCA) or European Supervisory Authority (EBA, EIOPA, ESMA).
2. **Non-Delegable Responsibility under EU DORA (`Regulation (EU) 2022/2554`, Article 28(1)(a)):** Customer acknowledges that under **Article 28(1)(a)** of DORA, the regulated financial entity remains at all times fully and solely responsible for compliance with DORA, `ITS (EU) 2024/2956`, and all regulatory reporting obligations. Licensor is not a filing agent, GRC auditor, or Critical ICT Third-Party Service Provider (CTPP).
3. **Warranty Disclaimer (`"AS IS"`):** THE SOFTWARE AND VALIDATION RULES ARE PROVIDED **`"AS IS"`** AND `"AS AVAILABLE"` WITHOUT WARRANTIES OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING IMPLIED WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR REGULATORY FILING, NON-INFRINGEMENT, OR COMPLETE COVERAGE OF EVOLVING EBA DPM / XBRL FORMULA RULES.
4. **Exclusion of Regulatory Fines & Consequential Damages:** IN NO EVENT SHALL LICENSOR BE LIABLE FOR ANY **ADMINISTRATIVE PENALTIES, SUPERVISORY FINES (INCLUDING UNDER DORA ARTICLE 50 OR NATIONAL IMPLEMENTING LAWS), NCA REJECTIONS OR FILING DELAYS, AUDIT OR REMEDIATION COSTS, LOST PROFITS, LOST REVENUE, OR INDIRECT, INCIDENTAL, SPECIAL, OR CONSEQUENTIAL DAMAGES**, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGES.

---

## 4. Attribution (`CC BY 4.0`)

The Commercial Cover Page framework in Section 2 incorporates the **Common Paper Software License Agreement Standard Terms Version 1.0** by **Common Paper, Inc.** (`https://commonpaper.com`), licensed under **CC BY 4.0** (`https://creativecommons.org/licenses/by/4.0/`). Sections 1, 2.1–2.4, and 3 constitute Licensor's Cover Page selections and Additional Conditions.
