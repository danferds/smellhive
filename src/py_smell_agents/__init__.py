def main() -> None:
    from py_smell_agents.graph import graph

    print(graph.invoke({"message": "ambiente configurado"})["message"])
