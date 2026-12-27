from datetime import datetime
from zoneinfo import ZoneInfo

from app.core.llm import get_llm

from app.schemas.agent_schema import CustomerDetails

from app.prompts.detail_prompt import detail_prompt


class ExtractionService:

    @staticmethod
    def extract_details(
        customer_input: str,
        current_intent: str = "unknown"
    ) -> CustomerDetails:

        if not customer_input.strip():
            raise ValueError("Customer input is required")

        current_date = datetime.now(
            ZoneInfo("Asia/Kolkata")
        ).date().isoformat()

        llm = get_llm()

        structured_llm = llm.with_structured_output(
            CustomerDetails
        )

        chain = detail_prompt | structured_llm

        result = chain.invoke({
            "customer_input": customer_input,
            "current_intent": current_intent,
            "current_date": current_date
        })

        if result is None:
            raise ValueError(
                "LLM returned no structured output"
            )

        return CustomerDetails.model_validate(result)