# Evaluation — mode `multi`, model `gemma-4-31b-it`

15 companies, 1 error(s), 15 with a human-verified SIREN.

| Metric | Value |
|---|---|
| Right legal entity (SIREN) | 87% |
| Claims backed by a real sentence (grounding) | 97% |
| Unsupported claims removed per company | 0.5 |
| Founders precision / recall | 100% / 52% |
| Founding year consistent with registry | 89% |
| Profile coverage | 66% |
| Model API calls per company | 10.7 |
| Tokens per company (in / out) | 15765 / 3309 |
| Seconds per company | 317.1 |
| Estimated cost per company at paid prices | n/a |

## Per company

| Startup | SIREN found | Right? | Grounded claims | Coverage | API calls | Seconds |
|---|---|---|---|---|---|---|
| Pasqal | 849441522 | yes | 19/20 | 85% | 19 | 525.58 |
| Alice & Bob | 881729156 | yes | 0/0 | 0% | 5 | 232.61 |
| Quandela | 830721098 | yes | 24/25 | 92% | 11 | 261.17 |
| Mistral AI | - | **NO** | 0/0 | 0% | 12 | 362.55 |
| H Company | 927528471 | yes | 20/23 | 77% | 13 | 428.89 |
| Dust | 981610884 | **NO** | 28/28 | 54% | 14 | 543.09 |
| Photoroom | 853059384 | yes | 10/10 | 62% | 11 | 244.23 |
| Nabla | 838878155 | yes | 25/25 | 77% | 13 | 303.94 |
| Owkin | 822393591 | yes | 25/28 | 92% | 11 | 310.08 |
| Alan | 818353070 | yes | 15/15 | 85% | 8 | 293.36 |
| Qonto | 819489626 | yes | 8/8 | 54% | 10 | 323.17 |
| Pennylane | 880265921 | yes | 31/31 | 85% | 10 | 268.08 |
| Agicap | 823248703 | yes | 18/18 | 92% | 7 | 199.17 |
| Spendesk | 821893286 | yes | 13/13 | 46% | 9 | 293.06 |
| Swile | 824012173 | yes | 18/18 | 85% | 7 | 167.44 |

## Error analysis (look at these first)

**Pasqal**
- unsupported `deeptech_signals` = "70 PhDs" (evidence: "70 PHDs")

**Alice & Bob**
- only 0 page(s) read (site blocked, JavaScript-only or down?)

**Quandela**
- unsupported `investors` = "574 Invest" (evidence: "The round brings in new investors ALC Capital, Firgun Ventures, Equans, що-investors ALC Capital, Firgun Ventures, Equan")

**Mistral AI**
- crashed: `GoogleRateLimitError: Error calling model 'gemma-4-31b-it' (RESOURCE_EXHAUSTED): 429 RESOURCE_EXHAUSTED. {'error': {'code': 429, 'message': 'You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://aistudio.google.com/docs/rate-limits. To monitor your current usage, head to: https://aistudio.google.com/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_input_token_count, limit: 16000, model: gemma-4-31b, description: Generate content input tokens per minute limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.\nPlease retry in 32.834234238s.', 'status': 'RESOURCE_EXHAUSTED', 'details': [{'@type': 'type.googleapis.com/google.rpc.Help', 'links': [{'description': 'Learn more about Gemini API quotas', 'url': 'https://aistudio.google.com/docs/rate-limits'}]}, {'@type': 'type.googleapis.com/google.rpc.QuotaFailure', 'violations': [{'description': 'Generate content input tokens per minute limit exceeded on Free Tier. See https://aistudio.google.com/docs/rate-limits.', 'quotaMetric': 'generativelanguage.googleapis.com/generate_content_free_tier_input_token_count', 'quotaId': 'GenerateContentInputTokensPerModelPerMinute-FreeTier', 'quotaDimensions': {'model': 'gemma-4-31b', 'location': 'global'}, 'quotaValue': '16000'}]}, {'@type': 'type.googleapis.com/google.rpc.RetryInfo', 'retryDelay': '32s'}]}}`
- wrong entity: chose None instead of 952418325 — rationale: 

**H Company**
- unsupported `investors` = "Elaia" (evidence: "Backed by Elaia")
- unsupported `investors` = "Hillspire, LLC" (evidence: "Backed by Hillspire, LLC")
- unsupported `investors` = "Groupe Iliad" (evidence: "Backed by Groupe Iliad")

**Dust**
- wrong entity: chose 981610884 instead of 949205314 — rationale: The company DUST (SIREN 981610884) is a SAS based in Paris, created in 2023, which aligns with the typical profile and timing of an AI startup.

**Owkin**
- unsupported `notable_customers` = "BMS" (evidence: "Strategic deals with:
BMS
- AI drug development")
- unsupported `notable_customers` = "MSD" (evidence: "Strategic deals with:
MSD
- AI diagnostics")
- unsupported `notable_customers` = "Boehringer Ingelheim" (evidence: "https://www.owkin.com/news
Owkin to License K Pro AI Scientist and Multimodal Oncology and Immunology Data to Boehringer")

