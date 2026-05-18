from llc.agents.supervisor import supervisor_node


def test_routes_to_progress_when_no_topic(empty_state):
    assert supervisor_node(empty_state) == {"next_agent": "progress"}


def test_routes_to_content_after_topic_chosen(empty_state):
    empty_state["current_topic"] = "ser vs estar"
    assert supervisor_node(empty_state) == {"next_agent": "content"}


def test_routes_to_quiz_after_lesson(empty_state):
    empty_state["current_topic"] = "ser vs estar"
    empty_state["lesson_content"] = "..."
    assert supervisor_node(empty_state) == {"next_agent": "quiz"}


def test_ends_after_quiz_when_no_results(empty_state):
    empty_state["current_topic"] = "ser vs estar"
    empty_state["lesson_content"] = "..."
    empty_state["quiz"] = [{"question": "Q", "choices": ["a", "b", "c", "d"],
                            "answer_index": 0, "explanation": "e", "source_doc_ids": []}]
    assert supervisor_node(empty_state) == {"next_agent": "end"}


def test_routes_to_progress_when_quiz_results_arrive(empty_state):
    empty_state["current_topic"] = "ser vs estar"
    empty_state["lesson_content"] = "..."
    empty_state["quiz"] = [{"question": "Q", "choices": ["a", "b", "c", "d"],
                            "answer_index": 0, "explanation": "e", "source_doc_ids": []}]
    empty_state["quiz_results"] = {"score": 1, "total": 1, "percentage": 1.0, "items": []}
    assert supervisor_node(empty_state) == {"next_agent": "progress"}


def test_halts_when_graded_phase_set(empty_state):
    # After grading, progress sets graded_phase=True so the UI can render the
    # graded quiz before /api/next advances.
    empty_state["current_topic"] = "ser vs estar"
    empty_state["lesson_content"] = "..."
    empty_state["quiz"] = [{"question": "Q", "choices": ["a", "b", "c", "d"],
                            "answer_index": 0, "explanation": "e", "source_doc_ids": []}]
    empty_state["quiz_results"] = {"score": 1, "total": 1, "percentage": 1.0, "items": []}
    empty_state["graded_phase"] = True
    assert supervisor_node(empty_state) == {"next_agent": "end"}
