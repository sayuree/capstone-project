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
