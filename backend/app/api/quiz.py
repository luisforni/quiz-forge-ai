import json
from typing import AsyncIterator, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.question_agent import LANGUAGE_NAMES, generate_single_question
from app.agents.reporter_agent import reporter_agent
from app.core.database import get_db
from app.graph.state import Evaluation, KnowledgeMode, QuizState
from app.models.session import QuizSession

router = APIRouter(prefix="/quiz", tags=["quiz"])


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


class SessionCreate(BaseModel):
    topic_id: str
    num_questions: int = 5
    knowledge_mode: KnowledgeMode = "hybrid"
    language: str = "en"


class SelfEvaluationSubmit(BaseModel):
    result: Literal["correct", "skip", "wrong"]


@router.post("/sessions", status_code=201)
async def create_session(body: SessionCreate, db: AsyncSession = Depends(get_db)):
    from app.models.topic import Topic as TopicModel
    topic_row = await db.get(TopicModel, body.topic_id)
    topic_name = topic_row.name if topic_row else body.topic_id

    state = QuizState(
        topic_id=body.topic_id,
        topic_name=topic_name,
        num_questions=body.num_questions,
        knowledge_mode=body.knowledge_mode,
        language=body.language,
    )

    session = QuizSession(
        id=state.session_id,
        topic_id=body.topic_id,
        num_questions=body.num_questions,
        state_json=state.model_dump_json(),
    )
    db.add(session)
    await db.commit()

    return {"session_id": state.session_id, "num_questions": body.num_questions}


@router.get("/sessions/{session_id}/next-question")
async def next_question(session_id: str, db: AsyncSession = Depends(get_db)):
    session = await db.get(QuizSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    state = QuizState.model_validate_json(session.state_json)

    if state.current_question_index < len(state.questions):
        q = state.questions[state.current_question_index]
        return {
            "question": {"id": q.id, "text": q.text, "difficulty": q.difficulty, "correct_answer": q.correct_answer},
            "question_num": state.current_question_index + 1,
            "total": state.num_questions,
            "is_finished": False,
        }

    if len(state.questions) >= state.num_questions:
        return {"question": None, "question_num": state.num_questions, "total": state.num_questions, "is_finished": True}

    question_num = len(state.questions) + 1
    try:
        q = await generate_single_question(state, question_num)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Question generation failed: {exc}") from exc

    state = state.model_copy(update={"questions": [*state.questions, q]})
    session.state_json = state.model_dump_json()
    await db.commit()

    return {
        "question": {"id": q.id, "text": q.text, "difficulty": q.difficulty, "correct_answer": q.correct_answer},
        "question_num": question_num,
        "total": state.num_questions,
        "is_finished": False,
    }


@router.get("/sessions/{session_id}")
async def get_session(session_id: str, db: AsyncSession = Depends(get_db)):
    session = await db.get(QuizSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    state = QuizState.model_validate_json(session.state_json)
    return {
        "session_id": session.id,
        "topic_id": session.topic_id,
        "completed": session.completed,
        "score_percent": session.score_percent,
        "current_question_index": state.current_question_index,
        "num_questions": state.num_questions,
    }


@router.post("/sessions/{session_id}/self-evaluate")
async def self_evaluate(session_id: str, body: SelfEvaluationSubmit, db: AsyncSession = Depends(get_db)):
    session = await db.get(QuizSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    state = QuizState.model_validate_json(session.state_json)
    question = state.current_question
    if not question:
        raise HTTPException(status_code=400, detail="No current question or session already finished")

    score_map: dict[str, float] = {"correct": 1.0, "skip": 0.5, "wrong": 0.0}
    evaluation = Evaluation(
        question_id=question.id,
        user_answer=body.result,
        is_correct=body.result == "correct",
        score=score_map[body.result],
        explanation="",
    )

    state = state.model_copy(update={
        "evaluations": [*state.evaluations, evaluation],
        "current_question_index": state.current_question_index + 1,
    })

    if state.is_finished:
        try:
            state = await reporter_agent(state)
        except BaseException:
            pass

    session.state_json = state.model_dump_json()
    session.score_percent = state.score_percent
    session.completed = state.is_finished
    await db.commit()

    return {
        "is_finished": state.is_finished,
        "score_percent": state.score_percent,
        "report": state.report if state.is_finished else None,
    }


@router.get("/sessions/{session_id}/extend")
async def extend_explanation(
    session_id: str,
    question_id: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    session = await db.get(QuizSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    state = QuizState.model_validate_json(session.state_json)

    if question_id:
        question = next((q for q in state.questions if q.id == question_id), None)
    elif state.evaluations:
        last_eval = state.evaluations[-1]
        question = next((q for q in state.questions if q.id == last_eval.question_id), None)
    else:
        question = state.current_question

    if not question:
        raise HTTPException(status_code=404, detail="Question not found")

    async def token_stream() -> AsyncIterator[str]:
        from langchain_core.prompts import ChatPromptTemplate

        from app.llm.factory import create_llm

        language_name = LANGUAGE_NAMES.get(state.language, "English")
        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a patient and thorough technical teacher.
Provide a comprehensive, educational deep-dive on this topic.
Include: key concepts, examples, common misconceptions, practical use cases, and analogies.
IMPORTANT: Write your entire response in {language_name}. Do not use any other language.
Use markdown formatting with headers and code blocks where relevant."""),
            ("human", """Topic question: {question}

Correct answer: {correct_answer}

Context (if available):
{context}

Give a thorough, educational explanation of this topic."""),
        ])

        context = "\n\n---\n\n".join(question.context_chunks) if question.context_chunks else "(no additional context)"
        llm = create_llm(temperature=0.5, streaming=True)
        chain = prompt | llm

        yield _sse("start", {"session_id": session_id})
        async for chunk in chain.astream({
            "question": question.text,
            "correct_answer": question.correct_answer,
            "context": context,
            "language_name": language_name,
        }):
            if hasattr(chunk, "content") and chunk.content:
                yield _sse("token", {"text": chunk.content})

        yield _sse("done", {"session_id": session_id})

    return StreamingResponse(token_stream(), media_type="text/event-stream")


@router.get("/sessions/{session_id}/report")
async def get_report(session_id: str, db: AsyncSession = Depends(get_db)):
    session = await db.get(QuizSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    state = QuizState.model_validate_json(session.state_json)
    return {"report": state.report, "score_percent": state.score_percent}
