from py_smell_agents.graph import graph


def test_graph_runs():
    result = graph.invoke({"message": "teste"})
    assert result["message"] == "LangGraph OK: teste"
