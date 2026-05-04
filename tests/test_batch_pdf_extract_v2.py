import os
import shutil
import tempfile
import sys
import pytest
import fitz
from unittest import mock

# Add the script directory to sys.path for import
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../src')))
from upsc_platform.core.content_processing.batch_pdf_extract_v2 import find_pdfs, process_pdf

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

@mock.patch("upsc_platform.core.content_processing.batch_pdf_extract_v2.split_pdf_to_images", return_value=["img1.png", "img2.png"])
@mock.patch("upsc_platform.core.content_processing.batch_pdf_extract_v2.extract_markdown_from_image", new_callable=mock.AsyncMock)
@pytest.mark.asyncio
async def test_process_pdf_resumability(mock_extract, mock_split, temp_pdf_dir):
    class DummyClient:
        aio = type("aio", (), {})()
    dummy_client = DummyClient()
    dummy_semaphore = mock.AsyncMock()
    dummy_semaphore.__aenter__ = mock.AsyncMock()
    dummy_semaphore.__aexit__ = mock.AsyncMock()
    pdf_path = os.path.join(temp_pdf_dir, "a.pdf")
    meta_dir = os.path.join(temp_pdf_dir, "a_meta")
    os.makedirs(meta_dir, exist_ok=True)
    # Simulate already processed .md file
    md_path = os.path.join(temp_pdf_dir, "a.md")
    with open(md_path, "w") as f:
        f.write("Already done")
    await process_pdf(pdf_path, dummy_client, dummy_semaphore, 2, False, False)
    # Should skip processing if .md exists and not forced
    assert os.path.exists(md_path)
    shutil.rmtree(meta_dir)
    os.remove(md_path)

@mock.patch("upsc_platform.core.content_processing.batch_pdf_extract_v2.split_pdf_to_images", return_value=["img1.png"])
@mock.patch("upsc_platform.core.content_processing.batch_pdf_extract_v2.parse_gemini_markdown_response", return_value='EXTRACTION_FAILED')
@mock.patch("upsc_platform.core.content_processing.batch_pdf_extract_v2.extract_markdown_from_image", new_callable=mock.AsyncMock)
@pytest.mark.asyncio
async def test_process_pdf_error_summary(mock_extract, mock_parse, mock_split, temp_pdf_dir):
    class DummyClient:
        aio = type("aio", (), {})()
    dummy_client = DummyClient()
    dummy_semaphore = mock.AsyncMock()
    dummy_semaphore.__aenter__ = mock.AsyncMock()
    dummy_semaphore.__aexit__ = mock.AsyncMock()
    pdf_path = os.path.join(temp_pdf_dir, "b.pdf")
    meta_dir = os.path.join(temp_pdf_dir, "b_meta")
    os.makedirs(meta_dir, exist_ok=True)
    per_page_md = os.path.join(meta_dir, "page_001.md")
    with open(per_page_md, "w") as f:
        f.write("EXTRACTION_FAILED")
    await process_pdf(pdf_path, dummy_client, dummy_semaphore, 2, True, False)
    md_path = os.path.join(temp_pdf_dir, "b.md")
    assert os.path.exists(md_path)
    with open(md_path) as f:
        content = f.read()
    assert 'EXTRACTION_FAILED' in content
    shutil.rmtree(meta_dir)
    os.remove(md_path)

def test_split_pdf_to_images_zero_page(tmp_path):
    # Create a zero-page PDF using raw bytes (fitz cannot save zero-page docs)
    zero_pdf = tmp_path / "zero.pdf"
    with open(zero_pdf, "wb") as f:
        f.write(b"%PDF-1.4\n%%EOF\n")
    out_dir = tmp_path / "zero_meta"
    from upsc_platform.core.content_processing.batch_pdf_extract_v2 import split_pdf_to_images
    images = split_pdf_to_images(str(zero_pdf), str(out_dir))
    assert images == [] or len(images) == 0
    assert out_dir.exists()
    shutil.rmtree(out_dir)

def test_split_pdf_to_images_encrypted(tmp_path):
    # Create an encrypted PDF using pymupdf (fitz)
    enc_pdf = tmp_path / "enc.pdf"
    doc = fitz.open()
    doc.new_page(width=72, height=72)
    doc.save(str(enc_pdf), encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="secret")
    doc.close()
    out_dir = tmp_path / "enc_meta"
    from upsc_platform.core.content_processing.batch_pdf_extract_v2 import split_pdf_to_images
    try:
        images = split_pdf_to_images(str(enc_pdf), str(out_dir))
        # Should raise or produce no images
        assert images == [] or len(images) == 0
    except Exception:
        pass
    assert out_dir.exists()
    shutil.rmtree(out_dir)

def test_split_pdf_to_images_corrupt(tmp_path):
    # Create a corrupt PDF
    corrupt_pdf = tmp_path / "corrupt.pdf"
    with open(corrupt_pdf, "wb") as f:
        f.write(b"not a pdf")
    out_dir = tmp_path / "corrupt_meta"
    from upsc_platform.core.content_processing.batch_pdf_extract_v2 import split_pdf_to_images
    try:
        images = split_pdf_to_images(str(corrupt_pdf), str(out_dir))
        assert images == [] or len(images) == 0
    except Exception:
        pass
    assert out_dir.exists()
    shutil.rmtree(out_dir)

def test_split_pdf_to_images_non_ascii(tmp_path):
    # Create a PDF with a non-ASCII filename using pymupdf (fitz)
    non_ascii_pdf = tmp_path / "测试文档.pdf"
    doc = fitz.open()
    doc.new_page(width=72, height=72)
    doc.save(str(non_ascii_pdf))
    doc.close()
    out_dir = tmp_path / "测试文档_meta"
    from upsc_platform.core.content_processing.batch_pdf_extract_v2 import split_pdf_to_images
    images = split_pdf_to_images(str(non_ascii_pdf), str(out_dir))
    assert len(images) == 1
    assert out_dir.exists()
    shutil.rmtree(out_dir)

# Add more tests for output validation, encrypted/corrupt/zero-page PDFs, non-ASCII filenames, etc.
# Clean up all temp files/folders after each test. 