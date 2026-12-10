# Context Acquisition

<!-- DRAFT for review. Diagram placeholders are marked [Diagram: ...]. -->

In the [previous article](../article-03/03-prompts-as-programs.md), Gyaan
learned how to *consume* context.

`ResearchPrompt` accepted a structured input:

``` python
@dataclass(frozen=True)
class ResearchPromptInput:
    question: str
    context: str | None = None
```

and placed that context in its own section, separate from the
application's instructions and the user's question.

But nothing in Gyaan could *produce* context.

The slot existed. It was always empty.

The article ended with a question:

**Where does that context come from?**

This article answers it, one boundary at a time.

------------------------------------------------------------------------

## Retrieval Is Not a Vector Database

The word *retrieval* arrives with a lot of luggage.

Embeddings. Vector databases. Chunking strategies. Rerankers. Hybrid
search. Frameworks that wire all of it together in ten lines.

Those tools solve real problems. But they also make it easy to skip the
question underneath them:

``` text
Given a question, which pieces of knowledge should the model see?
```

Strip away the infrastructure and retrieval is a function:

``` text
question -> relevant documents
```

That function can be implemented in many ways. Some are statistical.
Some are learned. Some are a few dozen lines of ordinary code.

Gyaan starts with the last kind.

Not because it is the best retriever. Because it is the smallest one
that lets us see the architecture.

------------------------------------------------------------------------

## Step 1: A Retriever You Can Reason About

The first commit introduced a `Document` value object and a
`DocumentRetriever`:

``` python
@dataclass(frozen=True)
class Document:
    identifier: str
    source_path: str
    content: str
```

``` python
class DocumentRetriever:
    def retrieve(self, question: str, limit: int | None = None) -> list[Document]:
        ...
```

The retriever is lexical. It lowercases the question, splits it into
words, drops common stop words, and looks for those words in each
document.

Documents are ranked by three rules, in order:

``` text
1. How many distinct question terms the document contains   (more is better)
2. How many times those terms appear in total               (more is better)
3. The document identifier                                  (alphabetical tie-breaker)
```

That third rule looks like a detail.

It is the most important line in the class.

It means that for the same question and the same documents, the
retriever returns **exactly the same documents in exactly the same
order**, every time.

No randomness. No floating-point similarity scores that shift between
library versions. No dependence on which documents happened to be
loaded first.

Retrieval is the first step that decides what the model will know.

If that step is not reproducible, nothing downstream can be.

[Diagram: question -> tokenize -> score each document -> sort by (distinct terms, occurrences, identifier) -> top N]

------------------------------------------------------------------------

## Step 2: Loading Is Not Retrieval

The first version of the retriever also knew how to read files. It had a
`from_directory()` method that walked the repository, opened Markdown
documents and built the collection it searched.

That worked. It also mixed two very different jobs.

Reading files is **I/O**:

``` text
- the directory might not exist
- a path might point outside the repository
- a file might not be valid UTF-8
- a symlink might lead somewhere unexpected
```

Ranking documents is **pure computation**:

``` text
- question in
- documents in
- ordered documents out
```

So the next commit separated them.

`gyaan.documents` now owns loading:

``` python
def load_documents(
    root_path: str | Path,
    paths: Sequence[str] = DEFAULT_KNOWLEDGE_PATHS,
) -> list[Document]:
    ...
```

and `DocumentRetriever` works strictly on an in-memory sequence of
`Document` objects. It never touches the filesystem.

This is the same move Article 03 made with prompts, applied to a new
responsibility:

> Keep the deterministic part of the system free of I/O, and push I/O to
> its edges.

The retriever can now be tested with three hand-written documents in a
list. No temporary directories, no fixtures on disk, no cleanup.

The loader can be tested for the things that actually go wrong with
files.

[Diagram: filesystem -> load_documents (validation, I/O) -> list[Document] -> DocumentRetriever (pure) -> ranked documents]

------------------------------------------------------------------------

## The Knowledge Base Is an Input Boundary

Loading also turned out to be a security boundary.

The knowledge Gyaan reads is not "whatever is in the folder". It is a
**curated list**:

``` python
DEFAULT_KNOWLEDGE_PATHS = (
    "docs/philosophy.md",
    "docs/adr/0001-first-principles.md",
    "docs/glossary.md",
    "docs/roadmap.md",
)
```

And every path is checked before it is read:

``` text
- it must be relative to the knowledge root
- it must not contain ".."
- after resolving symlinks, it must still be inside the root
- it must be a Markdown file
```

Why so strict for a research assistant reading its own docs?

Because whatever passes this boundary ends up in the prompt.

Article 03 argued that retrieved context is *data*, not *instructions*.
That distinction only means something if we control which data can
become context in the first place. A loader that follows any path it is
given is a loader that can be talked into reading anything.

Context acquisition decides what the model sees. That makes it part of
the application's trust boundary, not a convenience feature.

------------------------------------------------------------------------

## Step 3: Documents Are Not Context

A list of documents is not yet something we can give `ResearchPrompt`.

The prompt expects a string. A list of `Document` objects has to become
one. And *how* it becomes one is another set of decisions:

``` text
- Does the model know where each piece of information came from?
- What happens if the same document appears twice?
- What if the documents are longer than we can afford to send?
```

The third commit gave those decisions a home:

``` python
def assemble_context(
    documents: Sequence[Document],
    max_chars: int = DEFAULT_MAX_CONTEXT_CHARS,
) -> str | None:
    ...
```

`assemble_context()` does four things:

``` text
1. Labels every section with its source:   "Source: docs/philosophy.md"
2. Keeps the retriever's order
3. Drops duplicates
4. Stops at a character budget (6,000 by default)
```

The result looks like this:

``` text
Source: docs/philosophy.md

# Project Gyaan Philosophy
...

Source: docs/roadmap.md

# Project Gyaan Roadmap
...
```

The source labels matter more than they appear to.

Without them, the model receives anonymous text and the user receives an
answer with no way to check it. With them, the model can say *where* an
idea came from, and a reader can open the file and verify it.

Attribution is the beginning of an evidence trail.

And when there is nothing to say, `assemble_context()` returns `None`,
not an empty string. "No context" is a state the rest of the system can
recognize, not a blank section in the prompt.

[Diagram: ranked documents -> assemble_context (attribute, dedupe, budget) -> context string or None]

------------------------------------------------------------------------

## Step 4: The Flow Finally Connects

With retrieval and assembly in place, `GyaanApplication` can fill the
slot it has carried since Article 03:

``` python
class GyaanApplication:
    def __init__(
        self,
        model: ChatModel,
        prompt: ResearchPrompt,
        retriever: DocumentRetriever | None = None,
    ) -> None:
        ...

    def run(self, question: str) -> str:
        context: str | None = None
        if self._retriever is not None:
            documents = self._retriever.retrieve(question)
            context = assemble_context(documents)

        prompt_input = ResearchPromptInput(question=question, context=context)
        rendered_prompt = self._prompt.build(prompt_input)
        return self._model.generate(rendered_prompt)
```

The orchestration reads like the architecture:

``` text
question -> retrieve -> assemble -> prompt -> model -> answer
```

Two details are worth noticing.

The retriever is **optional**. A `GyaanApplication` without one behaves
exactly as it did in Article 03. Nothing about the earlier behavior had
to change to add this one.

And `ResearchPrompt` did not change at all. Article 03 decided *where*
context belongs before anyone knew *where* it would come from. That
decision is now paying off: the producer arrived and plugged into the
slot without touching the consumer.

[Diagram: the Article 03 architecture with the "missing piece: retrieval" box now filled in]

------------------------------------------------------------------------

## Step 5: Configuration Lives at the Edge

The last piece is deciding *whether* to use local knowledge at all.

That decision belongs to whoever starts the application, not to the
application itself. So it lives in `main.py`, where the model provider is
already chosen:

``` bash
gyaan "What makes a system AI-native?" --knowledge-path .
```

or

``` bash
export GYAAN_KNOWLEDGE_PATH=.
gyaan "What makes a system AI-native?"
```

`create_application()` loads the documents, builds a `DocumentRetriever`,
and hands it to `GyaanApplication`. Without a knowledge path, it builds
the application exactly as before.

`main.py` is the one place that knows about environment variables,
command-line flags and file paths. Everything below it receives plain
objects.

------------------------------------------------------------------------

## Seeing It Work

The Echo model from Article 02 is useful again here. It does not
generate anything; it returns the prompt it was given. That makes it a
window into exactly what Gyaan would send to a real model.

``` bash
GYAAN_PROVIDER=echo gyaan \
  "What architectural decisions has Project Gyaan made so far?" \
  --knowledge-path .
```

``` text
Echo: You are Gyaan, a research assistant.
Answer the following question clearly and accurately.

Context:
Source: docs/philosophy.md

# Project Gyaan Philosophy
...

Question:
What architectural decisions has Project Gyaan made so far?
```

And for a question the knowledge base cannot help with:

``` bash
GYAAN_PROVIDER=echo gyaan "Who won the 2022 World Cup?" --knowledge-path .
```

``` text
Echo: You are Gyaan, a research assistant.
Answer the following question clearly and accurately.

Question:
Who won the 2022 World Cup?
```

No matching documents, no context section. The prompt is exactly what it
was before retrieval existed.

------------------------------------------------------------------------

## An Honest Limitation

Look at the first example again.

The question asks about *architectural decisions*. Gyaan has a document
that exists precisely to record them: `docs/adr/0001-first-principles.md`.

It is not in the context.

Here is why. The retriever ranks the documents like this:

``` text
1. docs/philosophy.md                  (4,325 characters)
2. docs/glossary.md                    (3,947 characters)
3. docs/adr/0001-first-principles.md   (  365 characters)
```

The philosophy document fills most of the 6,000-character budget. The
glossary does not fit in what is left, so assembly stops. The ADR, which
would have fit easily, is never considered.

Two decisions combine to produce that result.

The retriever is lexical. It has no idea that "decisions" and "ADR" are
related. It counts words.

And `assemble_context()` *stops* at the first document that does not
fit, rather than skipping it and trying the next one. That was
deliberate: it guarantees the context never contains a lower-ranked
document while leaving out a higher-ranked one. The ranking is
respected, even when that costs us a useful document.

Is that the right trade-off? Possibly not. Skipping would have included
the ADR here. It would also make the context depend on document sizes in
ways that are harder to explain.

The important part is not which choice is correct.

It is that we **can see the choice at all**.

Every step that produced this result is deterministic, small and
testable. We can reproduce it, write a test for it, change one rule and
watch the outcome change. A retrieval stack hidden behind a framework
would have handed us the same answer with none of that visibility.

------------------------------------------------------------------------

## Deterministic Acquisition, Probabilistic Generation

Article 03 drew a line between deterministic components and
probabilistic ones.

This article moved a lot of new behavior to the deterministic side of
that line:

``` text
Deterministic                          Probabilistic
-------------                          -------------
load_documents                         ChatModel
DocumentRetriever
assemble_context
ResearchPrompt
```

Everything that decides *what the model sees* can be tested without a
model.

We can assert which documents a question retrieves. We can assert their
order. We can assert that a document outside the knowledge root is
rejected, that a symlink escaping the root is refused, that the budget is
respected to the character, and that a question with no matches leaves
the prompt untouched.

None of those tests needs OpenAI, Ollama, a network connection or a
budget for API calls.

The model is still the only component whose output we cannot predict.

But the input it receives is now entirely the application's
responsibility, and entirely verifiable.

------------------------------------------------------------------------

## Not Every Component Needs an Interface (Again)

There is one `DocumentRetriever`. It is concrete. There is no
`Retriever` protocol.

It would be easy to add one. Retrieval is the textbook example of a
component with many possible implementations: lexical, embedding-based,
hybrid, remote.

But Gyaan has one implementation, and it is deterministic and cheap to
use in tests. An interface today would describe a family of retrievers
that does not exist yet.

The rule from Article 03 still holds:

> Create a boundary when the system has a reason for that boundary to
> exist.

The day a second retriever arrives, perhaps one that knows "decisions"
and "ADR" are related, that reason will exist. The orchestration in
`GyaanApplication` will not need to change shape to accommodate it.

------------------------------------------------------------------------

## The Architecture So Far

``` text
                 User Question
                       |
                       v
                GyaanApplication
                       |
               +-------+--------+
               |                |
               v                |
        DocumentRetriever       |
               |                |
               v                |
        assemble_context        |
               |                |
               +-------+--------+
                       |
                       v
                 ResearchPrompt
                       |
                       v
                   ChatModel
                   /   |    \
               Echo  OpenAI  Ollama
```

Each box has one job:

``` text
load_documents      reads a curated, validated set of files
DocumentRetriever   ranks documents for a question, deterministically
assemble_context    turns documents into attributed, bounded context
ResearchPrompt      combines instructions, context and the question
ChatModel           generates
GyaanApplication    coordinates
```

[Diagram: final architecture, matching the text diagram above]

------------------------------------------------------------------------

## What We Deliberately Did Not Build

There is still:

-   no embeddings
-   no vector database
-   no chunking of documents
-   no reranker
-   no retrieval framework
-   no index that updates as files change
-   no retrieval over source code or articles (yet)
-   no `Retriever` interface

Each of those may earn its place later. Right now, each would make Gyaan
look more like a production RAG system while hiding the one idea this
stage is about:

``` text
Context is acquired by the application, deliberately, and every step of
that acquisition can be explained.
```

------------------------------------------------------------------------

## The Next Problem

Gyaan can now find knowledge, label where it came from, fit it into a
budget and hand it to the model.

But the limitation above raises a harder question than *where context
comes from*.

The ADR was the best document for that question, and it did not make it
in. We only noticed because we looked.

How would we notice the next time? How do we know whether the context
Gyaan acquires is the context it *should* acquire, and whether a change
to the retriever made things better or worse?

<!-- Owner: the roadmap's next item is "Runtime". If the next article
follows the roadmap, replace this teaser; if it goes to retrieval
quality / evaluation first, keep it. -->

This article established the principle:

> **The model answers the question, but the application decides what the
> model knows.**

The next step is learning to tell whether it decided well.
