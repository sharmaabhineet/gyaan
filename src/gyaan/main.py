import argparse
import os
from collections.abc import Sequence
from pathlib import Path

from ollama import Client as OllamaClient
from openai import OpenAI

from gyaan.app import GyaanApplication
from gyaan.chat_model import ChatModel
from gyaan.documents import load_documents
from gyaan.echo_model import EchoModel
from gyaan.ollama_model import OllamaModel
from gyaan.openai_model import OpenAIModel
from gyaan.research_prompt import ResearchPrompt
from gyaan.retrieval import DocumentRetriever


def parse_args(args: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Ask Gyaan a question.",
    )

    parser.add_argument(
        "prompt",
        help="The prompt to send to the model.",
    )
    parser.add_argument(
        "--knowledge-path",
        default=None,
        help="Path to the local knowledge root directory.",
    )

    return parser.parse_args(args)


def create_application(
    knowledge_path: str | Path | None = None,
) -> GyaanApplication:
    provider = os.getenv("GYAAN_PROVIDER", "echo")

    model: ChatModel

    if provider == "echo":
        model = EchoModel()
    elif provider == "openai":
        client = OpenAI()
        model = OpenAIModel(
            client=client,
            model=os.environ["GYAAN_MODEL"],
        )
    elif provider == "ollama":
        ollama_client = OllamaClient()
        model = OllamaModel(
            client=ollama_client,
            model=os.environ["GYAAN_MODEL"],
        )
    else:
        raise ValueError(f"Unsupported model provider: {provider}")

    configured_knowledge_path: str | Path | None = (
        knowledge_path
        if knowledge_path is not None
        else os.getenv("GYAAN_KNOWLEDGE_PATH")
    )

    if configured_knowledge_path:
        documents = load_documents(configured_knowledge_path)
        retriever = DocumentRetriever(documents)
        return GyaanApplication(model, ResearchPrompt(), retriever)

    return GyaanApplication(model, ResearchPrompt())


def main(args: Sequence[str] | None = None) -> None:
    parsed_args = parse_args(args)
    if parsed_args.knowledge_path is not None:
        application = create_application(
            knowledge_path=parsed_args.knowledge_path,
        )
    else:
        application = create_application()

    response = application.run(parsed_args.prompt)

    print(response)


if __name__ == "__main__":
    main()
