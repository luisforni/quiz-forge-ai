"use client";

import Link from "next/link";
import { useLanguage } from "@/context/language";
import { LanguageSwitcher } from "./language-switcher";

export function NavBar() {
  const { t } = useLanguage();
  return (
    <nav className="border-b border-gray-800 px-6 py-3 flex items-center gap-6">
      <Link href="/" className="font-bold text-lg tracking-tight text-white shrink-0">
        ⚡ Quiz Forge AI
      </Link>
      <Link href="/knowledge" className="text-sm text-gray-400 hover:text-white transition-colors shrink-0">
        {t("nav.knowledge")}
      </Link>
      <Link href="/quiz" className="text-sm text-gray-400 hover:text-white transition-colors shrink-0">
        {t("nav.quiz")}
      </Link>
      <LanguageSwitcher />
    </nav>
  );
}
