"""Grafo mínimo para validar o ambiente. Será substituído pelos agentes reais."""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph


class State(TypedDict):
    message: str


def echo(state: State) -> State:
    return {"message": f"LangGraph OK: {state['message']}"}


builder = StateGraph(State)
builder.add_node("echo", echo)
builder.add_edge(START, "echo")
builder.add_edge("echo", END)

graph = builder.compile()
