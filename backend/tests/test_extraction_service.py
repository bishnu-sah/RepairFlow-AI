from app.services.extraction_service import (
    ExtractionService
)


def main():

    test_cases = [
        {
            "name": "Hindi customer extraction",
            "input": (
                "Haan appointment confirm hai. "
                "Mera AC cooling nahi kar raha hai. "
                "SBI Bank ke paas ghar hai. "
                "Kal subah 9 se 11 ke beech aa jaiye."
            ),
            "expected": {
                "intent": "confirm"
            }
        },
        {
            "name": "Customer changes decision",
            "input": (
                "Actually, I will not be home. "
                "Please cancel my appointment."
            ),
            "expected": {
                "intent": "cancel"
            }
        },
        {
            "name": "Unclear time preference",
            "input": "Come sometime after lunch, maybe.",
            "expected": {
                "preferred_slot": None
            }
        },
        {
            "name": "Urgent electrical issue",
            "input": (
                "There is a burning smell "
                "coming from my washing machine."
            ),
            "expected": {
                "urgency": "urgent",
                "requires_human": True
            }
        },
        {
            "name": "Customer pricing question",
            "input": "How much does AC repair cost?",
            "expected": {
                "intent": "question"
            }
        },
        {
            "name": "Customer opt-out",
            "input": "Do not call me again.",
            "expected": {
                "intent": "opt_out",
                "do_not_call": True
            }
        }
    ]

    passed = 0

    for case in test_cases:

        print("\n" + "=" * 45)

        print("Test:", case["name"])

        print("Input:", case["input"])

        result = ExtractionService.extract_details(
            customer_input=case["input"],
            current_intent="confirm"
        )

        data = result.model_dump()

        print("\nExtracted JSON:")

        print(result.model_dump_json(indent=4))

        for key, expected in case["expected"].items():

            assert data[key] == expected, (
                f"{key}: expected {expected}, "
                f"received {data[key]}"
            )

        passed += 1

        print("\nRESULT: PASSED")

    print("\n" + "=" * 45)

    print(f"TOTAL PASSED: {passed}/{len(test_cases)}")

    print("ALL EXTRACTION TESTS PASSED")


if __name__ == "__main__":
    main()