# Comparison of evaluation runs

| Mode | Model | Companies | Right entity | Grounding | Unsupported/company | Coverage | API calls | Tokens in/out | Seconds | Est. $/company |
|---|---|---|---|---|---|---|---|---|---|---|
| multi | gemini-3.5-flash-lite | 15 | 93% | 99% | 0.3 | 73% | 7.3 | 15679/2395 | 38.4 | 0.0110 |
| single | gemini-3.5-flash-lite | 15 | 87% | 81% | 2.4 | 57% | 5.5 | 14150/1907 | 25.3 | 0.0090 |
| multi | gemma-4-31b-it | 15 | 87% | 97% | 0.5 | 66% | 10.7 | 15765/3309 | 317.1 | n/a |
| single | gemma-4-31b-it | 15 | 93% | 92% | 1.2 | 73% | 13.3 | 48497/4487 | 517.8 | n/a |
