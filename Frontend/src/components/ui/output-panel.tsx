import React from "react"
import { LanguageSelector } from "./language-selector"
import { cn } from "@/lib/utils"

interface ResultData {
  cleaned_tamil_text: string
  english_translation: string
  ocr_confidence_pct: number
  translation_confidence_pct: number
}

interface OutputPanelProps {
  selectedLanguage: string
  onLanguageChange: (lang: string) => void
  isLoading: boolean
  resultData: ResultData | null
  errorMessage: string | null
}

export function OutputPanel({
  selectedLanguage,
  onLanguageChange,
  isLoading,
  resultData,
  errorMessage,
}: OutputPanelProps) {
  let displayedText = ""
  if (resultData) {
    displayedText =
      selectedLanguage === "english"
        ? resultData.english_translation
        : resultData.cleaned_tamil_text
  }

  return (
    <div className="flex w-full flex-col h-full gap-4 p-6 bg-slate-950/20">
      <LanguageSelector
        value={selectedLanguage}
        onChange={onLanguageChange}
      />

      <div className="flex-1 flex flex-col w-full relative min-h-[300px]">
        <textarea
          readOnly
          className={cn(
            "w-full flex-1 resize-none rounded-lg border border-[#818cf8] bg-slate-950/40 p-4 text-slate-100 placeholder:text-slate-500 focus:border-white focus:outline-none focus:ring-0 transition-colors z-10",
            isLoading && "animate-pulse",
            errorMessage && "text-red-400 border-red-500/50 placeholder:text-red-400/50"
          )}
          placeholder={
            isLoading
              ? "Translating..."
              : errorMessage
              ? errorMessage
              : "Translation will appear here..."
          }
          value={errorMessage ? "" : displayedText}
        />
        
        {/* Subtle inner glow / reflection for the textarea */}
        <div className="absolute inset-0 rounded-lg pointer-events-none shadow-[inset_0_0_20px_rgba(129,140,248,0.05)] z-20" />
      </div>

      {resultData && !errorMessage && (
        <div className="flex items-center gap-3 text-xs text-slate-400">
          <span>Confidence:</span>
          <span className="bg-slate-800/50 px-2 py-1 rounded text-slate-300">
            OCR {resultData.ocr_confidence_pct.toFixed(1)}%
          </span>
          <span className="text-slate-600">&bull;</span>
          <span className="bg-slate-800/50 px-2 py-1 rounded text-slate-300">
            Translation {resultData.translation_confidence_pct.toFixed(1)}%
          </span>
        </div>
      )}
    </div>
  )
}
