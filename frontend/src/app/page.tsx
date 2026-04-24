"use client";

import Link from "next/link";
import { useLanguage } from "@/context/language";

export default function Home() {
  const { t } = useLanguage();
  return (
    <div className="flex flex-col items-center text-center gap-10 py-20">
      <div>
        <h1 className="text-5xl font-bold mb-4">{t("home.title")}</h1>
        <p className="text-gray-400 text-lg max-w-xl">{t("home.desc")}</p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 w-full max-w-lg">
        <Link
          href="/knowledge"
          className="flex flex-col gap-2 rounded-xl border border-gray-700 p-6 hover:border-blue-500 hover:bg-gray-900 transition-all"
        >
          <span className="text-2xl">📚</span>
          <span className="font-semibold">{t("home.card.knowledge")}</span>
          <span className="text-sm text-gray-400">{t("home.card.knowledge.desc")}</span>
        </Link>

        <Link
          href="/quiz"
          className="flex flex-col gap-2 rounded-xl border border-gray-700 p-6 hover:border-green-500 hover:bg-gray-900 transition-all"
        >
          <span className="text-2xl">🧠</span>
          <span className="font-semibold">{t("home.card.quiz")}</span>
          <span className="text-sm text-gray-400">{t("home.card.quiz.desc")}</span>
        </Link>
      </div>
    </div>
  );
}
