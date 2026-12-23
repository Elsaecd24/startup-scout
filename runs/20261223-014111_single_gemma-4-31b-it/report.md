# Evaluation — mode `single`, model `gemma-4-31b-it`

15 companies, 1 error(s), 15 with a human-verified SIREN.

| Metric | Value |
|---|---|
| Right legal entity (SIREN) | 93% |
| Claims backed by a real sentence (grounding) | 92% |
| Unsupported claims removed per company | 1.2 |
| Founders precision / recall | 92% / 66% |
| Founding year consistent with registry | 92% |
| Profile coverage | 73% |
| Model API calls per company | 13.3 |
| Tokens per company (in / out) | 48497 / 4487 |
| Seconds per company | 517.8 |
| Estimated cost per company at paid prices | n/a |

## Per company

| Startup | SIREN found | Right? | Grounded claims | Coverage | API calls | Seconds |
|---|---|---|---|---|---|---|
| Pasqal | 849441522 | yes | 17/18 | 92% | 8 | 281.78 |
| Alice & Bob | 881729156 | yes | 0/4 | 0% | 11 | 313.48 |
| Quandela | 830721098 | yes | 22/22 | 100% | 12 | 421.03 |
| Mistral AI | 952418325 | yes | 21/21 | 92% | 7 | 283.23 |
| H Company | 927528471 | yes | 10/11 | 69% | 13 | 532.38 |
| Dust | 949205314 | yes | 11/16 | 62% | 17 | 645.11 |
| Photoroom | 853059384 | yes | 13/14 | 77% | 25 | 526.53 |
| Nabla | 838878155 | yes | 19/20 | 85% | 9 | 448.83 |
| Owkin | 822393591 | yes | 20/23 | 85% | 11 | 566.47 |
| Alan | 818353070 | yes | 18/18 | 100% | 31 | 815.0 |
| Qonto | 819489626 | yes | 10/11 | 69% | 12 | 420.25 |
| Pennylane | 880265921 | yes | 17/17 | 85% | 7 | 305.36 |
| Agicap | 823248703 | yes | 16/16 | 100% | 13 | 634.67 |
| Spendesk | - | **NO** | 0/0 | 0% | 16 | 962.45 |
| Swile | 824012173 | yes | 17/18 | 85% | 8 | 610.17 |

## Error analysis (look at these first)

**Pasqal**
- unsupported `deeptech_signals` = "70 PhDs" (evidence: "70 PHDs")

**Alice & Bob**
- unsupported `founders` = "Theau Peronnin" (evidence: "SIREN 881729156 | ALICE & BOB (legal name: ALICE & BOB) | created 2020-01-21 | active | PARIS 75015 | activity 62.02A | ")
- unsupported `founding_year` = "2020" (evidence: "SIREN 881729156 | ALICE & BOB (legal name: ALICE & BOB) | created 2020-01-21")
- unsupported `headquarters` = "Paris" (evidence: "SIREN 881729156 | ALICE & BOB (legal name: ALICE & BOB) | created 2020-01-21 | active | PARIS 75015")
- unsupported `team_size` = "100-199" (evidence: "SIREN 881729156 | ALICE & BOB (legal name: ALICE & BOB) | created 2020-01-21 | active | PARIS 75015 | activity 62.02A | ")
- only 0 page(s) read (site blocked, JavaScript-only or down?)

**H Company**
- unsupported `team_size` = "20-49" (evidence: "headcount 20-49")

**Dust**
- unsupported `headquarters` = "Paris" (evidence: "Dust and Artefact partner to bring governed AI agents into daily work. Paris, November 3rd 2026")
- unsupported `notable_customers` = "Kyriba" (evidence: "https://dust.tt/customers/kyriba-accelerating-innovation-with-dust (Case study)")
- unsupported `notable_customers` = "Persona" (evidence: "https://dust.tt/customers/how-persona-hit-80-ai-agent-adoption-with-dust (Case study)")
- unsupported `notable_customers` = "Watershed" (evidence: "https://dust.tt/customers/how-watershed-got-90-of-its-team-to-leverage-dust-agents (Case study)")
- unsupported `team_size` = "20-49" (evidence: "SIREN 949205314 | PERMUTATION LABS (legal name: PERMUTATION LABS) | created 2023-02-17 | active | PARIS 75004 | activity")

**Photoroom**
- unsupported `team_size` = "50-99" (evidence: "headcount 50-99")

**Nabla**
- unsupported `team_size` = "20-49" (evidence: "headcount 20-49")

**Owkin**
- unsupported `notable_customers` = "BMS" (evidence: "Strategic deals with: BMS - AI drug development")
- unsupported `notable_customers` = "MSD" (evidence: "Strategic deals with: MSD - AI diagnostics")
- unsupported `team_size` = "250-499" (evidence: "SIREN 822393591 | OWKIN FRANCE (legal name: OWKIN FRANCE) | created 2016-08-03 | active | PARIS 75009 | activity 62.01Z ")

**Qonto**
- unsupported `team_size` = "500-999" (evidence: "headcount 500-999")

**Spendesk**
- crashed: `GoogleRateLimitError: Error calling model 'gemma-4-31b-it' (RESOURCE_EXHAUSTED): 429 RESOURCE_EXHAUSTED. {'error': {'code': 429, 'message': 'You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://aistudio.google.com/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_input_token_count, limit: 16000, model: gemma-4-31b, description: Generate content input tokens per minute limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.\nPlease retry in 30.769705986s.', 'status': 'RESOURCE_EXHAUSTED', 'details': [{'@type': 'type.googleapis.com/google.rpc.Help', 'links': [{'description': 'Learn more about Gemini API quotas', 'url': 'https://aistudio.google.com/docs/rate-limits'}]}, {'@type': 'type.googleapis.com/google.rpc.QuotaFailure', 'violations': [{'description': 'Generate content input tokens per minute limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.', 'quotaMetric': 'generativelanguage.googleapis.com/generate_content_free_tier_input_token_count', 'quotaId': 'GenerateContentInputTokensPerModelPerMinute-FreeTier', 'quotaDimensions': {'location': 'global', 'model': 'gemma-4-31b'}, 'quotaValue': '16000'}]}, {'@type': 'type.googleapis.com/google.rpc.RetryInfo', 'retryDelay': '30s'}]}}`
- wrong entity: chose None instead of 821893286 — rationale: 
- only 0 page(s) read (site blocked, JavaScript-only or down?)

**Swile**
- unsupported `team_size` = "500-999" (evidence: "headcount 500-999")

