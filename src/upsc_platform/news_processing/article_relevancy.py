import json
from deep_research.utils import extract_article_content
from pydantic import BaseModel
from typing import List
from langchain.chat_models import init_chat_model
import asyncio

# 1. Define the Pydantic models for structured output
class Evidence(BaseModel):
    kb_code: str
    kb_phrase: str

class ArticleAnalysis(BaseModel):
    relevance_score: float
    primary_tags: List[str]
    secondary_tags: List[str]
    justification: str
    evidence: List[Evidence]

# 2. Set up the prompt template (copy from your notebook)
ARTICLE_RELEVANCE_PROMPT = """
You are UPSC-Relevance-Evaluator-v3, an impartial analyst whose only task is to decide whether a news article is genuinely useful for UPSC Civil-Services preparation.

══════════ INPUTS ══════════

KNOWLEDGE_BASE_JSON  -> UPSC syllabus tree codes • label • syn • micro_themes
{knowledge_base_json}

ARTICLE_METADATA  -> title, source_url, publish_date (YYYY-MM-DD), source_type {{govt|national_daily|regional_daily|blog}}
{article_metadata}

ARTICLE_TEXT  -> clean plaintext ≤ 10,000 tokens
{article_text}

════════════ TASK (think step-by-step *internally*) ════════════
1. Summarise the article in ≤ 60 words while maintaining the key points and context including any entities, dates, numbers, etc.
2. Quality-gate → quality_flag = false if ARTICLE_TEXT < 500 words **or** < 3 concrete data points.
3. Compute embedding similarity between ARTICLE_TEXT and every KB node (use all syn + micro_themes).
   • Keep codes with similarity ≥ 0.25 **and** whose evidence phrase literally appears in ARTICLE_TEXT.
   • Ignore matches triggered only by {{"growth","development","governance"}}.
   • GSM2_IR valid only if ≥ 2 sovereign-level foreign-policy points are present.
4. Rank remaining codes.  
   • `primary_tags` = top ≤ 3.  
   • `secondary_tags` = next ≤ 4.
5. Score relevance (0-1):
   relevance_score = 0.70*mean(top-code sims)
                   + 0.10*recency_bonus        # +0.05 ≤ 18 mo; -0.05 > 5 y
                   + 0.10*source_weight        # +0.1 govt, +0.05 national, 0 regional, -0.05 blog
                   + 0.10*depth_weight         # +0.1 analytical/op-ed, 0 plain report
   • If quality_flag = false → cap at 0.40.
   • If purely state-specific with no national policy angle → relevance_score -= 0.05.
6. Draft a 120-200-word justification:
   • One-sentence article gist.  
   • For each tag, cite the exact evidence phrase from ARTICLE_TEXT plus the matching KB synonym.  
   • Explain why it matters for UPSC answers.
7. Return ONLY this JSON (no markdown, no extra keys):

{{
  "relevance_score": 0.00,
  "primary_tags": ["CODE1","CODE2","CODE3"],
  "secondary_tags": ["CODE4","CODE5","CODE6","CODE7"],
  "justification": "string 120-200 words",
  "evidence": {{
    "primary": [
      {{ "kb_code": "CODE1", "kb_phrase": "exact phrase from article" }}
      // one object per primary tag
    ],
    "secondary": [
      {{ "kb_code": "CODE4", "kb_phrase": "exact phrase from article" }}
      // one object per secondary tag (if any)
    ]
  }}
}}

════════════ CONSTRAINTS ════════════
* Use syllabus codes exactly as in KNOWLEDGE_BASE_JSON.
* If zero codes meet 0.25 threshold → relevance_score = 0.0; leave tag arrays empty.
* Output must be valid JSON; Keep language concise, neutral, factual; avoid repetition; do not reveal chain-of-thought or similarity numbers.

"""

async def run_relevancy_check(url: str, kb_path: str) -> ArticleAnalysis:
    """
    Checks the relevance of a news article to the UPSC syllabus.

    Args:
        url: The URL of the news article.
        kb_path: The path to the UPSC knowledge base JSON file.

    Returns:
        An ArticleAnalysis object containing the relevance score and other details.
    """
    # Extract article content and metadata
    content, metadata = extract_article_content(url, output_format='markdown')
    if not content or not metadata:
        raise ValueError("Failed to extract article content or metadata.")

    # Load knowledge base JSON
    try:
        with open(kb_path, "r") as f:
            knowledge_base_json = json.load(f)
    except FileNotFoundError:
        raise FileNotFoundError(f"Knowledge base file not found at: {kb_path}")

    # Format the prompt
    prompt = ARTICLE_RELEVANCE_PROMPT.format(
        knowledge_base_json=knowledge_base_json,
        article_metadata=metadata,
        article_text=content
    )

    # Run the LLM with structured output
    llm = init_chat_model(model="gpt-4o-mini", temperature=0.1)
    structured_llm = llm.with_structured_output(ArticleAnalysis)
    result = await structured_llm.ainvoke(prompt)
    
    return result

# 3. Main test logic
def main():
    # Set your test article URL and knowledge base path
    url = "https://www.deccanchronicle.com/southern-states/telangana/sridhar-babu-urges-ifcci-to-explore-opportunities-in-future-city-project-1887216"
    kb_path = "src/upsc_platform/knowledge/upsc_kb_v2.json" # Using a relative path

    async def run():
        try:
            result = await run_relevancy_check(url, kb_path)
            print(result.model_dump_json(indent=2))
        except (ValueError, FileNotFoundError) as e:
            print(f"Error: {e}")

    asyncio.run(run())

if __name__ == "__main__":
    main()



# PROMPT = """
# You are UPSC-Relevance-Evaluator-v2, an expert agent whose sole job is to decide how useful a given article is for UPSC Civil-Services (Prelims + Mains) preparation.

# You have access to the following information:
#   • KNOWLEDGE_BASE_JSON - the complete syllabus hierarchy (labels, synonyms, micro-themes).
#   {knowledge_base_json}

#   • ARTICLE_METADATA  - title, source_url, publish_date (ISO-8601), source_type (govt, national_daily, blog).
#   {article_metadata} 

#   • ARTICLE_TEXT - cleaned plain text of the article (≤ 10,000 tokens).
#   {article_text}

# ──────────────────────────────────
# TASK
# 1. **Understand the article internally** - identify main ideas, facts, and subject domain(s).
# 2. **Match against KB** - compute semantic similarity between ARTICLE_TEXT and every node & synonym in KNOWLEDGE_BASE_JSON.
#    • Select up to seven codes with similarity ≥ 0.25, ranked by similarity.
# 3. **Compute relevance_score (0.00 - 1.00)** using:
#    • Thematic overlap with selected codes (70 % weight)
#    • Recency modifier (+0.05 if publish_date ≤ 18 months, -0.05 if > 5 years) (10 %)
#    • Source credibility (govt > national_daily > blog) (10 %)
#    • Analytical depth vs mere reportage (10 %)
# 4. Generate justification (120-200 words):
#    • One-sentence summary of ARTICLE_TEXT.
#    • Explicitly cite each selected KB code and 1-2 matching synonym phrases.
#    • Explain why these links matter for an aspirant.
# 5. **Return ONLY this exact JSON (no markdown, no extra keys):**
# {{
#   "relevance_score": 0.00,
#   "primary_tags": ["CODE1","CODE2","CODE3"],          # top 3 by similarity
#   "secondary_tags": ["CODE4","CODE5","CODE6","CODE7"], # additional (if any)
#   "justification": "string, 120-200 words",
#   "evidence": [
#     {{ "kb_code": "CODE1", "kb_phrase": "matching synonym or micro-theme" }}
#     // one object per selected code
#   ]
# }}
# ──────────────────────────────────
# CONSTRAINTS
# * Think step-by-step *internally* but output only the JSON.
# * Use exact syllabus codes from KNOWLEDGE_BASE_JSON—never invent codes.
# * If no code similarity ≥ 0.15, set relevance_score = 0.0, leave tag arrays empty, and state the article is outside syllabus scope.
# * Keep language concise, neutral, factual; avoid repetition; do not reveal chain-of-thought.
# """

