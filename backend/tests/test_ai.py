from app.services.ai import _extract_json


def test_extract_json_from_plain_text():
    assert _extract_json('{"analysis":"a","suggestions":["b","c"]}') == {
        "analysis": "a",
        "suggestions": ["b", "c"],
    }


def test_extract_json_from_code_fence():
    text = '```json\n{"analysis":"分析","suggestions":["建议1","建议2"]}\n```'
    data = _extract_json(text)
    assert data is not None
    assert data["analysis"] == "分析"
    assert len(data["suggestions"]) == 2


def test_extract_json_from_surrounded_text():
    assert _extract_json('模型输出：{"ok": true} 以上。') == {"ok": True}


def test_extract_json_rejects_invalid_text():
    assert _extract_json("不是 JSON") is None
    assert _extract_json("") is None
