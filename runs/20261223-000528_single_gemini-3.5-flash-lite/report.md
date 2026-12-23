# Evaluation — mode `single`, model `gemini-3.5-flash-lite`

15 companies, 0 error(s), 15 with a human-verified SIREN.

| Metric | Value |
|---|---|
| Right legal entity (SIREN) | 87% |
| Claims backed by a real sentence (grounding) | 81% |
| Unsupported claims removed per company | 2.4 |
| Founders precision / recall | 75% / 12% |
| Founding year consistent with registry | 100% |
| Profile coverage | 57% |
| Model API calls per company | 5.5 |
| Tokens per company (in / out) | 14150 / 1907 |
| Seconds per company | 25.3 |
| Estimated cost per company at paid prices | $0.0090 |

## Per company

| Startup | SIREN found | Right? | Grounded claims | Coverage | API calls | Seconds |
|---|---|---|---|---|---|---|
| Pasqal | 849441522 | yes | 11/14 | 54% | 4 | 20.8 |
| Alice & Bob | 881729156 | yes | 0/4 | 0% | 10 | 46.17 |
| Quandela | 830721098 | yes | 19/22 | 85% | 5 | 22.7 |
| Mistral AI | 952418325 | yes | 12/14 | 54% | 4 | 18.55 |
| H Company | 927528471 | yes | 21/22 | 92% | 7 | 32.73 |
| Dust | 981610884 | **NO** | 8/9 | 46% | 5 | 22.25 |
| Photoroom | 853059384 | yes | 9/14 | 54% | 4 | 18.44 |
| Nabla | 838878155 | yes | 12/13 | 77% | 7 | 31.84 |
| Owkin | 822393591 | yes | 12/15 | 77% | 4 | 20.27 |
| Alan | 908311103 | **NO** | 6/9 | 46% | 8 | 34.17 |
| Qonto | 819489626 | yes | 9/10 | 62% | 5 | 23.06 |
| Pennylane | 880265921 | yes | 7/7 | 54% | 6 | 28.56 |
| Agicap | 823248703 | yes | 8/11 | 46% | 5 | 23.12 |
| Spendesk | 821893286 | yes | 10/12 | 54% | 4 | 18.66 |
| Swile | 824012173 | yes | 10/14 | 54% | 4 | 17.5 |

## Error analysis (look at these first)

**Pasqal**
- unsupported `headquarters` = "Palaiseau" (evidence: "PALAISEAU 91120")
- unsupported `team_size` = "200-249" (evidence: "headcount 200-249")
- unsupported `deeptech_signals` = "70+ PhDs" (evidence: "70 PHDS")
- only 1 page(s) read (site blocked, JavaScript-only or down?)

**Alice & Bob**
- unsupported `founders` = "Theau Peronnin" (evidence: "Theau Peronnin (Président de SAS)")
- unsupported `founding_year` = "2020" (evidence: "created 2020-01-21")
- unsupported `headquarters` = "Paris" (evidence: "PARIS 75015")
- unsupported `team_size` = "100-199" (evidence: "headcount 100-199")
- only 0 page(s) read (site blocked, JavaScript-only or down?)

**Quandela**
- unsupported `founders` = "Niccolo Somaschi" (evidence: "Niccolo Somaschi (Président de SAS)")
- unsupported `founders` = "Valerian Jean Giesz" (evidence: "Valerian Jean Giesz (Directeur Général)")
- unsupported `team_size` = "100-199" (evidence: "headcount 100-199")
- only 1 page(s) read (site blocked, JavaScript-only or down?)

**Mistral AI**
- unsupported `headquarters` = "Paris" (evidence: "PARIS 75001")
- unsupported `team_size` = "100-199" (evidence: "headcount 100-199")
- only 1 page(s) read (site blocked, JavaScript-only or down?)

**H Company**
- unsupported `investors` = "Elaia" (evidence: "Elaia")

**Dust**
- wrong entity: chose 981610884 instead of 949205314 — rationale: SIREN 981610884 belongs to DUST SAS registered in Paris in October 2023, matching the officers and exact company branding.
- unsupported `headquarters` = "Paris" (evidence: "PARIS 75011")
- only 1 page(s) read (site blocked, JavaScript-only or down?)

**Photoroom**
- unsupported `founders` = "Matthieu Rouif" (evidence: "Matthieu Rouif (Président de SAS)")
- unsupported `founders` = "Eliot Andres" (evidence: "Eliot Andres (Directeur Général)")
- unsupported `founding_year` = "2019" (evidence: "created 2019-07-25")
- unsupported `headquarters` = "Paris" (evidence: "PARIS 75001")
- unsupported `team_size` = "50-99" (evidence: "headcount 50-99")
- only 1 page(s) read (site blocked, JavaScript-only or down?)

**Nabla**
- unsupported `team_size` = "20-49" (evidence: "headcount 20-49")

**Owkin**
- unsupported `investors` = "NVIDIA" (evidence: "Owkin advances frontier model development for biological artificial super intelligence accelerated by NVIDIA")
- unsupported `investors` = "AWS" (evidence: "TechBio unicorn Owkin teams up with AWS to advance generative AI for precision medicine")
- unsupported `team_size` = "250-499" (evidence: "headcount 250-499")
- only 1 page(s) read (site blocked, JavaScript-only or down?)

**Alan**
- wrong entity: chose 908311103 instead of 818353070 — rationale: ALAN INSURANCE (SIREN 908311103) is the licensed insurance entity for Alan, listing key leaders Jean-Charles Samuelian and Charles Gorintin as officers and board members.
- unsupported `founders` = "Jean-Charles Samuelian" (evidence: "Jean-Charles Samuelian")
- unsupported `founders` = "Charles Gorintin" (evidence: "Charles Gorintin")
- unsupported `headquarters` = "Paris" (evidence: "Paris")

**Qonto**
- unsupported `team_size` = "500-999" (evidence: "headcount 500-999")

**Pennylane**
- only 1 page(s) read (site blocked, JavaScript-only or down?)

**Agicap**
- unsupported `founding_year` = "2016" (evidence: "created 2016-10-13")
- unsupported `headquarters` = "Lyon" (evidence: "LYON 69009")
- unsupported `team_size` = "250-499" (evidence: "headcount 250-499")
- only 1 page(s) read (site blocked, JavaScript-only or down?)

**Spendesk**
- unsupported `headquarters` = "Paris" (evidence: "PARIS 75008")
- unsupported `team_size` = "200-249" (evidence: "headcount 200-249")
- only 1 page(s) read (site blocked, JavaScript-only or down?)

**Swile**
- unsupported `founders` = "Loic Paul Hubert Soubeyrand" (evidence: "Loic Paul Hubert Soubeyrand (Président de SAS)")
- unsupported `founding_year` = "2016" (evidence: "created 2016-11-24")
- unsupported `headquarters` = "Montpellier" (evidence: "MONTPELLIER 34000")
- unsupported `team_size` = "500-999" (evidence: "headcount 500-999")
- only 1 page(s) read (site blocked, JavaScript-only or down?)

