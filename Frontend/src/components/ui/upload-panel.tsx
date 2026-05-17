import React, { useCallback, useRef } from "react"
import { Leaf, Upload, ArrowRight, Loader2 } from "lucide-react"
import { Button } from "./button"

interface UploadPanelProps {
  selectedFile: File | null
  previewUrl: string | null
  isLoading: boolean
  onFileSelect: (file: File) => void
  onUploadAndTranslate: () => void
}

export function UploadPanel({
  selectedFile,
  previewUrl,
  isLoading,
  onFileSelect,
  onUploadAndTranslate,
}: UploadPanelProps) {
  const fileInputRef = useRef<HTMLInputElement>(null)

  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    e.stopPropagation()
  }, [])

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault()
      e.stopPropagation()
      const files = e.dataTransfer.files
      if (files && files.length > 0) {
        if (files[0].type.startsWith("image/")) {
          onFileSelect(files[0])
        }
      }
    },
    [onFileSelect]
  )

  const handleFileChange = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const files = e.target.files
      if (files && files.length > 0) {
        if (files[0].type.startsWith("image/")) {
          onFileSelect(files[0])
        }
      }
    },
    [onFileSelect]
  )

  return (
    <div className="flex w-full flex-col h-full gap-6 p-6">
      <div
        className="relative flex-1 flex flex-col items-center justify-center rounded-xl border-2 border-dashed border-[#818cf8]/50 bg-slate-900/40 p-6 text-center transition-colors hover:border-[#818cf8] cursor-pointer min-h-[300px]"
        onClick={() => fileInputRef.current?.click()}
        onDragOver={handleDragOver}
        onDrop={handleDrop}
      >
        <input
          type="file"
          className="hidden"
          accept="image/*"
          ref={fileInputRef}
          onChange={handleFileChange}
        />

        {previewUrl ? (
          <div className="absolute inset-0 p-4">
            <img
              src={previewUrl}
              alt="Palm leaf preview"
              className="h-full w-full object-contain rounded-lg"
            />
          </div>
        ) : (
          <div className="flex flex-col items-center gap-4 text-slate-300">
            <div className="rounded-full bg-slate-800/50 p-4 ring-1 ring-slate-700">
              <Leaf className="h-8 w-8 text-indigo-400" />
            </div>
            <div className="flex items-center gap-2 font-medium">
              <Upload className="h-4 w-4" />
              <span>Drop palm leaf image here or click to browse</span>
            </div>
            <p className="text-sm text-slate-500">Supports JPG, PNG</p>
          </div>
        )}
      </div>

      <Button
        size="lg"
        onClick={(e) => {
          e.stopPropagation();
          onUploadAndTranslate();
        }}
        disabled={!selectedFile || isLoading}
        className="w-full bg-indigo-600 hover:bg-indigo-500 text-white font-semibold shadow-[0_0_15px_rgba(129,140,248,0.4)] transition-all hover:shadow-[0_0_25px_rgba(129,140,248,0.6)] h-12"
      >
        {isLoading ? (
          <>
            <Loader2 className="mr-2 h-5 w-5 animate-spin" />
            Processing...
          </>
        ) : (
          <>
            Upload & Translate
            <ArrowRight className="ml-2 h-5 w-5" />
          </>
        )}
      </Button>
    </div>
  )
}
