import json
import re

from pathlib import Path

from langchain_core.documents import Document


PROJECT_ROOT = Path(__file__).resolve().parents[3]

KNOWLEDGE_DIR = (
    PROJECT_ROOT / "data" / "knowledge_base"
)


class KnowledgeLoader:

    @staticmethod
    def load_faq() -> list[Document]:

        file_path = KNOWLEDGE_DIR / "faq.md"

        content = file_path.read_text(
            encoding="utf-8"
        )

        sections = re.split(
            r"^##\s+",
            content,
            flags=re.MULTILINE
        )

        documents = []

        for index, section in enumerate(
            sections[1:], start=1
        ):

            lines = section.strip().splitlines()

            title = lines[0].strip()

            body = "\n".join(lines[1:]).strip()

            if not body:
                continue

            documents.append(
                Document(
                    page_content=f"{title}\n{body}",
                    metadata={
                        "document_id": f"FAQ-{index:03d}",
                        "source": "faq.md",
                        "category": "faq",
                        "title": title
                    }
                )
            )

        return documents

    @staticmethod
    def load_price_list() -> list[Document]:

        file_path = (
            KNOWLEDGE_DIR / "price_list.json"
        )

        data = json.loads(
            file_path.read_text(encoding="utf-8")
        )

        documents = []

        for service in data["services"]:

            content = (
                f"Appliance: {service['appliance']}\n"
                f"Service: {service['service_name']}\n"
                f"Price: INR {service['price']}\n"
                "Spare parts are charged separately."
            )

            documents.append(
                Document(
                    page_content=content,
                    metadata={
                        "document_id": service["service_id"],
                        "source": "price_list.json",
                        "category": "pricing",
                        "appliance": service["appliance"],
                        "service_name": service["service_name"],
                        "price": service["price"],
                        "currency": data["currency"]
                    }
                )
            )

        terms = "\n".join(data["terms"])

        documents.append(
            Document(
                page_content=f"Pricing terms:\n{terms}",
                metadata={
                    "document_id": "PRICE-TERMS",
                    "source": "price_list.json",
                    "category": "pricing_terms"
                }
            )
        )

        return documents

    @classmethod
    def load_all_documents(cls) -> list[Document]:

        documents = (
            cls.load_faq()
            + cls.load_price_list()
        )

        if not documents:
            raise ValueError(
                "Knowledge base contains no documents"
            )

        return documents