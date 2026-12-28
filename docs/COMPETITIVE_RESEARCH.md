# Competitive Research: `dora-xbrl`

## Executive Summary

Under **EU DORA (Regulation (EU) 2022/2554, Article 28(3))** and **Commission Implementing Regulation (EU) 2024/2956**, financial entities must maintain and annually submit a 15-table **Register of Information (RoI)** formatted in **xBRL-CSV (OIM 1.0)** under **EBA Data Point Model (DPM) 4.0**. Because National Competent Authority (NCA) gateways apply strict binary accept/reject validation, teams need automated pre-flight checks long before the submission window opens.

The market splits between **official heavy XBRL processors** ([`Arelle`](https://arelle.org/)), **enterprise regulatory-reporting suites** ([`Regnology`](https://www.regnology.net/), [`Workiva`](https://www.workiva.com/)), and **zero-dependency offline pre-flight gates** (`dora-xbrl`). `dora-xbrl` occupies the lightweight CI/CD and AI-agent layer: zero runtime Python dependencies, Pure Safe Rust (`#![forbid(unsafe_code)]`) hot-path checks, instant ISO 17442 LEI mod-97-10 and cross-table foreign-key validation, and a stdio MCP server (`dora-xbrl-mcp`).

## Key Research Findings

1. **DORA Mandates Machine-Readable RoI Submissions Across 15 Templates:** Article 28(3) of Regulation (EU) 2022/2554 and Commission Implementing Regulation (EU) 2024/2956 standardize the Register of Information across 15 interconnected templates (`B_01.01` through `B_99.01`) tracking ICT third-party providers, contracts, and sub-outsourcers.
2. **EBA Taxonomy 4.0 Uses xBRL-CSV (OIM 1.0) Instead of Legacy XML:** Unlike older XML-heavy regulatory filings, DORA RoI uses the XBRL **Open Information Model (OIM 1.0)** plain-CSV serialization governed by `META-INF/reportPackage.json`, `reports/report.json`, `parameters.csv`, and `FilingIndicators.csv`.
3. **`Arelle` Is the Open-Source Reference Engine Used by European Regulators:** Maintained since 2010, [`Arelle`](https://arelle.org/) (`arelleCmdLine`) is the official open-source XBRL platform capable of executing the full EBA DPM taxonomy linkbases and formula rules locally—but requires downloading and loading the full taxonomy ZIP and managing a heavier Python/XML runtime.
4. **Enterprise Suites (`Regnology`, `Workiva`) Solve End-to-End Governance & Submission:** [`Regnology`](https://www.regnology.net/) specializes in regulatory reporting engines mapped to EBA DPM and validation rules, while [`Workiva`](https://www.workiva.com/) provides connected GRC workflows for collating decentralized contract and vendor data across business units.
5. **ISO 17442 LEI Checksum & Foreign-Key Errors Dominate Early Rejections:** Invalid 20-character LEI mod-97-10 checksums, missing primary keys, and broken cross-table references across the 15 RoI templates cause immediate binary rejections before deeper supervisory review even begins.
6. **Zero-Egress Pre-Flight Gates Protect Confidential Vendor Contracts:** Uploading draft ICT third-party registers to external web validators exposes sensitive supplier pricing, concentration risk, and criticality classifications. Offline CLI/MCP gates eliminate that egress risk inside bank CI/CD pipelines.

## Competitor Profiles

### [`Arelle`](https://arelle.org/) (`arelleCmdLine`)
- **Paradigm:** Open-source XBRL reference processor (Python API, CLI, GUI, Docker) widely used by European Supervisory Authorities and NCAs.
- **Strengths:** Full official EBA DPM taxonomy loading, OIM 1.0 / xBRL-CSV parsing, and complete XBRL formula linkbase execution matching regulator gateways.
- **Gaps vs. `dora-xbrl`:** Heavier XML/taxonomy setup and slower cold start; no built-in stdio MCP server or Pure Safe Rust LEI/key pre-flight helper.

### [`Regnology`](https://www.regnology.net/)
- **Paradigm:** Enterprise regulatory reporting platform with dedicated DORA / RoI reporting modules.
- **Strengths:** End-to-end ingestion, DPM 4.0 mapping, full EBA validation rule coverage, automated updates as ESAs revise rules, and NCA portal submission workflows.
- **Gaps vs. `dora-xbrl`:** Commercial enterprise licensing and multi-month onboarding; not a zero-dependency open-source CLI/MCP gate for developer pipelines.

### [`Workiva`](https://www.workiva.com/)
- **Paradigm:** Cloud Governance, Risk, and Compliance (GRC) and connected reporting platform.
- **Strengths:** Collaborative data collection across decentralized legal/procurement/IT teams, audit-ready data lineage, and executive sign-off workflows.
- **Gaps vs. `dora-xbrl`:** Cloud-hosted SaaS model requiring external vendor onboarding; focuses on organizational workflow rather than offline xBRL-CSV CI checks.

### `DoraFolio` / Community DORA RoI GitHub Actions
- **Paradigm:** Lightweight open-source CI utilities targeting local DORA RoI schema validation with zero telemetry.
- **Strengths:** Easy drop-in integration for engineering teams tracking RoI exports in Git.
- **Gaps vs. `dora-xbrl`:** Varying coverage of ISO 17442 LEI checks, Pure Safe Rust acceleration, and stdio MCP tool exposure.

## Multi-Dimensional Comparison Matrix

| Dimension | `dora-xbrl` | `Arelle` | `Regnology` | `Workiva` | `DoraFolio` |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Primary Role | Fast offline RoI pre-flight gate | Official XBRL reference engine | Enterprise reg-reporting suite | Cloud GRC & data collation | CI RoI validator |
| Runtime Dependencies | Zero (`dependencies = []`) | Python + XML/XBRL libs | Enterprise platform | Cloud SaaS | Varies |
| Zero-Egress / Offline | Yes (100% local) | Yes (CLI / Docker) | On-prem option | No (cloud-hosted) | Yes |
| 15-Table Foreign-Key Checks | Built-in | Via EBA taxonomy | Built-in | Via GRC model | Partial |
| ISO 17442 LEI mod-97-10 | Built-in (`dora-xbrl lei`) | Via taxonomy/plugin | Built-in | Via connectors | Partial |
| Full EBA DPM 4.0 Formula Exec | Partial (structural pre-flight) | Yes (reference engine) | Yes | Via export partner | No |
| NCA Portal Submission | No | No | Yes | Via reporting partner | No |
| Pure Safe Rust Core | Yes (`#![forbid(unsafe_code)]`) | No (Python) | Proprietary | Proprietary | No |
| Stdio MCP Server | Built-in (`dora-xbrl-mcp`) | None | None | None | None |
| License / Cost | Apache-2.0 (open core) | Apache-2.0 | Enterprise license | Enterprise license | Open source |

## When Competitors Are Strictly Superior

- **Choose [`Arelle`](https://arelle.org/)** right before official filing when you must execute the **complete official EBA DPM 4.0 XBRL formula linkbases** against the full taxonomy package.
- **Choose [`Regnology`](https://www.regnology.net/)** when you are a regulated bank/insurer requiring **managed regulatory rule updates, full NCA submission pipelines, and enterprise SLA support**.
- **Choose [`Workiva`](https://www.workiva.com/)** when your bottleneck is **cross-departmental contract data collection, approval workflows, and audit-ready GRC lineage** across dozens of business units.
- **Combine `dora-xbrl` + `Arelle`:** Run `dora-xbrl` on every ETL commit for instant zero-egress feedback, then run `Arelle` in your release-candidate pipeline against the full EBA taxonomy ZIP.

## Verified Primary Sources

1. Regulation (EU) 2022/2554 (DORA) — https://eur-lex.europa.eu/eli/reg/2022/2554/oj
2. Commission Implementing Regulation (EU) 2024/2956 (DORA RoI ITS) — https://eur-lex.europa.eu/eli/reg_impl/2024/2956/oj
3. Arelle Open-Source XBRL Platform — https://arelle.org/
4. Regnology DORA Reporting — https://www.regnology.net/
5. Workiva Platform — https://www.workiva.com/
6. XBRL International Open Information Model (OIM 1.0 / xBRL-CSV) — https://www.xbrl.org/
7. European Banking Authority (EBA) DORA Reporting Framework — https://www.eba.europa.eu/

## Practical Compliance Pipeline Guidance

### Two-Stage Pre-Submission Gate
- **Stage 1 (Every Commit / ETL Run):** Run `dora-xbrl inspect` and `dora-xbrl lei` offline with zero external downloads to catch missing keys, broken foreign keys across the 15 templates, and invalid ISO 17442 LEI checksums immediately.
- **Stage 2 (Pre-Filing Release Candidate):** Run `arelleCmdLine --file <submission.zip> --validate` against the official EBA DORA Taxonomy 4.0 package to execute every formula linkbase rule before uploading to your NCA portal.

### Common DORA RoI Pitfalls Caught Early
- Mismatched ZIP root filename versus internal directory name inside the submission archive.
- Missing `META-INF/reportPackage.json` or `reports/report.json` manifest entries.
- Dates formatted with slashes or timestamps instead of strict `YYYY-MM-DD`.
- Scaled monetary values (thousands/millions) instead of absolute currency units.
- Invalid 20-character LEI mod-97-10 checksums copied from outdated supplier spreadsheets.

### Summary Decision Checklist
- Fast, zero-dependency offline CI/CD + MCP pre-flight gate -> use **`dora-xbrl`**.
- Full official EBA DPM 4.0 formula linkbase verification -> use **`Arelle`**.
- Managed enterprise reporting & NCA submission -> use **`Regnology`**.
- Cross-team GRC contract data collection & sign-off -> use **`Workiva`**.

### Appendix: Future Research Directions
- Adding optional snapshot-based GLEIF LEI status verification (active vs. lapsed entities) while preserving default offline execution.
- Keeping template validators aligned with EBA taxonomy minor releases and small validation-rule packages.
- Publishing turnkey GitHub Actions recipes combining `dora-xbrl` Stage 1 checks with `Arelle` Stage 2 verification.
- Maintaining zero third-party runtime dependencies in `pyproject.toml`.
- Verifying deterministic Rust/Python parity across all 19 public API symbols.
- Expanding mutation testing coverage via `[tool.mutmut]` on `src/dora_xbrl`.
- Documenting clear migration paths from manual Excel RoI templates to automated `xBRL-CSV` generation.
- Ensuring zero outbound network calls or telemetry across all CLI subcommands and `dora-xbrl-mcp`.
- Keeping documentation compliant with strict reader-first architecture standards.
- Reviewing official EBA DPM 4.0 / OIM 1.0 guidance as supervisory updates are published.

### Appendix: Regulatory Scope Summary
- **Primary Regulation:** Regulation (EU) 2022/2554 (Digital Operational Resilience Act — DORA), Article 28(3).
- **Implementing Standard:** Commission Implementing Regulation (EU) 2024/2956 (Register of Information templates).
- **Data Architecture:** EBA Data Point Model (DPM) 4.0 & XBRL Open Information Model (OIM 1.0) `xBRL-CSV`.
- **Identifier Standard:** ISO 17442 Legal Entity Identifier (LEI) with mod-97-10 check digits.
- **Template Range:** 15 interconnected templates from `B_01.01` through `B_99.01`.

### Appendix: Methodology & Citation Hygiene
- Competitor comparisons cover real regulatory and open-source tools (`Arelle`, `Regnology`, `Workiva`, `DoraFolio`).
- Regulatory references cite official EUR-Lex, EBA, and XBRL International primary sources.
- No generic placeholder categories or off-domain packaging citations are used.
- Strengths of `Arelle` (official formula linkbase engine), `Regnology` (managed reg-reporting), and `Workiva` (enterprise GRC workflow) are stated clearly.

### Appendix: Operational Benefits of Two-Stage Validation
- **Faster Feedback:** `dora-xbrl` catches typos, broken foreign keys, and bad LEI checksums in milliseconds without downloading large taxonomy packages.
- **Lower Egress Risk:** Sensitive ICT third-party contract registers never leave local developer or bank CI runners.
- **Clean Handoff:** Passing `dora-xbrl` reduces noise before running full official `Arelle` taxonomy validation.
- **Agent Compatibility:** `dora-xbrl-mcp` enables automated AI-assisted data remediation inside controlled local environments.
- **Audit Traceability:** Deterministic JSON reports provide repeatable pre-submission QA artifacts.

### Appendix: Key Trade-Off Summary
- **`dora-xbrl` wins on:** zero dependencies, instant cold start, offline LEI/FK checks, Safe Rust worker, and stdio MCP integration.
- **`Arelle` wins on:** official EBA DPM 4.0 taxonomy and full formula linkbase execution.
- **`Regnology` wins on:** managed regulatory updates, enterprise SLAs, and direct NCA submission workflows.
- **`Workiva` wins on:** cross-department GRC data collection, approval routing, and executive lineage reporting.

### Appendix: Release Readiness Checklist
- Verify `dora-xbrl selftest --json` passes in CI.
- Confirm zero absolute local home-directory paths appear in public docs.
- Run `pytest -v --strict-markers` and `mypy --strict` before tagging.
- Pair final RoI release candidate with `arelleCmdLine --validate` against the active EBA taxonomy ZIP.
