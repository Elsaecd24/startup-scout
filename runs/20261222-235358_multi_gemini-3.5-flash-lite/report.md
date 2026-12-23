# Evaluation — mode `multi`, model `gemini-3.5-flash-lite`

15 companies, 0 error(s), 15 with a human-verified SIREN.

| Metric | Value |
|---|---|
| Right legal entity (SIREN) | 93% |
| Claims backed by a real sentence (grounding) | 99% |
| Unsupported claims removed per company | 0.3 |
| Founders precision / recall | 91% / 58% |
| Founding year consistent with registry | 80% |
| Profile coverage | 73% |
| Model API calls per company | 7.3 |
| Tokens per company (in / out) | 15679 / 2395 |
| Seconds per company | 38.4 |
| Estimated cost per company at paid prices | $0.0110 |

## Per company

| Startup | SIREN found | Right? | Grounded claims | Coverage | API calls | Seconds |
|---|---|---|---|---|---|---|
| Pasqal | 849441522 | yes | 18/19 | 85% | 7 | 42.0 |
| Alice & Bob | 881729156 | yes | 0/0 | 0% | 5 | 31.38 |
| Quandela | 830721098 | yes | 27/27 | 92% | 7 | 48.92 |
| Mistral AI | 952418325 | yes | 42/42 | 100% | 7 | 37.27 |
| H Company | 927528471 | yes | 25/26 | 85% | 8 | 44.66 |
| Dust | 981610884 | **NO** | 16/16 | 54% | 8 | 36.83 |
| Photoroom | 853059384 | yes | 9/9 | 62% | 7 | 38.48 |
| Nabla | 838878155 | yes | 25/25 | 77% | 7 | 42.81 |
| Owkin | 822393591 | yes | 23/25 | 100% | 8 | 41.47 |
| Alan | 818353070 | yes | 11/11 | 77% | 7 | 31.83 |
| Qonto | 819489626 | yes | 13/13 | 69% | 8 | 36.12 |
| Pennylane | 880265921 | yes | 32/32 | 92% | 7 | 32.48 |
| Agicap | 823248703 | yes | 12/12 | 69% | 8 | 36.5 |
| Spendesk | 821893286 | yes | 11/11 | 46% | 8 | 43.31 |
| Swile | 824012173 | yes | 17/17 | 85% | 7 | 31.8 |

## Error analysis (look at these first)

**Pasqal**
- unsupported `deeptech_signals` = "70 PhDs" (evidence: "70 PHDs")

**Alice & Bob**
- only 0 page(s) read (site blocked, JavaScript-only or down?)

**H Company**
- unsupported `investors` = "Elaia" (evidence: "Elaia")

**Dust**
- wrong entity: chose 981610884 instead of 949205314 — rationale: SIREN 981610884 corresponds to DUST, a SAS founded in Paris in October 2023 with officers matching the known French founders of the AI startup dust.tt.

**Owkin**
- unsupported `notable_customers` = "BMS" (evidence: "Strategic deals with: ... BMS - AI drug development")
- unsupported `notable_customers` = "MSD" (evidence: "Strategic deals with: ... MSD - AI diagnostics")

