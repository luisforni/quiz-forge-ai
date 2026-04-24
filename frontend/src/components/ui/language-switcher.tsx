"use client";

import { useEffect, useRef, useState } from "react";
import { cn } from "@/lib/utils";
import { LANGUAGES, type Language } from "@/lib/i18n";
import { useLanguage } from "@/context/language";

export function LanguageSwitcher() {
  const { lang, setLang } = useLanguage();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function onClickOutside(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    }
    function onEscape(e: KeyboardEvent) {
      if (e.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", onClickOutside);
    document.addEventListener("keydown", onEscape);
    return () => {
      document.removeEventListener("mousedown", onClickOutside);
      document.removeEventListener("keydown", onEscape);
    };
  }, []);

  return (
    <div ref={ref} className="relative ml-auto">
      <button
        onClick={() => setOpen((o) => !o)}
        className="flex items-center gap-1.5 rounded-lg border border-gray-700 px-2.5 py-1.5 hover:border-gray-500 hover:text-white text-gray-300 transition-colors"
        aria-label="Change language"
      >
        <span className="text-base leading-none">{LANGUAGES[lang].flag}</span>
        <span className="font-mono text-xs font-bold uppercase tracking-wide">{lang}</span>
      </button>

      {open && (
        <div className="absolute right-0 top-full mt-1 z-50 min-w-[170px] rounded-xl border border-gray-700 bg-gray-900 shadow-xl overflow-hidden">
          {(Object.keys(LANGUAGES) as Language[]).map((l) => (
            <button
              key={l}
              onClick={() => { setLang(l); setOpen(false); }}
              className={cn(
                "flex w-full items-center gap-2.5 px-3 py-2.5 text-sm transition-colors hover:bg-gray-800",
                l === lang ? "bg-gray-800 text-white" : "text-gray-400"
              )}
            >
              <span className="text-base">{LANGUAGES[l].flag}</span>
              <span>{LANGUAGES[l].name}</span>
              {l === lang && <span className="ml-auto text-blue-400 text-xs">✓</span>}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
