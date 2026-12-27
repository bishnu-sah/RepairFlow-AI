import sys

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]

BACKEND_DIR = PROJECT_ROOT / "backend"

sys.path.insert(
    0,
    str(BACKEND_DIR)
)


from app.graph.checkpointer import checkpoint_context


def main():

    print("Initializing PostgreSQL checkpoints...")

    with checkpoint_context() as checkpointer:

        print(
            "Checkpointer:",
            type(checkpointer).__name__
        )

        print(
            "PostgreSQL checkpoint initialization successful"
        )


if __name__ == "__main__":

    main()