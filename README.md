# Startup Scout

**Multi-agent research assistant that turns a French startup's name and website into a sourced,
verified investor profile — and measures whether multi-agent orchestration is actually worth it.**

Built with LangGraph, Gemini and Gemma 4 (open weights), the official French company registry (API Recherche
d'entreprises), an MCP server and a Streamlit demo.

<!-- Add a screenshot or GIF of the Streamlit demo here: ![demo](docs/demo.gif) -->

## The problem

Investors scouting startups need profiles they can trust. LLM research agents are fast, but they
(1) invent facts, (2) confuse the brand with the wrong legal entity (holding, homonym, closed company)
and (3) their cost and latency are rarely measured. Startup Scout addresses the three explicitly:

| Problem | What the system does |
|---|---|
| Invented facts | Every extracted fact must carry the **exact sentence** it comes from. A deterministic verifier checks that sentence against the page text and **removes** unsupported claims before the memo is written. |
| Wrong legal entity | A registry agent resolves the brand to a **SIREN** using the official registry. SIREN numbers found in the site's legal notice are extracted by regex and validated with the **Luhn checksum**, then cross-checked (creation date, officers, city, company status). |
| Unknown cost / quality | An evaluation harness compares strategies and models on the same snapshot of the web: entity accuracy, grounding rate, founders precision/recall, coverage, API calls, tokens, latency, estimated cost. |

## Architecture

```mermaid
flowchart TD
    S([name + website]) --> W
    W["web_researcher<br/>LLM chooses which pages to read<br/>+ legal-notice safety net, SIREN regex, GitHub"]
    W --> R["entity_resolver<br/>ReAct agent with registry tools"]
    W --> X["profile_extractor<br/>structured output: facts + verbatim evidence"]
    R --> V["verifier — no LLM<br/>evidence grounding + registry cross-checks"]
    X --> V
    V --> M["memo_writer<br/>French investment memo with numbered sources"]
```

`entity_resolver` and `profile_extractor` run **in parallel** (LangGraph fan-out / fan-in).
The baseline (`--mode single`) is one generalist ReAct agent with all the tools, followed by the
same verifier and memo writer, so both strategies are compared on equal terms.

### Design choices

- **Deterministic where possible, LLM where judgment is needed.** Regexes, the registry and the
  verifier are code; the LLM decides which pages matter, which entity is right, what the facts are,
  and writes the memo. Cheaper, faster and easier to test.
- **Grounding over trust.** Small models are allowed to be imperfect because nothing reaches the
  memo without evidence found on a page that was actually read.
- **Budgets everywhere.** Max pages, max agent turns, max characters sent to the model: an agent
  cannot loop or explode the context.
- **Free-tier engineering.** One rate limiter per provider shared by parallel agents, a SQLite cache
  of model answers (re-runs are free), exponential back-off on 429s, clear errors on daily quotas.
- **Reproducible evaluation.** Every HTTP response is cached, so strategies and models are compared
  on the same snapshot of the web.
- **Model-agnostic.** Gemini Flash-Lite, Gemma 4 (open weights), any Gemini API model, Mistral (optional, paid API),
  or an offline rule-based `fake` model for tests and CI.
- **Responsible collection.** robots.txt respected, identified user agent, polite delays, public
  sources only (company website, official registry, GitHub API).

## Evaluation

The evaluation set is `data/startups.csv` (30 French startups, deeptech-heavy). Labels
(`data/labels.csv`: the true SIREN, the founders) are verified by hand with `scout label`.

**Labeling rules** (applied to every startup):
- **SIREN** = the operating company named in the website's legal notice, not a holding
  (e.g. Pasqal: `PASQAL` SAS, not `PASQAL HOLDING`).
- **Founders** = the people the company itself presents as founders (website or its own press releases),
  not people only credited by third-party press. The registry lists current officers, not founders.

| Metric | Needs labels? | Meaning |
|---|---|---|
| Right legal entity | yes | predicted SIREN = human-verified SIREN |
| Grounding rate | no | share of claims whose evidence sentence is really on the website |
| Unsupported claims / company | no | claims removed by the verifier: not traceable to the cited website (invented, misquoted, or taken from another source) |
| Founders precision / recall | yes | founders found vs. labeled founders |
| Founding year consistent | no | website year within ±1 of the registry creation date |
| Coverage | no | share of profile fields filled with a verified fact |
| API calls, tokens, seconds, est. $ | no | cost and latency per company |

### Results

15 French startups (Pasqal → Swile), 4 configurations, same snapshot of the web (HTTP cache), free tiers.

| Mode | Model | Right entity | Grounding | Removed claims / company | Founders P / R | Coverage | Model calls (+ retries) | Tokens in / out | Seconds | Est. $ / company |
|---|---|---|---|---|---|---|---|---|---|---|
| multi | gemini-3.5-flash-lite | 93% | **99%** | **0.3** | 91% / 58% | 73% | 7.2 (+0.1) | 15.7k / 2.4k | 38 | 0.011 |
| single | gemini-3.5-flash-lite | 87% | 81% | 2.4 | 75% / 12% | 57% | 5.5 (+0) | 14.2k / 1.9k | 25 | 0.009 |
| multi | gemma-4-31b-it | 87%\* | 97% | 0.5 | 100% / 52% | 66%\* | 7.2 (+3.5) | 15.8k / 3.3k | 317 | free tier |
| single | gemma-4-31b-it | 93%\* | 92% | 1.2 | 92% / 66% | 73%\* | 8.7 (+4.7) | 48.5k / 4.5k | 518 | free tier |

\* One company failed in each Gemma run after hitting the free-tier limit of 16k input tokens per minute (the company
Mistral AI in multi, Spendesk in single); it counts as a miss. On the **13 companies completed by all four runs**:

| Mode | Model | Right entity | Grounding | Coverage |
|---|---|---|---|---|
| multi | gemini-3.5-flash-lite | 92% | 98% | 73% |
| single | gemini-3.5-flash-lite | 85% | 80% | 57% |
| multi | gemma-4-31b-it | 92% | 97% | 72% |
| single | gemma-4-31b-it | **100%** | 91% | **78%** |

Estimated cost = paid list price, for scale; every run used free tiers. n = 15: one company moves a percentage by
about 7 points, so small gaps are not significant.

**What I learned**

1. **Predefined steps make quality stable across models; a free-form agent depends on the model.** The multi-agent
   pipeline, whose sequence of steps is defined in code, gave almost the same results with both models (92% right entity, 97–98% grounding, 72–73% coverage,
   7.2 model calls per company). The single agent swung widely: Flash-Lite stopped after a median of **1 page** per
   site (57% coverage), while Gemma read 3–5 pages on most sites and became the best configuration on the 13 common companies
   (100% right entity, 78% coverage), but used 3× more input tokens and had lower grounding (91%). Structure buys a
   predictable floor and cost; autonomy can reach a higher ceiling with a diligent model, at a higher, less predictable cost.
2. **Entity resolution: the legal notice is decisive, and parallelism has a price.** When a SIREN was found in the
   site's legal notice (regex + Luhn check), the agent chose the right entity **27 times out of 27** completed runs.
   Without it, Dust (legal name *Permutation Labs*) was the hard case: 3 of 4 runs picked a homonym "DUST", a 2-person
   film-production company, once justifying it with "officers matching the founders", which was false. Only the
   single Gemma agent solved it, **by searching the registry for a founder's name**. In the multi-agent pipeline the
   resolver runs in parallel with the extractor, so it never sees the founders' names. Flash-Lite also reported "high"
   confidence on all 3 of its wrong entities. Next step: when no SIREN is found, search by founder name after extraction,
   and reject candidates whose activity code or headcount do not fit.
3. **Most removed claims were misattributed, not invented.** In single mode, 29 of the 36 claims removed for Flash-Lite
   (11 of 18 for Gemma) were registry facts reported as website facts: city, headcount range, creation date, and
   legal officers listed as founders. The names happened to be right for Photoroom, Quandela and Swile, whose founders
   still run the company, but the inference "officer = founder" is wrong in general: none of Pasqal's current officers
   is one of its founders. The multi-agent design keeps registry facts and website facts apart, so this cannot happen. Other removals
   were non-verbatim quotes: a "Backed by" prefix added by the model, quotes spliced with "...", link URLs quoted as text,
   and one quote with garbage characters. 7 removals came from my own rule that rejects evidence shorter than 8
   characters ("70 PhDs", "Elaia", "Paris"), which can remove true facts. Next step: accept short evidence when it
   matches a whole word exactly, instead of rejecting it.
4. **Grounded does not mean correct.** The verifier checks that the evidence exists, not that it supports the value. The
   only wrong founder across all runs, H Company's CEO Gautier Cloix, was cited with "Gautier Cloix becomes CEO" in 3 of 4
   runs and passed the check. Agicap's founding year (2019) was computed from "il y a 7 ans" ("7 years ago"); only the registry
   cross-check flagged it (company created in 2016). The same cross-check also surfaced a real inconsistency in the
   source: Swile's website says it was founded in 2018, the registry says 2016. Next step: an entailment (NLI) check
   between evidence and value.
5. **On free tiers, latency measures quotas more than models.** Flash-Lite's time is almost exactly its number of calls
   divided by my rate limit (13 requests/min). Gemma took about 25–50 s per call even without retries, plus 3.5–4.7
   back-offs per company on its 16k input-tokens-per-minute quota; my rate limiter counts requests, not tokens. The single
   Gemma agent re-sends its whole history at every turn, hence 3× more input tokens than the pipeline. Next step: a token-based rate limiter and a page
   budget per model.

**Known difficulties of the ground truth**: Alice & Bob's website could not be read by any run (blocked or
JavaScript-only), so it scores 0% coverage everywhere; some founders are named only on pages the agent did not reach
within its 8-page budget (Pasqal's "Our history" page), or only in PDFs and on sub-domains it does not read (Malt,
Withings, outside this 15-company run).

## Quickstart

Requires [uv](https://docs.astral.sh/uv/). Works on Windows, macOS and Linux.

```bash
uv sync                                   # install
uv run pytest                             # 19 offline tests
cp .env.example .env                      # then paste your GEMINI_API_KEY

uv run scout research "Pasqal" https://www.pasqal.com --model fake      # offline model, no key
uv run scout research "Pasqal" https://www.pasqal.com                    # Gemini Flash-Lite
uv run streamlit run app.py                                              # web demo

uv run scout label                                                       # label the eval set
uv run scout eval --mode multi                                           # evaluate
uv run scout eval --mode single
uv run scout eval --mode multi --model gemma-4-31b-it
uv run scout compare                                                     # comparison table
```

### MCP server

Expose the agents to any MCP client (Claude Desktop, Cursor, other agents):

```json
{
  "mcpServers": {
    "startup-scout": {
      "command": "uv",
      "args": ["run", "--directory", "C:\\path\\to\\startup-scout", "scout-mcp"]
    }
  }
}
```

Tools: `research_startup(name, website, mode)` and `search_french_registry(query)`.

## Project structure

```
src/scout/
  agents.py      LangGraph graphs: multi-agent pipeline, single-agent baseline, ReAct sub-graph
  prompts.py     every instruction given to the model
  schemas.py     structured outputs (Pydantic): Claim, WebProfile, EntityResolution...
  tools.py       tools the agents call: read_page, search_registry, get_company_by_siren
  fetch.py       polite cached HTTP, robots.txt, HTML -> text + links
  registry.py    French company registry client
  signals.py     SIREN extraction + Luhn check, GitHub activity
  verify.py      deterministic verifier (grounding + registry cross-checks)
  llm.py         model factory, per-provider rate limiter, SQLite cache, retries, usage tracking
  fake_llm.py    offline rule-based model for tests and CI
  research.py    research(name, website, model, mode) -> result
  evaluate.py    labeling helper, metrics, reports, run comparison
  cli.py         `scout` command line
  mcp_server.py  MCP server
app.py           Streamlit demo
tests/           offline tests: fake website, fake registry, offline model, simulated Mistral API
```

## Limitations and next steps

- JavaScript-only websites return little text → headless browser (Playwright) fallback.
- A company's own website is self-promotional → add third-party sources (press, BODACC legal
  announcements, INPI patents, OpenAlex/HAL publications) and flag contradictions.
- Memo quality is not scored yet → LLM-as-judge calibrated on a few human ratings.
- Observability → traces with Langfuse; packaging with Docker; incremental refresh of profiles.
- The verifier rejects evidence shorter than 8 characters (to avoid trivial matches such as "Paris") → accept it when
  it matches a whole word exactly.
- The verifier checks that evidence exists, not that it supports the value → entailment (NLI) check.
- The registry agent runs in parallel with the extractor and never sees founders' names → when no SIREN is found in
  the legal notice, search the registry by founder name after extraction.
