from pathlib import Path
from unittest.mock import Mock

import pytest

from gyaan.app import GyaanApplication
from gyaan.main import create_application, main, parse_args


def test_parse_args_returns_prompt() -> None:
    args = parse_args(["What makes a system AI-native?"])

    assert args.prompt == "What makes a system AI-native?"
    assert args.knowledge_path is None


def test_parse_args_returns_knowledge_path_when_provided() -> None:
    args = parse_args(
        ["--knowledge-path", ".", "Why does Gyaan avoid agent frameworks?"]
    )

    assert args.prompt == "Why does Gyaan avoid agent frameworks?"
    assert args.knowledge_path == "."


def test_main_prints_application_response(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    application = Mock(spec=GyaanApplication)
    application.run.return_value = "A model-generated response."

    monkeypatch.setattr(
        "gyaan.main.create_application",
        lambda: application,
    )

    main(["What makes a system AI-native?"])

    captured = capsys.readouterr()

    application.run.assert_called_once_with("What makes a system AI-native?")
    assert captured.out == "A model-generated response.\n"


def test_main_passes_knowledge_path_to_create_application(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    application = Mock(spec=GyaanApplication)
    application.run.return_value = "Contextual response."
    create_app_mock = Mock(return_value=application)

    monkeypatch.setattr(
        "gyaan.main.create_application",
        create_app_mock,
    )

    main(["--knowledge-path", ".", "Why does Gyaan avoid agent frameworks?"])

    captured = capsys.readouterr()

    create_app_mock.assert_called_once_with(knowledge_path=".")
    application.run.assert_called_once_with("Why does Gyaan avoid agent frameworks?")
    assert captured.out == "Contextual response.\n"


def test_create_application_uses_echo_model_by_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    echo_model = Mock()
    prompt = Mock()
    application = Mock()

    echo_model_factory = Mock(return_value=echo_model)
    prompt_factory = Mock(return_value=prompt)
    application_factory = Mock(return_value=application)

    monkeypatch.delenv("GYAAN_PROVIDER", raising=False)
    monkeypatch.delenv("GYAAN_KNOWLEDGE_PATH", raising=False)
    monkeypatch.setattr(
        "gyaan.main.EchoModel",
        echo_model_factory,
    )
    monkeypatch.setattr(
        "gyaan.main.ResearchPrompt",
        prompt_factory,
    )
    monkeypatch.setattr(
        "gyaan.main.GyaanApplication",
        application_factory,
    )

    result = create_application()

    echo_model_factory.assert_called_once_with()
    prompt_factory.assert_called_once_with()
    application_factory.assert_called_once_with(echo_model, prompt)
    assert result is application


def test_create_application_uses_openai_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GYAAN_PROVIDER", "openai")
    monkeypatch.setenv("GYAAN_MODEL", "test-model")
    monkeypatch.delenv("GYAAN_KNOWLEDGE_PATH", raising=False)

    client = Mock()
    openai_model = Mock()
    prompt = Mock()
    application = Mock()

    openai_client_factory = Mock(return_value=client)
    openai_model_factory = Mock(return_value=openai_model)
    prompt_factory = Mock(return_value=prompt)
    application_factory = Mock(return_value=application)

    monkeypatch.setattr(
        "gyaan.main.OpenAI",
        openai_client_factory,
    )
    monkeypatch.setattr(
        "gyaan.main.OpenAIModel",
        openai_model_factory,
    )
    monkeypatch.setattr(
        "gyaan.main.ResearchPrompt",
        prompt_factory,
    )
    monkeypatch.setattr(
        "gyaan.main.GyaanApplication",
        application_factory,
    )

    result = create_application()

    openai_client_factory.assert_called_once_with()
    openai_model_factory.assert_called_once_with(
        client=client,
        model="test-model",
    )
    application_factory.assert_called_once_with(openai_model, prompt)
    assert result is application


def test_create_application_uses_ollama_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GYAAN_PROVIDER", "ollama")
    monkeypatch.setenv("GYAAN_MODEL", "test-model")
    monkeypatch.delenv("GYAAN_KNOWLEDGE_PATH", raising=False)

    client = Mock()
    ollama_model = Mock()
    prompt = Mock()
    application = Mock()

    ollama_client_factory = Mock(return_value=client)
    ollama_model_factory = Mock(return_value=ollama_model)
    prompt_factory = Mock(return_value=prompt)
    application_factory = Mock(return_value=application)

    monkeypatch.setattr(
        "gyaan.main.OllamaClient",
        ollama_client_factory,
    )
    monkeypatch.setattr(
        "gyaan.main.OllamaModel",
        ollama_model_factory,
    )
    monkeypatch.setattr(
        "gyaan.main.ResearchPrompt",
        prompt_factory,
    )
    monkeypatch.setattr(
        "gyaan.main.GyaanApplication",
        application_factory,
    )

    result = create_application()

    ollama_client_factory.assert_called_once_with()
    ollama_model_factory.assert_called_once_with(
        client=client,
        model="test-model",
    )
    application_factory.assert_called_once_with(ollama_model, prompt)
    assert result is application


def test_create_application_configures_retriever_from_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GYAAN_PROVIDER", raising=False)
    monkeypatch.setenv("GYAAN_KNOWLEDGE_PATH", "/repo/root")

    echo_model = Mock()
    prompt = Mock()
    documents = [Mock()]
    retriever = Mock()
    application = Mock()

    load_documents_mock = Mock(return_value=documents)
    retriever_factory = Mock(return_value=retriever)
    application_factory = Mock(return_value=application)

    monkeypatch.setattr("gyaan.main.EchoModel", Mock(return_value=echo_model))
    monkeypatch.setattr("gyaan.main.ResearchPrompt", Mock(return_value=prompt))
    monkeypatch.setattr("gyaan.main.load_documents", load_documents_mock)
    monkeypatch.setattr("gyaan.main.DocumentRetriever", retriever_factory)
    monkeypatch.setattr("gyaan.main.GyaanApplication", application_factory)

    result = create_application()

    load_documents_mock.assert_called_once_with("/repo/root")
    retriever_factory.assert_called_once_with(documents)
    application_factory.assert_called_once_with(echo_model, prompt, retriever)
    assert result is application


def test_create_application_prefers_explicit_knowledge_path_over_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GYAAN_PROVIDER", raising=False)
    monkeypatch.setenv("GYAAN_KNOWLEDGE_PATH", "/env/root")

    load_documents_mock = Mock(return_value=[Mock()])

    monkeypatch.setattr("gyaan.main.EchoModel", Mock(return_value=Mock()))
    monkeypatch.setattr("gyaan.main.ResearchPrompt", Mock(return_value=Mock()))
    monkeypatch.setattr("gyaan.main.load_documents", load_documents_mock)
    monkeypatch.setattr("gyaan.main.DocumentRetriever", Mock(return_value=Mock()))
    monkeypatch.setattr("gyaan.main.GyaanApplication", Mock(return_value=Mock()))

    create_application(knowledge_path="/cli/root")

    load_documents_mock.assert_called_once_with("/cli/root")


def test_main_runs_end_to_end_with_echo_and_repository_knowledge(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    monkeypatch.delenv("GYAAN_PROVIDER", raising=False)
    monkeypatch.delenv("GYAAN_KNOWLEDGE_PATH", raising=False)

    main(
        [
            "--knowledge-path",
            str(repo_root),
            "Why does Gyaan avoid agent frameworks?",
        ]
    )

    captured = capsys.readouterr()

    assert captured.out.startswith("Echo: You are Gyaan, a research assistant.")
    assert "Context:\nSource: docs/philosophy.md" in captured.out
    assert "Source: docs/adr/0001-first-principles.md" in captured.out
    assert "Question:\nWhy does Gyaan avoid agent frameworks?" in captured.out


def test_create_application_rejects_unknown_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GYAAN_PROVIDER", "unknown")

    with pytest.raises(
        ValueError,
        match="Unsupported model provider: unknown",
    ):
        create_application()
