"""测评模块测试：题型配比拆分。"""

from routes.quiz import _split_counts


def test_split_counts_total_matches():
    for total in (4, 5, 8, 10, 15):
        j, c, s = _split_counts(total)
        assert j + c + s == total


def test_split_counts_proportion():
    # 4 题：判断 1、选择 2、简答 1（配比 1/4、1/2、1/4）
    j, c, s = _split_counts(4)
    assert j == 1 and c == 2 and s == 1


def test_split_counts_zero_floor():
    # 1 题时也不会出现负的简答题数
    j, c, s = _split_counts(1)
    assert j + c + s == 1
    assert j >= 0 and c >= 0 and s >= 0
