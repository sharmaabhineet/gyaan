from pathlib import Path
from unittest.mock import Mock

from gyaan.app import GyaanApplication
from gyaan.chat_model import ChatModel
from gyaan.context import assemble_context
from gyaan.documents import Document, load_documents
from gyaan.echo_model import EchoModel
from gyaan.research_prompt import ResearchPrompt, ResearchPromptInput
from gyaan.retrieval import DocumentRetriever


def test_application_sends_rendered_prompt_to_model() -> None:
    model = Mock(spec=ChatModel)
    prompt = ResearchPrompt()
    application = GyaanApplication(model, prompt)

    application.run("What makes a system AI-native?")

    model.generate.assert_called_once_with(
        prompt.build(ResearchPromptInput(question="What makes a system AI-native?"))
    )


def test_application_returns_the_models_response() -> None:
    model = Mock(spec=ChatModel)
    model.generate.return_value = "A generated response"
    application = GyaanApplication(model, ResearchPrompt())

    response = application.run("What makes a system AI-native?")

    assert response == "A generated response"


def test_application_includes_retrieved_context_in_rendered_prompt() -> None:
    model = Mock(spec=ChatModel)
    prompt = ResearchPrompt()
    adr_doc = Document(
        identifier="docs/adr/0001-first-principles.md",
        source_path="docs/adr/0001-first-principles.md",
        content=(
            "Project Gyaan will intentionally avoid AI orchestration "
            "frameworks in its core implementation."
        ),
    )
    retriever = DocumentRetriever([adr_doc])
    application = GyaanApplication(model, prompt, retriever)

    question = "Why does Gyaan avoid agent frameworks?"
    application.run(question)

    expected_context = assemble_context([adr_doc])
    expected_prompt = prompt.build(
        ResearchPromptInput(question=question, context=expected_context)
    )
    model.generate.assert_called_once_with(expected_prompt)


def test_application_orders_instructions_before_context_and_question() -> None:
    echo_model = EchoModel()
    prompt = ResearchPrompt()
    philosophy_doc = Document(
        identifier="docs/philosophy.md",
        source_path="docs/philosophy.md",
        content="We intentionally avoid hiding complexity behind frameworks.",
    )
    retriever = DocumentRetriever([philosophy_doc])
    application = GyaanApplication(echo_model, prompt, retriever)

    question = "Why does Gyaan avoid frameworks?"
    response = application.run(question)

    instructions_pos = response.index("You are Gyaan, a research assistant.")
    context_pos = response.index("Context:\nSource: docs/philosophy.md")
    question_pos = response.index(f"Question:\n{question}")

    assert instructions_pos < context_pos < question_pos


def test_application_omits_context_when_retrieval_finds_no_matches() -> None:
    model = Mock(spec=ChatModel)
    prompt = ResearchPrompt()
    philosophy_doc = Document(
        identifier="docs/philosophy.md",
        source_path="docs/philosophy.md",
        content="Gyaan builds AI-native systems from first principles.",
    )
    retriever = DocumentRetriever([philosophy_doc])
    application = GyaanApplication(model, prompt, retriever)

    question = "How does PostgreSQL replication work?"
    application.run(question)

    model.generate.assert_called_once_with(
        prompt.build(ResearchPromptInput(question=question, context=None))
    )


def test_application_acquires_context_from_repository_knowledge_collection() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    documents = load_documents(repo_root)
    retriever = DocumentRetriever(documents)
    application = GyaanApplication(EchoModel(), ResearchPrompt(), retriever)

    response = application.run("Why does Gyaan avoid agent frameworks?")

    assert "Source: docs/philosophy.md" in response
    assert "Source: docs/adr/0001-first-principles.md" in response
    assert (
        "Project Gyaan will intentionally avoid AI orchestration frameworks" in response
    )
