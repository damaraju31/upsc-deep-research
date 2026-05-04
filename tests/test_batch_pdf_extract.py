import os
import shutil
import tempfile
import sys
import pytest
from unittest import mock

# Add the script directory to sys.path for import
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../src')))
from upsc_platform.core.content_processing.batch_pdf_extract import find_pdfs, process_pdf, main_async

@pytest.fixture
def temp_pdf_dir():
    d = tempfile.mkdtemp()
    os.makedirs(os.path.join(d, "nested"))
    # Create dummy PDFs
    for name in ["a.pdf", "b.pdf", os.path.join("nested", "c.pdf")]:
        path = os.path.join(d, name)
        with open(path, "wb") as f:
            f.write(b"%PDF-1.4\n%EOF\n")
    yield d
    shutil.rmtree(d)

def test_find_pdfs(temp_pdf_dir):
    pdfs = find_pdfs(temp_pdf_dir)
    assert len(pdfs) == 3
    assert any("a.pdf" in p for p in pdfs)
    assert any("b.pdf" in p for p in pdfs)
    assert any("c.pdf" in p for p in pdfs)

@mock.patch("upsc_platform.core.content_processing.batch_pdf_extract.split_pdf_to_images", return_value=["img1.png", "img2.png"])
@mock.patch("upsc_platform.core.content_processing.batch_pdf_extract.extract_markdown_from_image", new_callable=mock.AsyncMock)
@pytest.mark.asyncio
async def test_process_pdf(mock_extract, mock_split, temp_pdf_dir):
    class DummyClient:
        aio = type("aio", (), {})()
    dummy_client = DummyClient()
    dummy_semaphore = mock.AsyncMock()
    dummy_semaphore.__aenter__ = mock.AsyncMock()
    dummy_semaphore.__aexit__ = mock.AsyncMock()
    pdf_path = os.path.join(temp_pdf_dir, "a.pdf")
    meta_dir = os.path.join(temp_pdf_dir, "a_meta")
    os.makedirs(meta_dir, exist_ok=True)
    # Create dummy per-page .md files
    for i in range(2):
        with open(os.path.join(meta_dir, f"page_{i+1:03d}.md"), "w") as f:
            f.write(f"Dummy content {i+1}")
    await process_pdf(pdf_path, dummy_client, dummy_semaphore, 2, True, False)
    # Check that .md file is created
    md_path = os.path.join(temp_pdf_dir, "a.md")
    assert os.path.exists(md_path)
    # Check that meta folder exists
    assert os.path.exists(meta_dir)
    # Check that per-page .md files exist
    for i in range(2):
        assert os.path.exists(os.path.join(meta_dir, f"page_{i+1:03d}.md"))
    # Cleanup
    shutil.rmtree(meta_dir)
    os.remove(md_path)

@mock.patch("upsc_platform.core.content_processing.batch_pdf_extract.find_pdfs", return_value=["/fake/a.pdf"])
@mock.patch("upsc_platform.core.content_processing.batch_pdf_extract.process_pdf", new_callable=mock.AsyncMock)
@pytest.mark.asyncio
async def test_main_async_dry_run_and_force(mock_process, mock_find):
    import sys
    sys.argv = ["batch_pdf_extract.py", "/fake", "--dry-run"]
    # Should not call process_pdf in dry-run
    await main_async()
    assert not mock_process.called
    sys.argv = ["batch_pdf_extract.py", "/fake", "--force"]
    # Should call process_pdf in force mode
    with mock.patch("upsc_platform.core.content_processing.batch_pdf_extract.parse_args", return_value=mock.Mock(root="/fake", rate=2, force=True, dry_run=False, cleanup=False)):
        await main_async()
    assert mock_process.called 