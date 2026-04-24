import type { Metadata } from "next";
import { Geist_Mono, Geist } from "next/font/google";
import { LanguageProvider } from "@/context/language";
import { NavBar } from "@/components/ui/navbar";
import "./globals.css";

const geist = Geist({ subsets: ["latin"], variable: "--font-geist" });
const geistMono = Geist_Mono({ subsets: ["latin"], variable: "--font-geist-mono" });

export const metadata: Metadata = {
  title: "Quiz Forge AI",
  description: "Multi-agent AI quiz system from your documentation",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${geist.variable} ${geistMono.variable}`}>
      <body className="min-h-screen bg-gray-950 text-gray-100 font-sans antialiased">
        <LanguageProvider>
          <NavBar />
          <main className="max-w-4xl mx-auto px-6 py-10">{children}</main>
        </LanguageProvider>
      </body>
    </html>
  );
}
