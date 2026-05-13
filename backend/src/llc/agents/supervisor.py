from llc.state import LearnerState


def supervisor_node(state: LearnerState) -> dict:
    if state.get("current_topic") is None:
        return {"next_agent": "progress"}
    if state.get("lesson_content") is None:
        return {"next_agent": "content"}
    if state.get("quiz") is None:
        return {"next_agent": "quiz"}
    if state.get("quiz_results") is None:
        return {"next_agent": "end"}
    return {"next_agent": "progress"}
