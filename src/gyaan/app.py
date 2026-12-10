from gyaan.chat_model import ChatModel
from gyaan.context import assemble_context
from gyaan.research_prompt import ResearchPrompt, ResearchPromptInput
from gyaan.retrieval import DocumentRetriever


class GyaanApplication:
    def __init__(
        self,
        model: ChatModel,
        prompt: ResearchPrompt,
        retriever: DocumentRetriever | None = None,
    ) -> None:
        self._model = model
        self._prompt = prompt
        self._retriever = retriever

    def run(self, question: str) -> str:
        context: str | None = None
        if self._retriever is not None:
            documents = self._retriever.retrieve(question)
            context = assemble_context(documents)

        prompt_input = ResearchPromptInput(
            question=question,
            context=context,
        )
        rendered_prompt = self._prompt.build(prompt_input)
        return self._model.generate(rendered_prompt)
