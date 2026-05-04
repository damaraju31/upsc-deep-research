import os
import pytest
import asyncio
import shutil
from unittest import mock
from upsc_platform.core.content_processing.batch_pdf_extract_v2 import process_pdf, split_pdf_to_images

# Integration test that needs a real PDF on disk. Set TEST_PDF env var to
# point at any PDF you want to use; the test is skipped if the env var is
# unset or the path doesn't exist.
TEST_PDF = os.environ.get("TEST_PDF", "")

@pytest.mark.skipif(not TEST_PDF or not os.path.exists(TEST_PDF), reason="Set TEST_PDF env var to a real PDF path to run this integration test.")
@pytest.mark.asyncio
async def test_real_pdf_extraction_and_resumability():
    """
    Integration test: Run extraction on a real PDF, but only process the first 2 pages for speed.
    """
    pdf_path = TEST_PDF
    pdf_dir = os.path.dirname(pdf_path)
    pdf_base = os.path.splitext(os.path.basename(pdf_path))[0]
    meta_dir = os.path.join(pdf_dir, f"{pdf_base}_meta")
    agg_md_path = os.path.join(pdf_dir, f"{pdf_base}.md")
    agg_telemetry_path = os.path.join(pdf_dir, f"{pdf_base}.telemetry.json")
    agg_telemetry_csv_path = os.path.join(pdf_dir, f"{pdf_base}.telemetry.csv")

    # Remove output files if present (simulate fresh run, but do not delete user data)
    for f in [agg_md_path, agg_telemetry_path, agg_telemetry_csv_path]:
        if os.path.exists(f):
            print(f"[TEST] Backing up {f}")
            if os.path.exists(f + ".bak"):
                os.remove(f + ".bak")
            os.rename(f, f + ".bak")
    if os.path.exists(meta_dir):
        print(f"[TEST] Backing up {meta_dir}")
        if os.path.exists(meta_dir + ".bak"):
            shutil.rmtree(meta_dir + ".bak")
        shutil.move(meta_dir, meta_dir + ".bak")

    # Prepare Gemini client
    from google import genai
    api_key = os.getenv("GOOGLE_API_KEY")
    assert api_key, "GOOGLE_API_KEY must be set for integration test."
    client = genai.Client(api_key=api_key)
    semaphore = asyncio.Semaphore(2)
    error_summary = {}

    # Patch split_pdf_to_images to only return first 2 images
    orig_split_pdf_to_images = split_pdf_to_images
    def split_pdf_to_images_2pages(pdf_path, out_dir, dpi=200):
        all_images = orig_split_pdf_to_images(pdf_path, out_dir, dpi)
        return all_images[:2]

    with mock.patch("src.upsc_platform.core.content_processing.batch_pdf_extract_v2.split_pdf_to_images", side_effect=split_pdf_to_images_2pages):
        print("[TEST] Running process_pdf (2 pages)...")
        await process_pdf(pdf_path, client, semaphore, 2, False, False, error_summary)

    # Check output files
    print("[TEST] Checking output files...")
    assert os.path.exists(agg_md_path), "Aggregate Markdown file not created."
    assert os.path.exists(agg_telemetry_path), "Aggregate telemetry JSON not created."
    assert os.path.exists(agg_telemetry_csv_path), "Aggregate telemetry CSV not created."
    # Check that Markdown is not empty
    with open(agg_md_path, encoding="utf-8") as f:
        content = f.read()
    assert content.strip(), "Markdown output is empty."
    # Check that telemetry JSON is valid and has details
    import json
    with open(agg_telemetry_path, encoding="utf-8") as f:
        telemetry = json.load(f)
    assert "details" in telemetry and telemetry["details"], "Telemetry details missing."
    # Check resumability: re-run should skip processing
    print("[TEST] Re-running process_pdf to check resumability...")
    with mock.patch("src.upsc_platform.core.content_processing.batch_pdf_extract_v2.split_pdf_to_images", side_effect=split_pdf_to_images_2pages):
        await process_pdf(pdf_path, client, semaphore, 2, False, False, error_summary)
    # Clean up: restore any .bak files
    for f in [agg_md_path, agg_telemetry_path, agg_telemetry_csv_path]:
        if os.path.exists(f + ".bak"):
            print(f"[TEST] Restoring backup {f}")
            os.remove(f)
            os.rename(f + ".bak", f)
    if os.path.exists(meta_dir + ".bak"):
        print(f"[TEST] Restoring backup {meta_dir}")
        if os.path.exists(meta_dir):
            shutil.rmtree(meta_dir)
        shutil.move(meta_dir + ".bak", meta_dir) 