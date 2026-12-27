from fastapi import Request, HTTPException


def get_graph(request: Request):

    graph = getattr(
        request.app.state,
        "graph",
        None
    )

    if graph is None:

        raise HTTPException(
            status_code=503,
            detail="Agent workflow is unavailable"
        )

    return graph