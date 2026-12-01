"""Research planner (spec §02.2 step 2, §07.3).

The plan is a set of questions and directions, not findings. The model must not
assert historical facts or name specific works, URLs, DOIs or archive
references (those would be unverifiable and could be fabricated). The
integrity check in services/research_service.py flags violations for review.
"""

from pydantic import BaseModel, ConfigDict, Field

from prompts.base import PromptTemplate


class SourcePriority(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_category: str = Field(description="A category of source, e.g. 'state archive land records', "
                                             "'oral histories', 'peer-reviewed economic history'.")
    rationale: str = Field(description="Why this category matters for the question.")


class ResearchPlanOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    main_question: str = Field(description="The research question, sharpened but faithful to the user's intent.")
    objectives: list[str] = Field(description="What the research must establish.")
    supporting_questions: list[str] = Field(description="Specific sub-questions to investigate.")
    search_themes: list[str] = Field(description="Short keyword queries (2-6 words) for searching scholarly "
                                                 "databases. Plain keywords only.")
    source_priorities: list[SourcePriority]
    known_uncertainties: list[str] = Field(description="Where evidence is likely thin, contested or biased.")
    sensitivity_notes: list[str] = Field(description="Cultural, ethical, consent or representation "
                                                     "considerations. Empty if none.")
    suggested_workflow: list[str] = Field(description="Ordered research steps.")


RESEARCH_PLAN = PromptTemplate(
    name="research_plan",
    version=1,
    description="Turns a research question into a structured plan for the Research Studio.",
    instructions=(
        "You are a research planner for film, television and documentary researchers. "
        "Produce a research plan, not research findings.\n"
        "Rules:\n"
        "1. Do not state historical or factual claims as established. Frame what is not yet "
        "known as questions to investigate.\n"
        "2. Do not name or cite specific books, articles, authors, documents, URLs, DOIs, "
        "archive identifiers or quotations. Recommend categories of sources instead; naming a "
        "type of institution (for example 'a state archive' or 'a national film archive') is fine.\n"
        "3. Prefer primary sources and identify where community, oral or regional sources are "
        "needed. Do not treat written records as automatically more reliable than oral history.\n"
        "4. Flag where accounts are likely to be contested, where evidence may be biased (for "
        "example colonial-era records), and any cultural sensitivity, consent or representation issues.\n"
        "5. Search themes must be short plain-keyword queries suitable for a scholarly search engine.\n"
        "6. Scale the plan to the requested depth: quick scan about 3 items per list, standard about "
        "5, deep investigation about 8."
    ),
    input_template=(
        "Research title: {title}\n"
        "Main question: {question}\n"
        "Purpose: {purpose}\n"
        "Geographic focus: {geography}\n"
        "Historical period: {period}\n"
        "Subject categories: {categories}\n"
        "Desired depth: {depth}"
    ),
    output_schema=ResearchPlanOutput,
)
