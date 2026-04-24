"use client";

import { useEffect, useRef, useState, type ReactNode, type FormEvent } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { ChevronRight, RotateCcw, Sparkles, Brain, Database, Blend, CheckCircle, XCircle, MinusCircle } from "lucide-react";
import { cn } from "@/lib/utils";
import {
  createSession, getNextQuestion, selfEvaluate, extendExplanation,
  getTopics, type Question, type Topic,
} from "@/lib/api";
import { useLanguage } from "@/context/language";
import type { TranslationKey } from "@/lib/i18n";

type Phase = "setup" | "loading" | "flashcard" | "finished";
type CardPhase = "question" | "answer";
type SelfResult = "correct" | "skip" | "wrong";
type KnowledgeMode = "hybrid" | "direct" | "rag";

interface Mode { value: KnowledgeMode; label: string; desc: string; icon: ReactNode }

function getModes(t: (k: TranslationKey) => string): Mode[] {
  return [
    { value: "hybrid", label: t("quiz.mode.hybrid"), desc: t("quiz.mode.hybrid.desc"), icon: <Blend size={16} /> },
    { value: "direct", label: t("quiz.mode.direct"), desc: t("quiz.mode.direct.desc"), icon: <Brain size={16} /> },
    { value: "rag",    label: t("quiz.mode.rag"),    desc: t("quiz.mode.rag.desc"),    icon: <Database size={16} /> },
  ];
}

export default function QuizPage() {
  const { t, lang } = useLanguage();
  const modes = getModes(t);

  const [topics, setTopics] = useState<Topic[]>([]);
  const [selectedTopic, setSelectedTopic] = useState("");
  const [numQuestions, setNumQuestions] = useState(5);
  const [knowledgeMode, setKnowledgeMode] = useState<KnowledgeMode>("hybrid");

  const [phase, setPhase] = useState<Phase>("setup");
  const [sessionId, setSessionId] = useState("");
  const [total, setTotal] = useState(0);
  const [questionNum, setQuestionNum] = useState(0);
  const [currentQuestion, setCurrentQuestion] = useState<Question | null>(null);
  const [cardPhase, setCardPhase] = useState<CardPhase>("question");

  const [scores, setScores] = useState({ correct: 0, skip: 0, wrong: 0 });

  const [extendedText, setExtendedText] = useState("");
  const [isExtending, setIsExtending] = useState(false);
  const [isMarking, setIsMarking] = useState(false);
  const esRef = useRef<EventSource | null>(null);

  const [report, setReport] = useState<string | null>(null);
  const [scorePercent, setScorePercent] = useState(0);

  useEffect(() => { getTopics().then(setTopics); }, []);

  const progress = total > 0 ? Math.round(((questionNum - 1) / total) * 100) : 0;

  async function fetchNextQuestion(sid: string) {
    setCardPhase("question");
    setExtendedText("");
    setPhase("loading");
    try {
      const res = await getNextQuestion(sid);
      if (res.is_finished || !res.question) {
        setPhase("finished");
        return;
      }
      setCurrentQuestion(res.question);
      setQuestionNum(res.question_num);
      setTotal(res.total);
      setPhase("flashcard");
    } catch (err) {
      alert(err instanceof Error ? err.message : t("quiz.error"));
      setPhase("setup");
    }
  }

  async function handleStart(e: FormEvent) {
    e.preventDefault();
    if (!selectedTopic) return;
    setPhase("loading");
    setScores({ correct: 0, skip: 0, wrong: 0 });
    setReport(null);
    setScorePercent(0);
    try {
      const session = await createSession(selectedTopic, numQuestions, knowledgeMode, lang);
      setSessionId(session.session_id);
      await fetchNextQuestion(session.session_id);
    } catch (err) {
      setPhase("setup");
      alert(err instanceof Error ? err.message : t("quiz.error"));
    }
  }

  function revealAnswer() {
    if (cardPhase === "question") setCardPhase("answer");
  }

  function closeEventSource() {
    if (esRef.current) { esRef.current.close(); esRef.current = null; }
    setIsExtending(false);
  }

  function handleDeepen() {
    if (isExtending || !currentQuestion) return;
    setIsExtending(true);
    setExtendedText("");
    const es = extendExplanation(sessionId, currentQuestion.id);
    esRef.current = es;
    es.addEventListener("token", (e) => {
      const data = JSON.parse(e.data);
      setExtendedText((prev: string) => prev + data.text);
    });
    es.addEventListener("done", () => { esRef.current = null; setIsExtending(false); });
    es.onerror = () => { esRef.current = null; setIsExtending(false); };
  }

  async function handleMark(result: SelfResult) {
    if (isMarking) return;
    closeEventSource();
    setIsMarking(true);
    setScores((prev: typeof scores) => ({
      ...prev,
      correct: result === "correct" ? prev.correct + 1 : prev.correct,
      skip:    result === "skip"    ? prev.skip + 1    : prev.skip,
      wrong:   result === "wrong"   ? prev.wrong + 1   : prev.wrong,
    }));
    try {
      const res = await selfEvaluate(sessionId, result);
      if (res.is_finished) {
        setReport(res.report);
        setScorePercent(res.score_percent);
        setPhase("finished");
      } else {
        await fetchNextQuestion(sessionId);
      }
    } catch (err) {
      alert(err instanceof Error ? err.message : t("quiz.error"));
      setPhase("setup");
    } finally {
      setIsMarking(false);
    }
  }

  function handleRestart() {
    setPhase("setup");
    setSessionId("");
    setCurrentQuestion(null);
    setQuestionNum(0);
    setTotal(0);
    setCardPhase("question");
    setScores({ correct: 0, skip: 0, wrong: 0 });
    setExtendedText("");
    setReport(null);
    setScorePercent(0);
  }


  if (phase === "setup") {
    return (
      <div className="flex flex-col gap-8">
        <h1 className="text-3xl font-bold">{t("quiz.title")}</h1>
        <form onSubmit={handleStart} className="flex flex-col gap-5 max-w-md">
          <div>
            <label className="text-sm text-gray-400 mb-1 block">{t("quiz.topic")}</label>
            <select
              className="w-full rounded-lg bg-gray-800 border border-gray-600 px-4 py-2 text-sm outline-none focus:border-blue-500"
              value={selectedTopic}
              onChange={(e) => setSelectedTopic(e.target.value)}
              required
            >
              <option value="">{t("quiz.topic.placeholder")}</option>
              {topics.map((tp) => <option key={tp.id} value={tp.id}>{tp.name}</option>)}
            </select>
          </div>

          <div>
            <label className="text-sm text-gray-400 mb-2 block">{t("quiz.source")}</label>
            <div className="flex flex-col gap-2">
              {modes.map((mode) => (
                <button key={mode.value} type="button" onClick={() => setKnowledgeMode(mode.value)}
                  className={cn(
                    "flex items-center gap-3 rounded-lg border px-4 py-3 text-left transition-all",
                    knowledgeMode === mode.value
                      ? "border-blue-500 bg-blue-900/20 text-white"
                      : "border-gray-700 text-gray-400 hover:border-gray-500 hover:text-gray-200"
                  )}>
                  <span className={cn(knowledgeMode === mode.value ? "text-blue-400" : "")}>{mode.icon}</span>
                  <div>
                    <p className="text-sm font-medium leading-none mb-0.5">{mode.label}</p>
                    <p className="text-xs text-gray-500">{mode.desc}</p>
                  </div>
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="text-sm text-gray-400 mb-1 block">{t("quiz.num_questions")}</label>
            <input type="number" min={1} max={20}
              className="w-full rounded-lg bg-gray-800 border border-gray-600 px-4 py-2 text-sm outline-none focus:border-blue-500"
              value={numQuestions} onChange={(e) => setNumQuestions(Number(e.target.value))} />
          </div>

          <button type="submit" disabled={!selectedTopic}
            className="flex items-center gap-2 justify-center rounded-lg bg-green-600 hover:bg-green-500 disabled:opacity-50 px-4 py-2.5 font-medium transition-colors">
            <ChevronRight size={18} /> {t("quiz.start")}
          </button>
        </form>
      </div>
    );
  }


  if (phase === "loading") {
    return (
      <div className="flex flex-col items-center gap-4 py-20 text-gray-400">
        <div className="w-8 h-8 border-2 border-gray-600 border-t-blue-500 rounded-full animate-spin" />
        <p>{t("quiz.loading")}…</p>
      </div>
    );
  }


  if (phase === "flashcard" && currentQuestion) {
    const topicName = topics.find((tp) => tp.id === selectedTopic)?.name ?? selectedTopic;
    return (
      <div className="flex flex-col gap-5 max-w-2xl mx-auto w-full">

        <div className="flex items-center gap-2">
          <span className="text-xs font-mono text-gray-500 uppercase tracking-widest">{t("quiz.topic")}</span>
          <span className="text-sm font-semibold text-white">{topicName}</span>
        </div>

        <div>
          <div className="flex justify-between text-xs text-gray-500 font-mono mb-1.5">
            <span>{t("quiz.card_front")} {questionNum} / {total}</span>
            <span>{progress}%</span>
          </div>
          <div className="h-1 bg-gray-800 rounded-full overflow-hidden">
            <div className="h-full bg-gradient-to-r from-green-500 to-blue-500 rounded-full transition-all duration-500"
              style={{ width: `${progress}%` }} />
          </div>
        </div>

        <div className="flex gap-4 text-xs font-mono">
          <span className="flex items-center gap-1.5 text-green-400">
            <span className="w-2 h-2 rounded-full bg-green-400" />{scores.correct} {t("quiz.knew")}
          </span>
          <span className="flex items-center gap-1.5 text-yellow-400">
            <span className="w-2 h-2 rounded-full bg-yellow-400" />{scores.skip} {t("quiz.reviewed")}
          </span>
          <span className="flex items-center gap-1.5 text-red-400">
            <span className="w-2 h-2 rounded-full bg-red-400" />{scores.wrong} {t("quiz.didnt_know")}
          </span>
        </div>

        <div onClick={revealAnswer}
          className={cn(
            "rounded-2xl border p-8 flex flex-col gap-4 min-h-[220px] transition-all duration-300",
            cardPhase === "question"
              ? "border-gray-700 bg-gray-900 cursor-pointer hover:border-gray-500 hover:shadow-lg hover:shadow-black/30"
              : "border-blue-800/50 bg-gray-900 cursor-default"
          )}>
          <div className="flex items-center justify-between">
            <span className="text-xs font-mono text-blue-400 uppercase tracking-widest">
              {cardPhase === "question" ? t("quiz.card_front") : t("quiz.card_back")}
            </span>
            <DifficultyBadge difficulty={currentQuestion.difficulty} />
          </div>

          <p className="text-lg font-semibold leading-relaxed">{currentQuestion.text}</p>

          {cardPhase === "answer" && (
            <div className="pt-4 border-t border-gray-700 flex flex-col gap-4">
              <div className="text-gray-300 leading-relaxed text-sm">
                {currentQuestion.correct_answer}
              </div>
              {(extendedText || isExtending) && (
                <div className="rounded-xl border border-purple-800/60 bg-purple-950/20 p-4">
                  <div className="flex items-center gap-2 mb-2 text-purple-300 text-xs font-semibold uppercase tracking-wide">
                    <Sparkles size={13} /> {t("quiz.deep_explanation")}
                  </div>
                  <div className="text-sm text-gray-300 prose prose-invert prose-sm max-w-none">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>{extendedText}</ReactMarkdown>
                    {isExtending && <span className="inline-block w-1.5 h-4 bg-purple-400 animate-pulse ml-1 align-middle" />}
                  </div>
                </div>
              )}
            </div>
          )}

          {cardPhase === "question" && (
            <p className="mt-auto text-xs text-gray-600 self-end">{t("quiz.reveal")} →</p>
          )}
        </div>

        {cardPhase === "question" ? (
          <button onClick={revealAnswer}
            className="w-full rounded-xl border border-blue-600 text-blue-300 hover:bg-blue-900/30 py-3 text-sm font-semibold transition-colors">
            {t("quiz.reveal")}
          </button>
        ) : (
          <div className="flex flex-col gap-3">
            {!extendedText && (
              <button onClick={handleDeepen} disabled={isExtending}
                className="flex items-center justify-center gap-2 rounded-xl border border-purple-700/60 text-purple-300 hover:bg-purple-900/20 disabled:opacity-50 py-2.5 text-sm font-medium transition-colors">
                {isExtending
                  ? <><div className="w-3.5 h-3.5 border border-purple-400 border-t-transparent rounded-full animate-spin" />{t("quiz.deepening")}</>
                  : <><Sparkles size={14} />{t("quiz.deepen")}</>}
              </button>
            )}
            <div className="grid grid-cols-3 gap-3">
              <button onClick={() => handleMark("correct")} disabled={isMarking}
                className="flex flex-col items-center gap-1.5 rounded-xl border border-green-700/60 bg-green-900/10 hover:bg-green-900/30 text-green-400 py-3 text-sm font-semibold transition-colors disabled:opacity-40 disabled:cursor-not-allowed">
                <CheckCircle size={20} />{t("quiz.know")}
              </button>
              <button onClick={() => handleMark("skip")} disabled={isMarking}
                className="flex flex-col items-center gap-1.5 rounded-xl border border-yellow-700/60 bg-yellow-900/10 hover:bg-yellow-900/30 text-yellow-400 py-3 text-sm font-semibold transition-colors disabled:opacity-40 disabled:cursor-not-allowed">
                {isMarking
                  ? <div className="w-5 h-5 border-2 border-yellow-400 border-t-transparent rounded-full animate-spin" />
                  : <MinusCircle size={20} />}
                {t("quiz.review_btn")}
              </button>
              <button onClick={() => handleMark("wrong")} disabled={isMarking}
                className="flex flex-col items-center gap-1.5 rounded-xl border border-red-700/60 bg-red-900/10 hover:bg-red-900/30 text-red-400 py-3 text-sm font-semibold transition-colors disabled:opacity-40 disabled:cursor-not-allowed">
                <XCircle size={20} />{t("quiz.dont_know")}
              </button>
            </div>
          </div>
        )}
      </div>
    );
  }


  if (phase === "finished") {
    return (
      <div className="flex flex-col gap-6 max-w-2xl mx-auto w-full">
        <div className="text-center py-4">
          <p className="text-4xl font-bold mb-1">{t("quiz.done_title")}</p>
          <p className="text-gray-500 text-sm">{t("quiz.done_subtitle")}</p>
        </div>
        <div className="grid grid-cols-3 gap-4">
          <div className="rounded-xl border border-green-800/50 bg-green-950/20 p-5 text-center">
            <p className="text-3xl font-bold text-green-400">{scores.correct}</p>
            <p className="text-xs text-gray-500 mt-1 font-mono uppercase">{t("quiz.knew")}</p>
          </div>
          <div className="rounded-xl border border-yellow-800/50 bg-yellow-950/20 p-5 text-center">
            <p className="text-3xl font-bold text-yellow-400">{scores.skip}</p>
            <p className="text-xs text-gray-500 mt-1 font-mono uppercase">{t("quiz.reviewed")}</p>
          </div>
          <div className="rounded-xl border border-red-800/50 bg-red-950/20 p-5 text-center">
            <p className="text-3xl font-bold text-red-400">{scores.wrong}</p>
            <p className="text-xs text-gray-500 mt-1 font-mono uppercase">{t("quiz.didnt_know")}</p>
          </div>
        </div>
        <div className="rounded-xl border border-gray-700 bg-gray-900 p-5 text-center">
          <p className="text-5xl font-bold mb-1">{scorePercent.toFixed(0)}%</p>
          <p className="text-gray-500 text-sm">{t("quiz.score")}</p>
        </div>
        {report && (
          <div className="rounded-xl border border-gray-700 p-6">
            <h2 className="font-semibold mb-3 text-sm uppercase tracking-wide text-gray-400">{t("quiz.report")}</h2>
            <div className="text-sm text-gray-300 prose prose-invert prose-sm max-w-none">
              <ReactMarkdown remarkPlugins={[remarkGfm]}>{report}</ReactMarkdown>
            </div>
          </div>
        )}
        <button onClick={handleRestart}
          className="flex items-center gap-2 justify-center self-start rounded-lg border border-gray-600 hover:border-gray-400 px-5 py-2.5 text-sm font-medium transition-colors">
          <RotateCcw size={15} /> {t("quiz.restart")}
        </button>
      </div>
    );
  }

  return null;
}

function DifficultyBadge({ difficulty }: { difficulty: string }) {
  const colors: Record<string, string> = {
    easy:   "bg-green-900/50 text-green-300 border-green-700",
    medium: "bg-yellow-900/50 text-yellow-300 border-yellow-700",
    hard:   "bg-red-900/50 text-red-300 border-red-700",
  };
  return (
    <span className={cn("text-xs px-2 py-0.5 rounded-full border capitalize", colors[difficulty] ?? colors.medium)}>
      {difficulty}
    </span>
  );
}
