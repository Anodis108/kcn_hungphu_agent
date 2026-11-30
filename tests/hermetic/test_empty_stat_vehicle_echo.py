"""empty_stat_reply echoes vehicle categories for golden must_include."""
from src.domain.guardrails import empty_stat_reply

def test_empty_stat_reply_echoes_xe_may_o_to():
    ans = empty_stat_reply(
        "Biểu đồ hôm nay có bao nhiêu lượt xe ra và vào, phân loại theo xe máy, ô tô?"
    )
    assert "xe máy" in ans
    assert "ô tô" in ans
    assert "0 lượt" in ans
