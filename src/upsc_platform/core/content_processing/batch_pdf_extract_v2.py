#!/usr/bin/env python3
"""
batch_pdf_extract_v2.py
World-class PDF batch extraction with Gemini, featuring:
- Resumability/checkpointing (skip processed PDFs/pages)
- Exponential backoff/retry for API errors
- Structured logging and progress reporting (file-level and page-level progress bars)
- Error summary at the end
- Output validation after aggregation
- Robust file-level and per-page telemetry aggregation (.telemetry.json, .telemetry.csv)
- CLI options: root folder, rate limit, dry-run, force, cleanup

Usage:
    python batch_pdf_extract_v2.py /path/to/root_folder [--rate 5] [--force] [--dry-run] [--cleanup]

- Requires: google-genai >= 1.0.0, pypdfium2, Pillow, tqdm
- Set GOOGLE_API_KEY as an environment variable.
"""

import sys
import os
import asyncio
import shutil
from typing import List, Dict
import pypdfium2 as pdfium
import traceback
from tqdm import tqdm
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
import csv

try:
    from google import genai
except ImportError:
    sys.exit("google-genai is not installed. Please install it: pip install 'google-genai>=1.0.0'")

PROMPT = """
You are a precise textbook page extraction engine.  
Goal: convert ONE image of a textbook/reference page into a *loss-less Markdown replica* suitable for UPSC study RAG indexing.

INSTRUCTIONS:
**Extraction rules (follow every point exactly):**

1. 🔍 **Reading order** - Transcribe text exactly as a human would read it, left-to-right and top-to-bottom, following columns, side-bars, call-outs and inset boxes.
2. ✍️ **No rewriting** - Do **not** summarise, paraphrase, expand or shorten.  Preserve original wording, spelling, punctuation, capitalisation and line breaks.
3. 🏷️ **Headings & sub-headings** - Map visual hierarchy to Markdown `#` → `######` levels.  Keep any numbering or lettering that appears in the heading text.
4. 📑 **Paragraphs & lists**  
   * Maintain original list markers (`-`, `•`, `1.`) and indentation.  
   * Keep paragraph breaks; use a blank line between paragraphs.
5. 📊 **Tables** - Render every table using Markdown pipes (`|`), preserving column order, header rows and cell contents verbatim.
6. 🖼️ **Images, maps, diagrams, charts** -  
   * Insert an inline Markdown image tag: `![concise descriptive alt text](image{{N}})`.  
   * After the tag, add a bullet list describing key visual details, axes, legends, or labelled parts sufficient for a blind reader to grasp the full information value.  
   * If the image contains embedded text, transcribe that text in the description block.
7. 📝 **Mathematical content** - Copy equations exactly.  Use `$ … $` for inline formulas and `$$ … $$` (or fenced ```math``` blocks) for display equations.
8. ❌ **Ignore and omit**  
   * Page numbers, footers, headers, watermarks, crop marks.  
   * Printer artefacts (smudges, fold lines).  
   * Text that is illegible (mark as `<UNREADABLE>`).
9. ✅ **Output format** - Return **only** the Markdown content.  No explanations, apologies, or extra commentary.
10. 🔒 **Quality checklist before sending**  
    * Every heading, paragraph, list item, table row and equation from the page is present.  
    * Each image has an `![alt text]` tag + textual description.  
    * No summarisation or added opinions.  
    * No excluded elements sneaked in.  
    * The response is valid Markdown and can be rendered without errors.

When ready, output the Markdown.  If any rule cannot be fulfilled, respond with exactly `EXTRACTION_FAILED`.

"""

# --- Utility: Recursively find all PDFs ---
def find_pdfs(root: str) -> List[str]:
    pdfs = []
    for dirpath, _, filenames in os.walk(root):
        for f in filenames:
            if f.lower().endswith('.pdf'):
                pdfs.append(os.path.join(dirpath, f))
    return pdfs

# --- Split PDF into per-page PNGs (parallelized, robust) ---
def _render_page(args):
    pdf_path, out_dir, page_idx, dpi = args
    try:
        pdf = pdfium.PdfDocument(pdf_path)
        page = pdf[page_idx]
        pil_image = page.render(scale=dpi/72).to_pil()
        img_path = os.path.join(out_dir, f"page_{page_idx+1:03d}.png")
        pil_image.save(img_path)
        return img_path
    except Exception as e:
        # Log error for debugging
        print(f"[split_pdf_to_images] Failed to render page {page_idx+1} of {pdf_path}: {e}")
        return None

def split_pdf_to_images(pdf_path: str, out_dir: str, dpi: int = 200) -> List[str]:
    """
    Parallelized: Uses ProcessPoolExecutor to render PDF pages to images in parallel.
    Robust: Handles zero-page, encrypted, and corrupt PDFs gracefully.
    Always creates the output directory. Returns only valid image paths.
    """
    import os
    import multiprocessing
    import pypdfium2 as pdfium
    os.makedirs(out_dir, exist_ok=True)
    try:
        pdf = pdfium.PdfDocument(pdf_path)
        n_pages = len(pdf)
        del pdf  # Release handle in parent process
    except Exception as e:
        print(f"[split_pdf_to_images] Could not open PDF {pdf_path}: {e}")
        return []
    if n_pages == 0:
        return []
    args = [(pdf_path, out_dir, i, dpi) for i in range(n_pages)]
    image_paths = [None] * n_pages
    with ProcessPoolExecutor(max_workers=min(multiprocessing.cpu_count(), n_pages)) as executor:
        futures = {executor.submit(_render_page, arg): idx for idx, arg in enumerate(args)}
        for future in as_completed(futures):
            idx = futures[future]
            img_path = future.result()
            image_paths[idx] = img_path
    # Filter out failed pages (None)
    return [p for p in image_paths if p is not None]

# --- Helper: Parse Gemini response for Markdown extraction ---
def parse_gemini_markdown_response(response):
    """
    Extracts the Markdown string from a Gemini API response.
    Returns 'EXTRACTION_FAILED' if extraction fails or the response is malformed.
    """
    try:
        if hasattr(response, 'text') and response.text:
            return response.text
        elif hasattr(response, 'candidates') and response.candidates:
            parts = response.candidates[0].content.parts
            if parts and hasattr(parts[0], 'text') and parts[0].text:
                return parts[0].text
        return 'EXTRACTION_FAILED'
    except Exception as e:
        print(f"Error parsing Gemini response: {e}")
        return 'EXTRACTION_FAILED'

# --- Exponential backoff/retry decorator ---
def retry_async(max_attempts=3, base_delay=1.0, allowed_exceptions=(Exception,)):
    def decorator(func):
        async def wrapper(*args, **kwargs):
            attempt = 0
            while True:
                try:
                    return await func(*args, **kwargs)
                except allowed_exceptions as e:
                    attempt += 1
                    if attempt >= max_attempts:
                        print(f"Max retries reached for {func.__name__}: {e}")
                        raise
                    delay = base_delay * (2 ** (attempt - 1))
                    print(f"Retrying {func.__name__} in {delay:.1f}s due to: {e}")
                    await asyncio.sleep(delay)
        return wrapper
    return decorator

GEMINI_25_FLASH_PRICING = {
    'input_per_1k': 0.30,
    'output_per_1k': 2.50,
    'image_token': 258,
}

def extract_telemetry(response, image_count=1):
    meta = {}
    try:
        meta['model_version'] = getattr(response, 'model_version', None)
        meta['response_id'] = getattr(response, 'response_id', None)
        meta['create_time'] = getattr(response, 'create_time', None)
        meta['prompt_feedback'] = getattr(response, 'prompt_feedback', None)
        usage = getattr(response, 'usage_metadata', None)
        if usage:
            meta['prompt_token_count'] = getattr(usage, 'prompt_token_count', None)
            meta['response_token_count'] = getattr(usage, 'response_token_count', None)
            meta['total_token_count'] = getattr(usage, 'total_token_count', None)
            meta['tool_use_prompt_token_count'] = getattr(usage, 'tool_use_prompt_token_count', None)
            meta['traffic_type'] = getattr(usage, 'traffic_type', None)
            meta['image_count'] = image_count
            # Advanced token details
            meta['prompt_tokens_details'] = getattr(usage, 'prompt_tokens_details', None)
            meta['response_tokens_details'] = getattr(usage, 'response_tokens_details', None)
            meta['candidates_tokens_details'] = getattr(usage, 'candidates_tokens_details', None)
            meta['cache_tokens_details'] = getattr(usage, 'cache_tokens_details', None)
            # Cost calculation
            input_tokens = meta.get('prompt_token_count', 0) or 0
            output_tokens = meta.get('response_token_count', 0) or 0
            meta['input_cost_usd'] = (input_tokens / 1000) * GEMINI_25_FLASH_PRICING['input_per_1k']
            meta['output_cost_usd'] = (output_tokens / 1000) * GEMINI_25_FLASH_PRICING['output_per_1k']
            meta['total_cost_usd'] = meta['input_cost_usd'] + meta['output_cost_usd']
        else:
            meta['error'] = 'No usage_metadata in response'
        # Save logprobsResult if present
        if hasattr(response, 'candidates') and response.candidates:
            meta['logprobsResult'] = getattr(response.candidates[0], 'logprobs_result', None)
    except Exception as e:
        meta['error'] = f"Telemetry extraction failed: {e}"
    return meta

def aggregate_telemetry(md_paths, telemetry_paths, agg_telemetry_path, agg_telemetry_csv_path):
    all_telemetry = []
    for tpath in telemetry_paths:
        if os.path.exists(tpath):
            with open(tpath, encoding="utf-8") as tf:
                all_telemetry.append(json.load(tf))
    agg = {
        'total_pages': len(all_telemetry),
        'total_input_tokens': 0,
        'total_output_tokens': 0,
        'total_cost_usd': 0.0,
        'errors': 0,
        'model_versions': set(),
        'response_ids': [],
        'details': all_telemetry,
    }
    for meta in all_telemetry:
        agg['total_input_tokens'] += meta.get('prompt_token_count', 0) or 0
        agg['total_output_tokens'] += meta.get('response_token_count', 0) or 0
        agg['total_cost_usd'] += meta.get('total_cost_usd', 0.0) or 0.0
        if meta.get('error'): agg['errors'] += 1
        if meta.get('model_version'): agg['model_versions'].add(meta['model_version'])
        if meta.get('response_id'): agg['response_ids'].append(meta['response_id'])
    agg['model_versions'] = list(agg['model_versions'])
    with open(agg_telemetry_path, "w", encoding="utf-8") as f:
        json.dump(agg, f, indent=2)
    if all_telemetry:
        keys = sorted(set().union(*(d.keys() for d in all_telemetry)))
        with open(agg_telemetry_csv_path, "w", newline="", encoding="utf-8") as cf:
            writer = csv.DictWriter(cf, fieldnames=keys)
            writer.writeheader()
            for row in all_telemetry:
                writer.writerow(row)
    print(f"Aggregated telemetry saved to {agg_telemetry_path} and {agg_telemetry_csv_path}")

def make_json_safe(obj):
    """Recursively convert objects to something JSON serializable."""
    if isinstance(obj, dict):
        return {k: make_json_safe(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [make_json_safe(v) for v in obj]
    elif isinstance(obj, (str, int, float, bool, type(None))):
        return obj
    else:
        # Try __dict__, else fallback to str
        if hasattr(obj, '__dict__'):
            return make_json_safe(vars(obj))
        return str(obj)

# --- Update async extraction to save telemetry ---
@retry_async(max_attempts=4, base_delay=2.0, allowed_exceptions=(Exception,))
async def extract_markdown_from_image(client, semaphore, image_path: str, out_path: str, model_id: str, prompt: str, telemetry_path: str, page_number: int = None):
    async with semaphore:
        try:
            file = await client.aio.files.upload(file=image_path, config={'display_name': os.path.basename(image_path)})
            response = await client.aio.models.generate_content(
                model=model_id,
                contents=[prompt, file],
                config={
                    # See: https://googleapis.github.io/python-genai/index for all valid config flags
                    'response_mime_type': 'text/plain',
                    'temperature': 0,
                }
            )
            markdown = parse_gemini_markdown_response(response)
            with open(out_path, "w", encoding="utf-8") as f:
                f.write(markdown)
            telemetry = extract_telemetry(response, image_count=1)
            if page_number is not None:
                telemetry['page_number'] = page_number
            telemetry_safe = make_json_safe(telemetry)
            with open(telemetry_path, "w", encoding="utf-8") as tf:
                json.dump(telemetry_safe, tf, indent=2)
            return markdown
        except Exception as e:
            print(f"[ERROR] Error processing {image_path}: {e}")
            with open(out_path, "w", encoding="utf-8") as f:
                f.write('EXTRACTION_FAILED')
            telemetry = {'error': str(e), 'image_path': image_path}
            if page_number is not None:
                telemetry['page_number'] = page_number
            with open(telemetry_path, "w", encoding="utf-8") as tf:
                json.dump(telemetry, tf, indent=2)
            traceback.print_exc()
            return 'EXTRACTION_FAILED'

# --- Update process_pdf to aggregate telemetry ---
async def process_pdf(pdf_path: str, client, semaphore, rate: int, force: bool, cleanup: bool, error_summary: Dict = None):
    print(f"[START] Processing PDF: {pdf_path}")
    pdf_dir = os.path.dirname(pdf_path)
    pdf_base = os.path.splitext(os.path.basename(pdf_path))[0]
    meta_dir = os.path.join(pdf_dir, f"{pdf_base}_meta")
    agg_md_path = os.path.join(pdf_dir, f"{pdf_base}.md")
    agg_telemetry_path = os.path.join(pdf_dir, f"{pdf_base}.telemetry.json")
    agg_telemetry_csv_path = os.path.join(pdf_dir, f"{pdf_base}.telemetry.csv")
    # Optimization: Only split PDF if aggregate .md does not exist or --force is set
    if os.path.exists(agg_md_path) and not force:
        print(f"[SKIP] {agg_md_path} already exists. Use --force to reprocess.")
        return
    image_paths = split_pdf_to_images(pdf_path, meta_dir)
    md_paths = [os.path.join(meta_dir, f"page_{i+1:03d}.md") for i in range(len(image_paths))]
    telemetry_paths = [os.path.join(meta_dir, f"page_{i+1:03d}.telemetry.json") for i in range(len(image_paths))]
    model_id = "gemini-2.5-flash"
    tasks = []
    page_indices = []
    for idx, (img, md, tpath) in enumerate(zip(image_paths, md_paths, telemetry_paths)):
        if os.path.exists(md) and not force:
            continue
        # Pass page_number (1-based)
        tasks.append(extract_markdown_from_image(client, semaphore, img, md, model_id, PROMPT, tpath, page_number=idx+1))
        page_indices.append(idx)
    if tasks:
        for f in tqdm(asyncio.as_completed(tasks), total=len(tasks), desc=f"Extracting pages for {pdf_base}", leave=False):
            try:
                result = await f
                if error_summary is not None and result == 'EXTRACTION_FAILED':
                    error_summary.setdefault(pdf_path, []).append(os.path.basename(md_paths[page_indices[tasks.index(f)]]))
            except Exception as e:
                if error_summary is not None:
                    error_summary.setdefault(pdf_path, []).append(str(e))
    failed_pages = 0
    with open(agg_md_path, "w", encoding="utf-8") as agg_f:
        for md in md_paths:
            if os.path.exists(md):
                with open(md, encoding="utf-8") as f:
                    content = f.read()
                    agg_f.write(content)
                    agg_f.write("\n\n---\n\n")
                    if content.strip() == 'EXTRACTION_FAILED':
                        failed_pages += 1
    aggregate_telemetry(md_paths, telemetry_paths, agg_telemetry_path, agg_telemetry_csv_path)
    print(f"[DONE] {pdf_path} | {len(md_paths)} pages | {failed_pages} failed | Markdown: {agg_md_path} | Telemetry: {agg_telemetry_path}")
    if cleanup:
        shutil.rmtree(meta_dir)
        print(f"[INFO] Cleaned up metadata folder: {meta_dir}")
    if failed_pages > 0:
        print(f"[WARNING] {failed_pages} pages failed extraction in {pdf_path}")
    if error_summary is not None and failed_pages > 0:
        error_summary.setdefault(pdf_path, []).append(f"{failed_pages} failed pages")

# --- CLI argument parsing ---
def parse_args():
    import argparse
    parser = argparse.ArgumentParser(description="Recursively extract Markdown from all PDFs using Gemini.")
    parser.add_argument('root', help='Root folder to search for PDFs')
    parser.add_argument('--rate', type=int, default=5, help='Max concurrent Gemini API requests (default: 5)')
    parser.add_argument('--force', action='store_true', help='Force reprocessing of PDFs even if .md exists')
    parser.add_argument('--dry-run', action='store_true', help='List PDFs to be processed, but do not run extraction')
    parser.add_argument('--cleanup', action='store_true', help='Delete metadata folders after aggregation')
    args = parser.parse_args()
    return args

# --- Main async workflow ---
async def main_async():
    args = parse_args()
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        sys.exit("GOOGLE_API_KEY environment variable is not set.")
    client = genai.Client(api_key=api_key)
    pdfs = find_pdfs(args.root)
    print(f"Found {len(pdfs)} PDFs.")
    if args.dry_run:
        for pdf in pdfs:
            print(f"Would process: {pdf}")
        return
    semaphore = asyncio.Semaphore(args.rate)
    error_summary = {}
    # File-level progress bar
    for pdf in tqdm(pdfs, desc="Processing PDFs", leave=True):
        await process_pdf(pdf, client, semaphore, args.rate, args.force, args.cleanup, error_summary)
    print("All PDFs processed.")
    # Error summary
    if error_summary:
        print("\n[ERROR SUMMARY]")
        for pdf, errors in error_summary.items():
            print(f"{pdf}: {errors}")

# --- Entry point ---
def main():
    asyncio.run(main_async())

if __name__ == "__main__":
    main() 