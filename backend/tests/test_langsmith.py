import os

from app.core.observability import configure_langsmith


if not configure_langsmith():
    raise RuntimeError("LangSmith configuration failed")


from langsmith import traceable
from langsmith import Client


@traceable(
    name="RepairFlow-LangSmith-Smoke-Test",
    run_type="chain",
    tags=["repairflow", "smoke-test"]
)
def test_connection():

    return {
        "application": "RepairFlow AI",
        "status": "success",
        "message": "LangSmith tracing is working"
    }


def main():

    print(
        "Tracing:",
        os.getenv("LANGSMITH_TRACING")
    )

    print(
        "Project:",
        os.getenv("LANGSMITH_PROJECT")
    )

    print(
        "Endpoint:",
        os.getenv("LANGSMITH_ENDPOINT")
    )

    result = test_connection()

    print("Result:", result)

    Client().flush()

    print("Trace submission completed")

    print("Check your LangSmith dashboard")


if __name__ == "__main__":

    main()