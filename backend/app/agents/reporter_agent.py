from langchain_core.prompts import ChatPromptTemplate

from app.agents.question_agent import LANGUAGE_NAMES
from app.graph.state import QuizState
from app.llm.factory import create_llm

_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """You are a learning coach generating a session summary report.
Analyze the quiz results and provide:
1. Overall performance summary
2. Topics mastered (high scores)
3. Areas for improvement (low scores)
4. Specific study recommendations
5. Encouragement

IMPORTANT: Write your entire response in {language_name}. Do not use any other language.
Use markdown formatting. Be constructive and motivating."""),
    ("human", """Topic: {topic_id}
Total questions: {total}
Score: {score_percent:.1f}%

Question breakdown:
{breakdown}"""),
])


async def reporter_agent(state: QuizState) -> QuizState:
    breakdown = "\n".join(
        f"Q{i+1}: {'✓' if e.is_correct else '✗'} (score: {e.score:.1f}) — {e.explanation[:100]}..."
        for i, e in enumerate(state.evaluations)
    )

    language_name = LANGUAGE_NAMES.get(state.language, "English")
    llm = create_llm(temperature=0.6)
    chain = _PROMPT | llm

    response = await chain.ainvoke({
        "topic_id": state.topic_name or state.topic_id,
        "total": len(state.evaluations),
        "score_percent": state.score_percent,
        "breakdown": breakdown,
        "language_name": language_name,
    })

    return state.model_copy(update={"report": response.content})
