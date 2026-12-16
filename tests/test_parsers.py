"""解析模块测试：纯文本格式提取。"""

from parsers import ext_to_type, extract_text


def test_ext_to_type():
    assert ext_to_type('a.pdf') == 'pdf'
    assert ext_to_type('a.docx') == 'docx'
    assert ext_to_type('a.MD') == 'md'
    assert ext_to_type('a.unknown') is None


def test_extract_text_txt(tmp_path):
    f = tmp_path / 't.txt'
    f.write_text('这是纯文本内容', encoding='utf-8')
    assert '纯文本内容' in extract_text(str(f), 'txt')


def test_extract_text_md(tmp_path):
    f = tmp_path / 't.md'
    f.write_text('# 标题\n正文内容', encoding='utf-8')
    assert '正文内容' in extract_text(str(f), 'md')


def test_extract_text_unsupported():
    try:
        extract_text('x.xyz', 'xyz')
        assert False, '应抛出 ValueError'
    except ValueError:
        pass
