# Project Gyaan

> *"Knowledge begins with curiosity."*

**Gyaan** (ज्ञान, pronounced **"gyaan"**) is an AI-native research assistant built from first principles.

This repository accompanies the **AI-Native System Design** series, where we build Gyaan in public, one architectural decision at a time. Rather than hiding complexity behind frameworks, we explore the fundamental building blocks of AI-native systems: memory, planning, tool calling, workflows, observability, evaluation, and production reliability.

Every article, every commit, every release, and every design decision lives here.


## Start Here

1. [Introducing Project Gyaan](articles/00-introducing-gyaan.md)
2. [What Makes a System AI-Native?](articles/article-01/01-What-makes-system-ai-native.md)
3. [Building the First AI-Native System](articles/article-02/02-building-the-first-ai-native-system.md)
4. [Prompts as Programs](articles/article-03/03-prompts-as-programs.md)

## Project Foundations

- [Philosophy](docs/philosophy.md)
- [Roadmap](docs/roadmap.md)
- [Architecture Decisions](docs/adr/)
- [Glossary](docs/glossary.md)

## Current Status

Project Gyaan is in the implementation phase. The current system provides:

- A command-line application with a provider-independent `ChatModel` abstraction and implementations for Echo, OpenAI, and Ollama.
- Deterministic prompt construction via `ResearchPrompt`, which builds model input from application instructions, optional retrieved context, and the user's question.
- Deterministic context acquisition over a curated local collection of Markdown documents (`docs/philosophy.md`, `docs/adr/0001-first-principles.md`, `docs/glossary.md`, and `docs/roadmap.md`), supplying source-attributed knowledge to `ResearchPrompt`.

See the roadmap for what comes next.

## Architecture

The user's question is not the prompt sent to the model. When local knowledge retrieval is configured, `GyaanApplication` retrieves relevant documents for the question, assembles them into a bounded context string with explicit `Source:` attribution, and passes both the question and context to `ResearchPrompt` before invoking `ChatModel`:

```
                 User Question
                       |
                       v
                GyaanApplication
                       |
               +-------+--------+
               |                |
               v                |
        Context Retrieval       |
               |                |
               v                |
        Relevant Context        |
               |                |
               +-------+--------+
                       |
                       v
                 ResearchPrompt
                       |
                       v
                 Rendered Prompt
                       |
                       v
                   ChatModel
                   /   |    \
                  /    |     \
               Echo  OpenAI  Ollama
```

Each responsibility has a clear boundary:

- **Document loading (`gyaan.documents`)**: Loads a curated collection of repository Markdown documents into immutable `Document` value objects.
- **Retrieval (`gyaan.retrieval`)**: `DocumentRetriever` performs deterministic lexical matching over in-memory documents without model calls or filesystem access.
- **Context assembly (`gyaan.context`)**: `assemble_context()` formats matching documents with `Source: <path>` attribution, preserves deterministic rank order, removes duplicates, and enforces a character budget.
- **Prompt construction (`gyaan.research_prompt`)**: `ResearchPrompt` combines application instructions, optional contextual data, and the user's question.
- **Model capability (`gyaan.chat_model`)**: `ChatModel` executes generation against Echo, OpenAI, or Ollama.

### Current Retrieval Method and Limitations

`DocumentRetriever` implements deterministic lexical retrieval:

1. Normalizes query and document text to lowercase alphanumeric tokens and filters a small set of common English stop words.
2. Ranks matching documents primarily by the number of distinct query terms present in the document, secondarily by the total occurrences of those matched terms, and finally by document identifier as a deterministic tie-breaker.
3. Excludes documents with zero matching query terms and returns at most the top $K$ results (`default_limit=3`).

**Known limitations:**

- **Lexical matching only**: Because ranking relies on exact normalized token overlap, synonyms and paraphrases that do not share keywords with the source documents will not match.
- **Whole-document granularity**: The current curated Markdown documents are small enough to include directly within the context budget (`6000` characters). Larger documents will require passage-level chunking so a single file does not crowd out other sources.
- **Static local corpus**: Retrieval operates over an explicitly curated local Markdown collection rather than dynamic external sources.

## Running Gyaan

Install Gyaan into a virtual environment:

```bash
pip install -e ".[dev]"
```

Gyaan reads configuration from environment variables (see [`.env.example`](.env.example)). It does not load `.env` files automatically, so export these variables in your shell before running `gyaan`.

### Echo — default

- Works immediately.
- No LLM, API key, or local service required.
- It's a deterministic implementation of `ChatModel` that echoes the prompt back, which lets the CLI and architecture run without any AI infrastructure.

```bash
gyaan "What makes a system AI-native?"
```

### Enabling Local Repository Knowledge

Point Gyaan at the repository root using `--knowledge-path` or `GYAAN_KNOWLEDGE_PATH` to acquire relevant context from Gyaan's documentation before constructing the prompt:

```bash
gyaan --knowledge-path . "Why does Gyaan avoid agent frameworks?"
```

Or via environment variable:

```bash
export GYAAN_KNOWLEDGE_PATH=.
gyaan "Why does Gyaan avoid agent frameworks?"
```

With the default `echo` provider, Gyaan prints the complete rendered prompt — including application instructions, the retrieved `Source:` sections, and the question — without making an LLM call.

### OpenAI

- Requires an OpenAI API key and available credits.

```bash
export GYAAN_PROVIDER=openai
export GYAAN_MODEL=<openai-model-name>
export OPENAI_API_KEY=<your-openai-api-key>

gyaan "What makes a system AI-native?"
```

### Ollama — local LLM

Ollama lets you run Gyaan against a local LLM without an API key.

- Requires [Ollama](https://ollama.com/download) installed, with the service running. The desktop app manages this for you; if you're running Ollama headless, start it manually with `ollama serve`.
- Recommended quick-test model: `qwen3:0.6b`. It is a small model intended here to verify the Gyaan → Ollama integration, not as a recommendation for model quality.

Pull the model:

```bash
ollama pull qwen3:0.6b
```

Configure Gyaan:

```bash
export GYAAN_PROVIDER=ollama
export GYAAN_MODEL=qwen3:0.6b
```

Run:

```bash
gyaan "What makes a system AI-native?"
```

You can replace `qwen3:0.6b` with any Ollama model available on your system.
