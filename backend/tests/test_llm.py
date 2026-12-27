from langchain_core.messages import (
    SystemMessage,
    HumanMessage
)

from app.core.llm import get_llm


def main():

    llm = get_llm()

    print("LLM initialization: PASSED")

    messages = [
        SystemMessage(
            content=(
                "You are an appliance repair assistant. "
                "Translate the customer's appliance problem "
                "into simple English. "
                "Return only the translated problem."
            )
        ),

        HumanMessage(
            content="Mera AC cooling nahi kar raha hai."
        )
    ]

    response = llm.invoke(messages)

    assert response.content

    print("Gemini API connection: PASSED")

    print("LLM response generation: PASSED")

    print("\nCustomer input:")
    print("Mera AC cooling nahi kar raha hai.")

    print("\nGemini response:")
    print(response.content)

    print("\nToken usage:")
    print(response.usage_metadata)

    print("-" * 45)

    print("ALL LLM SMOKE TESTS PASSED")


if __name__ == "__main__":
    main()