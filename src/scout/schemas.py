"""The shapes of what the language model must return (structured outputs).

Every fact taken from a website is a Claim: the value, the page it comes from and
the exact sentence that proves it. The verifier later checks that this sentence
really is on that page. That is how we catch invented facts (hallucinations).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Claim(BaseModel):
    value: str = Field(description="The fact, written briefly.")
    source_url: str = Field(description="URL of the page where you read the evidence.")
    evidence: str = Field(
        description="A sentence copied word for word from that page (max ~30 words) that proves the value."
    )


class WebProfile(BaseModel):
    """What we learn about the startup from its own website."""

    one_liner: Claim | None = Field(None, description="What the company does, in one sentence.")
    sector: Claim | None = Field(None, description="Industry / market, e.g. 'quantum computing', 'HR software'.")
    business_model: Claim | None = Field(
        None, description="One of: B2B, B2C, B2B2C, marketplace, other. Evidence must show who pays."
    )
    product: Claim | None = Field(None, description="Main product or service.")
    target_customers: Claim | None = Field(None, description="Who the customers are.")
    founders: list[Claim] = Field(default_factory=list, description="One claim per founder; value = full name.")
    founding_year: Claim | None = Field(None, description="Year the company was founded, value = 4 digits.")
    headquarters: Claim | None = Field(None, description="City of the head office.")
    last_funding: Claim | None = Field(
        None, description="Most recent funding round: stage, amount and date if stated."
    )
    investors: list[Claim] = Field(default_factory=list, description="One claim per named investor.")
    notable_customers: list[Claim] = Field(default_factory=list, description="Named customers or partners.")
    team_size: Claim | None = Field(None, description="Number of employees if stated.")
    deeptech_signals: list[Claim] = Field(
        default_factory=list,
        description="Evidence of deep technology: patents, research lab spin-off, PhDs, hardware, scientific publications.",
    )


PROFILE_FIELDS = list(WebProfile.model_fields)


class LinkSelection(BaseModel):
    urls: list[str] = Field(description="URLs to read next, most useful first, copied exactly from the list.")
    reason: str = Field(description="One sentence: why these pages.")


class EntityResolution(BaseModel):
    siren: str | None = Field(description="The 9-digit SIREN of the right legal entity, or null if unsure.")
    confidence: Literal["high", "medium", "low"]
    rationale: str = Field(description="Two sentences max: what proves this is the right company.")


class SingleAgentAnswer(BaseModel):
    resolution: EntityResolution
    profile: WebProfile


def iter_claims(profile: dict | None):
    """Yield (field_name, claim_dict) for every claim of a profile dict."""
    if not profile:
        return
    for name in PROFILE_FIELDS:
        value = profile.get(name)
        if isinstance(value, list):
            for claim in value:
                if claim:
                    yield name, claim
        elif value:
            yield name, value
