from app.services.llm.client import parse_json_response


def test_parse_json_response_handles_fences_and_extra_text():
    assert parse_json_response('```json\n{"sufficient": true}\n```') == {"sufficient": True}
    assert parse_json_response('result: {"a": 1} done') == {"a": 1}
    assert parse_json_response("not json") is None
