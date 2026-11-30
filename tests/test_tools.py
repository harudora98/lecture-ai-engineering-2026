"""ツールのテスト（LLMもAPIキーも使わない）。"""

import json

from app import tools


def test_glossary_ids_are_unique_and_related_links_exist():
    terms = tools.load_glossary()
    ids = [t["id"] for t in terms]
    assert len(ids) == len(set(ids))
    for t in terms:
        for r in t["related"]:
            assert r in ids, f"{t['id']} の related に存在しない id: {r}"


def test_search_finds_term_by_name_and_alias():
    for query in ["LoRA", "lora", "Low-Rank Adaptation"]:
        hits = json.loads(tools.search_glossary(query))
        assert hits[0]["term"] == "LoRA", query


def test_search_finds_course_specific_term():
    hits = json.loads(tools.search_glossary("lecNN-start"))
    assert hits[0]["term"] == "lecNN-start タグ"


def test_search_limits_number_of_results():
    hits = json.loads(tools.search_glossary("エージェント"))
    assert 1 <= len(hits) <= tools.MAX_RESULTS


def test_search_reports_not_found():
    assert "見つかりませんでした" in tools.search_glossary("存在しない用語xyz")


def test_lecture_summary():
    assert "エージェント" in tools.get_lecture_summary(3)
    assert "まだありません" in tools.get_lecture_summary(99)


def test_default_question_of_lecture1_is_answerable_from_glossary():
    """第1回の既定の質問（app.ask）は、第3回のエージェントが用語集で正しく答えられること。"""
    from app.ask import DEFAULT_QUESTION

    assert "3レベル" in DEFAULT_QUESTION
    hits = json.loads(tools.search_glossary("3レベル"))
    assert hits[0]["term"] == "宿題の3レベル"



def test_make_quiz_returns_question_for_existing_lecture():
    quiz = json.loads(tools.make_quiz(2))
    assert "question" in quiz and "answer" in quiz
    assert quiz["question"] and quiz["answer"]
    terms = [e for e in tools.load_glossary() if e["lecture"] == 2]
    assert any(e["term"] in quiz["question"] and e["definition"] == quiz["answer"] for e in terms)


def test_make_quiz_returns_clear_message_for_missing_lecture():
    for lecture in (0, 5, 99):
        message = tools.make_quiz(lecture)
        assert "用語集にありません" in message
        assert f"第{lecture}回" in message
        assert "第2回" in message  # 作れる回の案内


def test_save_learning_log_writes_file(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, "LOG_DIR", tmp_path)
    message = tools.save_learning_log("LoRA", "形式は学習できる")
    assert "保存しました" in message
    files = list(tmp_path.glob("*.json"))
    assert len(files) == 1
    data = json.loads(files[0].read_text(encoding="utf-8"))
    assert data["topic"] == "LoRA"
    assert data["note"] == "形式は学習できる"
