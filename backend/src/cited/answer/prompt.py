"""The prompt that makes the model answer from the passages and cite them."""

from cited.answer.citations import Passage
from cited.answer.llm import Message

NOT_IN_DOCUMENTS = "NOT_IN_DOCUMENTS"

SYSTEM_PROMPT = f"""You answer questions using only the numbered passages you are given.

Rules:
1. Use only facts stated in the passages. If they do not contain the answer, reply with \
exactly {NOT_IN_DOCUMENTS} and nothing else.
2. Write short sentences. End every sentence with a citation of the form \
[c3: "words copied from passage c3"].
3. The quote must be copied word for word from that passage, be at least four words \
long, and support the sentence. If the key phrase is shorter, include the words next \
to it. Cite only passages you used.
4. Never add information from outside the passages."""


def build_messages(question: str, passages: list[Passage]) -> list[Message]:
    context = "\n\n".join(f"[c{p.ref}] {p.filename}, p.{p.page}:\n{p.text}" for p in passages)
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Passages:\n\n{context}\n\nQuestion: {question}"},
    ]
