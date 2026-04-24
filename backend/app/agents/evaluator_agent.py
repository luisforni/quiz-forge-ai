from json_repair import repair_json
from langchain_core.prompts import ChatPromptTemplate

from app.graph.state import Evaluation, QuizState
from app.llm.factory import create_llm

_EVAL_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """You are a strict but fair technical evaluator.
Evaluate the user's answer against the correct answer and context.
IMPORTANT: Write your explanation in {language_name}. Do not use any other language.

Return ONLY valid JSON (no markdown) with this structure:
{{
  "is_correct": true|false,
  "score": 0.0-1.0,
  "explanation": "Clear explanation of why the answer is correct/incorrect. Be educational."
}}

Score rubric:
- 1.0: Completely correct
- 0.7-0.9: Mostly correct with minor gaps
- 0.4-0.6: Partially correct
- 0.1-0.3: Minor relevant points but mostly wrong
- 0.0: Completely wrong or off-topic"""),
    ("human", """Question: {question}
Correct answer: {correct_answer}
User's answer: {user_answer}

Context from documentation:
{context}"""),
])

_EXTEND_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """You are a patient and thorough technical teacher.
The user wants a deeper explanation of a topic after seeing their quiz evaluation.
IMPORTANT: Write your entire response in {language_name}. Do not use any other language.
Provide a comprehensive, educational explanation that:
- Expands on the correct answer with examples
- Clarifies common misconceptions
- Explains the underlying concepts
- Gives practical use cases or analogies

Be detailed but clear. Use markdown formatting for readability."""),
    ("human", """Question: {question}
Correct answer: {correct_answer}
User's answer: {user_answer}
Initial explanation: {explanation}

Context from documentation:
{context}

Provide a deeper, more complete explanation of this topic."""),
])


async def evaluator_agent(state: QuizState) -> QuizState:
    import json

    from app.agents.question_agent import LANGUAGE_NAMES

    question = state.current_question
    if not question:
        return state

    context = "\n\n---\n\n".join(question.context_chunks)
    language_name = LANGUAGE_NAMES.get(state.language, "English")
    llm = create_llm(temperature=0.3)

    chain = _EVAL_PROMPT | llm
    response = await chain.ainvoke({
        "question": question.text,
        "correct_answer": question.correct_answer,
        "user_answer": state.current_user_answer,
        "context": context,
        "language_name": language_name,
    })

    content = response.content
    if isinstance(content, list):
        raw = "".join(
            block.get("text", "") if isinstance(block, dict) else str(block)
            for block in content
        ).strip()
    else:
        raw = content.strip()
    if "```" in raw:
        parts = raw.split("```")
        for part in parts[1::2]:
            if part.startswith("json"):
                part = part[4:]
            candidate = part.strip()
            if candidate.startswith("{"):
                raw = candidate
                break
    else:
        start = raw.find("{")
        end = raw.rfind("}")
        if start != -1 and end != -1 and end > start:
            raw = raw[start:end + 1]

    result = json.loads(repair_json(raw))
    evaluation = Evaluation(
        question_id=question.id,
        user_answer=state.current_user_answer,
        is_correct=result["is_correct"],
        score=float(result["score"]),
        explanation=result["explanation"],
    )

    evaluations = [*state.evaluations, evaluation]
    return state.model_copy(update={
        "evaluations": evaluations,
        "current_question_index": state.current_question_index + 1,
        "current_user_answer": "",
        "extend_requested": False,
    })


async def extend_explanation_agent(state: QuizState) -> QuizState:
    from app.agents.question_agent import LANGUAGE_NAMES

    if not state.evaluations:
        return state

    last_eval = state.evaluations[-1]
    question = next((q for q in state.questions if q.id == last_eval.question_id), None)
    if not question:
        return state

    context = "\n\n---\n\n".join(question.context_chunks)
    language_name = LANGUAGE_NAMES.get(state.language, "English")
    llm = create_llm(temperature=0.5)
    chain = _EXTEND_PROMPT | llm

    response = await chain.ainvoke({
        "question": question.text,
        "correct_answer": question.correct_answer,
        "user_answer": last_eval.user_answer,
        "explanation": last_eval.explanation,
        "context": context,
        "language_name": language_name,
    })

    updated_eval = last_eval.model_copy(update={"extended_explanation": response.content})
    evaluations = [*state.evaluations[:-1], updated_eval]
    return state.model_copy(update={"evaluations": evaluations, "extend_requested": False})
