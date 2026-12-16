"""文本提取：支持 PDF / PPTX / DOCX / Markdown / TXT。

不支持 .doc / .ppt（2003 老二进制格式）与扫描版 PDF（无文字层，需 OCR）。
"""

import os

from pypdf import PdfReader
from docx import Document
from pptx import Presentation

# 扩展名 -> 类型
EXT_TO_TYPE = {
    '.pdf': 'pdf',
    '.docx': 'docx',
    '.pptx': 'pptx',
    '.md': 'md',
    '.markdown': 'md',
    '.txt': 'txt',
}

SUPPORTED_EXT = set(EXT_TO_TYPE.keys())


def extract_text(filepath, file_type):
    """按类型提取全文，返回字符串。"""
    if file_type in ('txt', 'md'):
        return _read_text(filepath)
    if file_type == 'pdf':
        return _read_pdf(filepath)
    if file_type == 'docx':
        return _read_docx(filepath)
    if file_type == 'pptx':
        return _read_pptx(filepath)
    raise ValueError('不支持的格式: ' + file_type)


def _read_text(filepath):
    with open(filepath, encoding='utf-8', errors='ignore') as f:
        return f.read()


def _read_pdf(filepath):
    reader = PdfReader(filepath)
    parts = []
    for page in reader.pages:
        parts.append(page.extract_text() or '')
    return '\n\n'.join(parts)


def _read_docx(filepath):
    doc = Document(filepath)
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            parts.append('\t'.join(cell.text for cell in row.cells))
    return '\n'.join(parts)


def _read_pptx(filepath):
    prs = Presentation(filepath)
    parts = []
    for slide in prs.slides:
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    parts.append(para.text)
    return '\n'.join(parts)


def ext_to_type(filename):
    ext = os.path.splitext(filename)[1].lower()
    return EXT_TO_TYPE.get(ext)
