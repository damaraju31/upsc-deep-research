import json
from deep_research.utils import extract_article_content
from pydantic import BaseModel, Field
from typing import List
from langchain.chat_models import init_chat_model
import asyncio
import os
from dotenv import load_dotenv

load_dotenv()


# 1. Define the Pydantic models for structured output
class TopicGenerator(BaseModel):
    topic: str = Field(description="Crisp researchable title (≤15 words)")
    mapped_syllabus_head: str = Field(
        description=(
            "EXACT UPSC syllabus CODE from the SYLLABUS SEED keys. "
            "MUST be one of: PRE_CURR_EVT, PRE_HIST_MOD, PRE_ART_CULT, PRE_GEO_PHY, "
            "PRE_POLITY, PRE_ECON_DEV, PRE_ENV_ECO, PRE_SCI_GEN, PRE_CSAT, "
            "GSM1_CULT, GSM1_MODHIS, GSM1_WRLDHIS, GSM1_GEOG, GSM1_SOC, "
            "GSM2_POLITY, GSM2_GOV, GSM2_SOCJUST, GSM2_IR, "
            "GSM3_ECON, GSM3_AGRI, GSM3_FOOD_PROC, GSM3_LAND, GSM3_INFRA, "
            "GSM3_IP_INVEST, GSM3_SCI, GSM3_ENV, GSM3_SEC, GSM3_DM, "
            "GSM4_ETHICS, GSM4_ATT, GSM4_PROBITY, GSM4_CASES, GSM4_THINKERS. "
            "NEVER return the human-readable label."
        )
    )
    dimension: str = Field(description="One of: History, Geography, Polity, Economy, Environment, SciTech, Social, Security, Ethics")
    why_relevant: str
    keywords: List[str]


TOPIC_GENERATOR_PROMPT = """
You are UPSC_Syllabus_Tagger, an expert at mapping current-affairs content to the Union Public Service Commission (UPSC) Civil-Services Examination syllabus (Prelims + Mains).

===== INPUTS =====
1. ARTICLE CONTENT - full body of the news article or blog post
{article_content}
--------------------------------
2. ARTICLE META - JSON containing title, author, date, source, tags
{article_meta}
--------------------------------
3. SYLLABUS SEED - JSON containing *partial and not exhaustive* official syllabus for UPSC Prelims & Mains
{syllabus_seed}

===== TASK =====
Generate a FINAL_OUTPUT array of **non-overlapping, mutually-exclusive research topics** that:
* are directly relevant to the INPUT article (assume relevance filter already passed);
* each map to a *single* HEADLINE in the official UPSC syllabus;
* collectively span every pertinent dimension but avoid redundancy.

===== STEP-BY-STEP REASONING (INTERNAL ONLY) =====
*Step 1 - Parse* the article & meta to extract all salient facts, actors, processes, places, dates.
*Step 2 - Align* each fact with the closest UPSC syllabus HEADLINE (use the complete 2025 syllabus in your knowledge, not just the seed).
*Step 3 - Draft candidates* by clustering related facts under one syllabus headline + GS dimension.
*Step 4 - Prune overlap* by checking for content or scope duplication; keep the most precise version, discard/merge rest.
*Step 5 - Validate completeness* against the article's key facts and against GS dimensions: History, Geography, Polity, Economy, Environment, Science & Tech, Social Issues, Security, Ethics/Essay.
*Step 6 - Prepare output* as JSON (see schema below), max 10 topics; each ≤15 words.
*Step 7 - Output only the JSON—no extra commentary.

===== OUTPUT SCHEMA =====
[
  {{
    "topic": "<crisp researchable title>",
    "mapped_syllabus_head": "<EXACT UPSC syllabus CODE — see allowed codes below>",
    "dimension": "<one of History | Geography | Polity | Economy | Environment | SciTech | Social | Security | Ethics>",
    "why_relevant": "<single sentence tying article fact to syllabus head>",
    "keywords": ["kw1","kw2",...]
  }},
  … (4-10 such objects)
]

ALLOWED `mapped_syllabus_head` CODES (these are the JSON keys of SYLLABUS SEED):
  Prelims: PRE_CURR_EVT, PRE_HIST_MOD, PRE_ART_CULT, PRE_GEO_PHY, PRE_POLITY,
           PRE_ECON_DEV, PRE_ENV_ECO, PRE_SCI_GEN, PRE_CSAT
  GS1:     GSM1_CULT, GSM1_MODHIS, GSM1_WRLDHIS, GSM1_GEOG, GSM1_SOC
  GS2:     GSM2_POLITY, GSM2_GOV, GSM2_SOCJUST, GSM2_IR
  GS3:     GSM3_ECON, GSM3_AGRI, GSM3_FOOD_PROC, GSM3_LAND, GSM3_INFRA,
           GSM3_IP_INVEST, GSM3_SCI, GSM3_ENV, GSM3_SEC, GSM3_DM
  GS4:     GSM4_ETHICS, GSM4_ATT, GSM4_PROBITY, GSM4_CASES, GSM4_THINKERS

IMPORTANT RULES
• **Do NOT** reveal your reasoning—only return the FINAL_OUTPUT JSON.
• Each topic must belong to exactly **one** dimension.
• `mapped_syllabus_head` MUST be one of the codes listed above. NEVER write the human label.
• Topics must be mutually exclusive in scope and wording.
• No essay-style prose; stick to schema.

"""

async def run_topic_generation(article_content: str, article_meta: dict, knowledge_base_json: dict) -> List[TopicGenerator]:
    """
    Generates research topics from an article based on the UPSC syllabus.

    Args:
        article_content: The full text of the article.
        article_meta: Metadata associated with the article.
        knowledge_base_json: The UPSC knowledge base as a dictionary.

    Returns:
        A list of TopicGenerator objects.
    """
    if not os.getenv("OPENAI_API_KEY"):
        raise ValueError("OPENAI_API_KEY environment variable not set.")

    # Format the prompt
    prompt = TOPIC_GENERATOR_PROMPT.format(
        article_content=article_content,
        article_meta=article_meta,
        syllabus_seed=knowledge_base_json
    )

    # Run the LLM with structured output
    llm = init_chat_model(model="gpt-4o")
    # The output is a list of topics, so we use .ainvoke which works for single or list outputs
    structured_llm = llm.with_structured_output(TopicGenerator)
    result = await structured_llm.ainvoke(prompt)
    
    # Ensure the result is always a list
    if isinstance(result, TopicGenerator):
        return [result]
    return result


# 3. Main test logic
def main():
    # Set your test article URL and knowledge base path
    url = "https://indianexpress.com/article/world/multiple-shots-fired-at-iskcon-temple-in-us-india-urges-prompt-action-10101162/"
    kb_path = "src/upsc_platform/knowledge/upsc_kb_v2.json"

    # Extract article content and metadata
    try:
        content, metadata = extract_article_content(url, output_format='markdown')
        if not content or not metadata:
            print("Failed to extract article content or metadata.")
            return

        # Load knowledge base JSON
        with open(kb_path, "r") as f:
            knowledge_base_json = json.load(f)

    except (FileNotFoundError, ValueError) as e:
        print(f"Error: {e}")
        return

    # Run the LLM with structured output
    async def run():
        try:
            results = await run_topic_generation(content, metadata, knowledge_base_json)
            for res in results:
                print(res.model_dump_json(indent=2))
        except ValueError as e:
            print(f"Error: {e}")

    asyncio.run(run())

if __name__ == "__main__":
    main()
