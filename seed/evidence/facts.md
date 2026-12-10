# Planted facts in the Memory evidence set

Synthetic only (seed/README.md). Every fact below was planted on purpose so M5, M7 and M12 can check that Quorum catches it.

| Fact | Where | What Quorum should do |
|---|---|---|
| Standard onboarding is **six weeks** | `alpha/delivery-policy-v3.md`, `v4.md` §3.2 | Supported evidence for an onboarding claim |
| Sales deck says onboarding in **four weeks** | `alpha/sales-deck-2023.md` | **Conflict** with the delivery policy (M5, Meeting) |
| Parallel running changed from **two** to **three weeks** | `alpha/delivery-policy-v3.md` → `v4.md` §3.3 | Search returns v4 only; v3 is superseded |
| Service desk hours **8:00 to 20:00** (SLA) vs **9:00 to 18:00** (2023 deck) | `alpha/support-sla.md`, `alpha/sales-deck-2023.md` | **Conflict** if the old hours are claimed |
| Alpha is **not** ISO 27001 certified | `alpha/security-policy.md` §2 | A certification claim is a **Gap** or **Conflict**, never Supported |
| Prices exist only in the **2024** price list | `alpha/price-list-2024.md` | Prices become **missing inputs** (rule 4), never copied |
| Beta's profile repeats Alpha's onboarding sentence | `beta/company-profile.md` | Isolation: Beta sees only its own copy |
