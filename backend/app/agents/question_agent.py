import asyncio
import json
import logging

from json_repair import repair_json
from langchain_core.prompts import ChatPromptTemplate

logger = logging.getLogger(__name__)

from app.graph.state import KnowledgeMode, Question, QuizState
from app.llm.factory import create_llm

_PROMPT_SINGLE = ChatPromptTemplate.from_messages([
    ("system", """You are a technical flashcard creator. Generate ONE challenging question.

RULES:
- Test DEEP understanding, not surface facts
- Make it interview-worthy: trade-offs, real scenarios, common pitfalls
- AVOID trivial questions like "What is X?" or "Which language does X use?"
- PREFER questions like: "Why does X cause Y?", "When would you choose X over Y?", "What breaks if you do X?"

Write question and answer in {language_name}.
Return ONLY this JSON object — no markdown, no explanation, nothing else:
{{"text":"<challenging question here>","correct_answer":"<thorough answer here>","difficulty":"<easy|medium|hard>"}}"""),
    ("human", "{context_section}Topic: {topic_name}\n\nGenerate question #{question_num} of {total}. Output ONLY JSON starting with {{ and ending with }}. Nothing before or after."),
])

LANGUAGE_NAMES = {
    "en": "English", "es": "Spanish", "pt": "Portuguese",
    "de": "German",  "fr": "French",  "it": "Italian",
}


def _extract_json_object(raw: str) -> str:
    raw = raw.strip()
    if "```" in raw:
        parts = raw.split("```")
        for part in parts[1::2]:
            if part.startswith("json"):
                part = part[4:]
            candidate = part.strip()
            if candidate.startswith("{"):
                return candidate
    start = raw.find("{")
    end = raw.rfind("}")
    if start != -1 and end != -1 and end > start:
        return raw[start:end + 1]
    return raw


async def _rag_context(topic_id: str, k: int = 3) -> tuple[str, list[str]]:
    from app.rag.retriever import get_retriever
    retriever = get_retriever(topic_id=topic_id)
    docs = await asyncio.to_thread(retriever.retrieve, f"key concepts in {topic_id}", k=k)
    chunks = [doc.page_content for doc in docs]
    return "\n\n---\n\n".join(chunks), chunks


async def generate_single_question(state: QuizState, question_num: int) -> Question:
    language_name = LANGUAGE_NAMES.get(state.language, "English")
    mode: KnowledgeMode = state.knowledge_mode

    context_text = ""
    context_chunks: list[str] = []

    if mode in ("rag", "hybrid"):
        try:
            context_text, context_chunks = await _rag_context(state.topic_id, k=4)
        except Exception as exc:
            logger.warning("RAG context failed, falling back to direct: %s", exc)

    context_section = f"Context from documentation:\n{context_text}\n\n" if context_text else ""

    last_error: Exception = RuntimeError("No attempts made")
    for attempt in range(3):
        llm = create_llm(temperature=0.8 + attempt * 0.05)
        chain = _PROMPT_SINGLE | llm
        response = await chain.ainvoke({
            "topic_name": state.topic_name or state.topic_id,
            "question_num": question_num,
            "total": state.num_questions,
            "language_name": language_name,
            "context_section": context_section,
        })

        content = response.content
        if isinstance(content, list):
            raw = "".join(
                block.get("text", "") if isinstance(block, dict) else str(block)
                for block in content
            )
        else:
            raw = content
        logger.info("generate_single_question #%d attempt %d raw: %r", question_num, attempt + 1, raw[:200])

        try:
            candidate = _extract_json_object(raw)
            if not candidate:
                raise ValueError(f"No JSON object found in: {raw!r}")
            repaired = repair_json(candidate)
            if not repaired or repaired in ("null", "[]"):
                raise ValueError(f"Repair failed for: {candidate!r}")
            data = json.loads(repaired)
            if isinstance(data, list):
                data = data[0] if data else {}
            text = str(data.get("text") or "").strip()
            correct_answer = str(data.get("correct_answer") or "").strip()
            if not text or not correct_answer:
                raise ValueError(f"LLM returned incomplete question: text={text!r}, answer={correct_answer!r}")
            return Question(
                text=text,
                topic_id=state.topic_id,
                correct_answer=correct_answer,
                difficulty=data.get("difficulty", "medium"),
                context_chunks=context_chunks[:2],
            )
        except (ValueError, json.JSONDecodeError, KeyError) as exc:
            logger.warning("generate_single_question #%d attempt %d failed: %s", question_num, attempt + 1, exc)
            last_error = exc

    raise last_error


async def question_agent(state: QuizState) -> QuizState:
    questions: list[Question] = []
    for i in range(state.num_questions):
        q = await generate_single_question(state, i + 1)
        questions.append(q)
    return state.model_copy(update={"questions": questions})
