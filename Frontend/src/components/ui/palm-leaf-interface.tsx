"use client"

import React, { useState, useRef, useEffect } from "react"
import { NeuralBackground } from "./flow-field-background"

interface ResultData {
  result_id?: number;
  timestamp?: number;
  image_filename?: string;
  tamil_preview?: string;
  english_preview?: string;
  raw_ocr_text?: string;
  cleaned_tamil_text?: string;
  english_translation?: string;
  ocr_confidence_pct?: number;
  translation_confidence_pct?: number;
  overall_confidence_pct?: number;
  ocr_quality?: string;
  translation_quality?: string;
}

export function PalmLeafInterface() {
  const [currentFile, setCurrentFile] = useState<File | null>(null)
  const [previewUrl, setPreviewUrl] = useState<string | null>(null)
  const [isProcessing, setIsProcessing] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [resultData, setResultData] = useState<ResultData | null>(null)
  const [history, setHistory] = useState<ResultData[]>([])
  
  // Progress states
  const [currentStep, setCurrentStep] = useState<number>(-1)
  const [showProgress, setShowProgress] = useState(false)
  
  // Modal state
  const [modalOpen, setModalOpen] = useState(false)
  const [modalData, setModalData] = useState<ResultData | null>(null)

  const fileInputRef = useRef<HTMLInputElement>(null)
  const dropzoneRef = useRef<HTMLDivElement>(null)

  const API = '/api' // Using Next.js API routes or external backend

  // Drag and drop handlers
  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault()
    if (dropzoneRef.current) dropzoneRef.current.classList.add('drag-over')
  }
  
  const handleDragLeave = () => {
    if (dropzoneRef.current) dropzoneRef.current.classList.remove('drag-over')
  }
  
  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault()
    if (dropzoneRef.current) dropzoneRef.current.classList.remove('drag-over')
    if (e.dataTransfer.files[0]) handleFile(e.dataTransfer.files[0])
  }

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      handleFile(e.target.files[0])
    }
  }

  const handleFile = (file: File) => {
    const allowed = ['.jpg', '.jpeg', '.png', '.pdf']
    const ext = file.name.slice(file.name.lastIndexOf('.')).toLowerCase()
    
    if (!allowed.includes(ext)) {
      showError(`Unsupported file type: ${ext}. Please upload JPG, PNG, or PDF.`)
      return
    }
    if (file.size > 20 * 1024 * 1024) {
      showError('File exceeds 20MB limit.')
      return
    }
    
    setCurrentFile(file)
    setErrorMessage(null)

    if (ext !== '.pdf') {
      const reader = new FileReader()
      reader.onload = ev => { 
        if (ev.target?.result) setPreviewUrl(ev.target.result as string)
      }
      reader.readAsDataURL(file)
    } else {
      setPreviewUrl('data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><text y="40" font-size="20" fill="white">PDF</text></svg>')
    }
  }

  const clearFile = () => {
    setCurrentFile(null)
    setPreviewUrl(null)
    if (fileInputRef.current) fileInputRef.current.value = ''
    setShowProgress(false)
    setCurrentStep(-1)
  }

  const showError = (msg: string) => {
    setErrorMessage(msg)
    setTimeout(() => setErrorMessage(null), 6000)
  }

  const delay = (ms: number) => new Promise(r => setTimeout(r, ms))

  const handleProcess = async () => {
    if (!currentFile) return

    setIsProcessing(true)
    setShowProgress(true)
    setResultData(null)
    setCurrentStep(-1)

    try {
      // Step 1: Upload
      setCurrentStep(0)
      const formData = new FormData()
      formData.append('file', currentFile)

      const upRes = await fetch(`${API}/upload`, { method: 'POST', body: formData })
      if (!upRes.ok) {
        const err = await upRes.json().catch(() => ({}))
        throw new Error(err.detail || 'Upload failed')
      }
      const upData = await upRes.json()
      const currentFilePath = upData.file_path

      // Step 2: Preprocessing
      setCurrentStep(1)
      await delay(400)

      // Step 3: OCR
      setCurrentStep(2)
      await delay(300)

      // Step 4: Translate
      setCurrentStep(3)
      const procRes = await fetch(`${API}/process`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ file_path: currentFilePath })
      })
      if (!procRes.ok) {
        const err = await procRes.json().catch(() => ({}))
        throw new Error(err.detail || 'Processing failed')
      }
      const result = await procRes.json()

      // Done
      setCurrentStep(4)
      await delay(400)

      setResultData(result)
      
      // Scroll to results
      setTimeout(() => {
        document.getElementById('results-section')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
      }, 100)

      loadHistory()

    } catch (err: any) {
      showError(err.message || 'An unexpected error occurred.')
      setCurrentStep(-1)
      setShowProgress(false)
    } finally {
      setIsProcessing(false)
    }
  }

  const loadHistory = async () => {
    try {
      const res = await fetch(`${API}/history`)
      if (!res.ok) throw new Error('Failed to load history')
      const records = await res.json()
      setHistory(records)
    } catch {
      // silently fail — history may be empty on first load
    }
  }

  useEffect(() => {
    loadHistory()
  }, [])

  const deleteRecord = async (id: number) => {
    try {
      const res = await fetch(`${API}/result/${id}`, { method: 'DELETE' })
      if (!res.ok) throw new Error('Delete failed')
      loadHistory()
      if (modalOpen && modalData?.result_id === id) {
        setModalOpen(false)
      }
    } catch {
      showError('Could not delete record.')
    }
  }

  const openModal = async (id: number) => {
    try {
      const res = await fetch(`${API}/result/${id}`)
      if (!res.ok) throw new Error('Not found')
      const data = await res.json()
      setModalData(data)
      setModalOpen(true)
    } catch {
      showError('Could not load result details.')
    }
  }

  const copyToClipboard = (text: string | undefined, btnElement: EventTarget) => {
    if (text && text !== '—') {
      navigator.clipboard.writeText(text).then(() => {
        const btn = btnElement as HTMLButtonElement;
        const oldText = btn.textContent;
        btn.textContent = '✓';
        setTimeout(() => { if (btn) btn.textContent = oldText || '⧉'; }, 1500);
      });
    }
  }

  // Helper formats
  const formatSize = (bytes: number) => {
    if (bytes < 1024) return bytes + ' B'
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB'
    return (bytes / (1024 * 1024)).toFixed(2) + ' MB'
  }
  
  const formatDate = (ts: number | undefined) => {
    if (!ts) return '—'
    return new Date(ts).toLocaleString()
  }

  const getGaugeOffset = (pct: number | undefined) => {
    const total = 157
    if (pct === undefined) return total
    return total - (total * Math.min(pct, 100) / 100)
  }

  const confidenceBadgeClass = (pct: number | undefined) => {
    if (pct === undefined) return 'conf-low'
    if (pct >= 85) return 'conf-high'
    if (pct >= 65) return 'conf-medium'
    return 'conf-low'
  }

  const qualityClass = (q: string | undefined) => {
    if (q === 'High') return 'quality-high'
    if (q === 'Medium') return 'quality-medium'
    return 'quality-low'
  }

  return (
    <>
      <div className="fixed inset-0 -z-10 opacity-35 pointer-events-none">
        <NeuralBackground className="w-full h-full" />
      </div>

      <header className="header" id="header">
        <div className="header-inner">
          <div className="logo">
            {/* Logo removed as requested */}
          </div>
          <nav className="nav">
            <a href="#upload-section" className="nav-link">Upload</a>
            <a href="#history-section" className="nav-link">History</a>
            <a href="/docs" target="_blank" className="nav-link nav-link--api">API Docs ↗</a>
          </nav>
        </div>
      </header>

      <section className="hero">
        <div className="hero-content">
          {/* Hero badge removed as requested */}
          <h1 className="hero-title">
            PALM LEAF<br />
            <span className="hero-gradient-text">TRANSLATION</span>
          </h1>
          <p className="hero-desc">
            Upload scanned Tamil palm leaf inscriptions to receive professional OCR extraction and English translations.
          </p>
          {/* Hero stats removed */}
        </div>
        <div className="hero-visual">
          <div className="palm-leaf-demo">
            <div className="leaf-card">
              <div className="leaf-header">
                <div className="window-dots">
                  <span className="dot dot-red"></span>
                  <span className="dot dot-yellow"></span>
                  <span className="dot dot-green"></span>
                </div>
                <div className="leaf-label">Sample Output</div>
              </div>
              <div className="leaf-body">
                <div className="leaf-block leaf-block--tamil">
                  <div className="block-label">Raw Tamil Manuscript Text</div>
                  <div className="leaf-tamil">
                    மையார்கள் பூறாடு மையுராயற்றுள்ள பூங்க டூடு வாடுமாறாக<br />
                    யாருடாய பாடலாம் ஓடிப்பே கீள்ரீர்கள் ஸ்டீராயா சுறையாலான
                  </div>
                </div>
                <div className="leaf-divider">
                  <span className="divider-line"></span>
                  <span className="divider-arrow">↓</span>
                  <span className="divider-line"></span>
                </div>
                <div className="leaf-block leaf-block--english">
                  <div className="block-label">English Translation</div>
                  <div className="leaf-english">
                    In Maiyarkalpuram, a river flows, surrounded by a flower garden with a central<br />
                    spring. As whose army flees, the lowly ones stand. Is the glorious kingdom made of
                  </div>
                </div>
              </div>
              <div className="leaf-badges">
                <span className="conf-badge conf-high">OCR 91.4%</span>
                <span className="conf-badge conf-high">Trans 88.7%</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Pipeline section removed */}

      <section className="upload-section" id="upload-section">
        <div className="section-container">
          <h2 className="section-title">Upload Palm Leaf Image</h2>
          <p className="section-desc">Supports JPG, PNG, PDF · Max 20MB</p>

          <div 
            className="dropzone" 
            ref={dropzoneRef}
            onClick={() => { if (!currentFile && fileInputRef.current) fileInputRef.current.click() }}
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            onDrop={handleDrop}
          >
            {!currentFile ? (
              <div className="dropzone-inner">
                <div className="dz-icon">
                  <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
                    <path d="M32 8L32 44M32 8L20 20M32 8L44 20" stroke="url(#uploadGrad)" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round"/>
                    <path d="M8 48v4a4 4 0 004 4h40a4 4 0 004-4v-4" stroke="url(#uploadGrad)" strokeWidth="3" strokeLinecap="round"/>
                    <defs>
                      <linearGradient id="uploadGrad" x1="8" y1="8" x2="56" y2="56" gradientUnits="userSpaceOnUse">
                        <stop stopColor="#a78bfa"/>
                        <stop offset="1" stopColor="#38bdf8"/>
                      </linearGradient>
                    </defs>
                  </svg>
                </div>
                <p className="dz-title">Drop your palm leaf image here</p>
                <p className="dz-sub">or click to browse files</p>
                <button className="btn-browse" type="button" onClick={(e) => { e.stopPropagation(); fileInputRef.current?.click(); }}>
                  Browse Files
                </button>
                <input type="file" ref={fileInputRef} accept=".jpg,.jpeg,.png,.pdf" hidden onChange={handleFileChange} />
              </div>
            ) : (
              <div className="dz-preview">
                <img src={previewUrl || ''} alt="Preview" style={{ width: '120px', height: '120px', objectFit: 'cover', borderRadius: '10px', border: '1px solid var(--border)' }} />
                <div className="dz-preview-info">
                  <span className="preview-name">{currentFile.name}</span>
                  <span className="preview-size">{formatSize(currentFile.size)}</span>
                  <button className="btn-clear" type="button" onClick={(e) => { e.stopPropagation(); clearFile(); }}>
                    ✕ Clear
                  </button>
                </div>
              </div>
            )}
          </div>

          <div className="process-controls">
            <button className="btn-process" disabled={!currentFile || isProcessing} onClick={handleProcess}>
              {!isProcessing ? <span>Analyse &amp; Translate</span> : <div className="btn-spinner"></div>}
            </button>
          </div>

          {showProgress && (
            <div className="progress-container">
              <div className="progress-steps">
                <div className={`prog-step ${currentStep >= 0 ? (currentStep > 0 ? 'done' : 'active') : ''}`}>
                  <div className="prog-dot"></div>
                  <span>Uploading</span>
                </div>
                <div className={`prog-line ${currentStep > 0 ? 'done' : ''}`}></div>
                <div className={`prog-step ${currentStep >= 1 ? (currentStep > 1 ? 'done' : 'active') : ''}`}>
                  <div className="prog-dot"></div>
                  <span>Preprocessing</span>
                </div>
                <div className={`prog-line ${currentStep > 1 ? 'done' : ''}`}></div>
                <div className={`prog-step ${currentStep >= 2 ? (currentStep > 2 ? 'done' : 'active') : ''}`}>
                  <div className="prog-dot"></div>
                  <span>OCR</span>
                </div>
                <div className={`prog-line ${currentStep > 2 ? 'done' : ''}`}></div>
                <div className={`prog-step ${currentStep >= 3 ? (currentStep > 3 ? 'done' : 'active') : ''}`}>
                  <div className="prog-dot"></div>
                  <span>Translating</span>
                </div>
                <div className={`prog-line ${currentStep > 3 ? 'done' : ''}`}></div>
                <div className={`prog-step ${currentStep >= 4 ? 'done' : ''}`}>
                  <div className="prog-dot"></div>
                  <span>Complete</span>
                </div>
              </div>
            </div>
          )}
        </div>
      </section>

      {resultData && (
        <section className="results-section" id="results-section">
          <div className="section-container">
            <div className="results-header">
              <h2 className="section-title">Translation Results</h2>
              <div className="results-meta">
                <span className="result-badge">Result #{resultData.result_id || '—'}</span>
                <span className="result-timestamp">{formatDate(resultData.timestamp)}</span>
              </div>
            </div>

            <div className="confidence-row">
              <div className="confidence-card">
                <div className="conf-label">OCR Confidence</div>
                <div className="conf-gauge-wrap">
                  <svg className="conf-gauge" viewBox="0 0 120 60">
                    <path d="M10 55 A50 50 0 0 1 110 55" fill="none" stroke="#1e293b" strokeWidth="10" strokeLinecap="round"/>
                    <path 
                      d="M10 55 A50 50 0 0 1 110 55" 
                      fill="none" 
                      stroke="url(#gaugeGradOCR)" 
                      strokeWidth="10" 
                      strokeLinecap="round" 
                      strokeDasharray="157" 
                      strokeDashoffset={getGaugeOffset(resultData.ocr_confidence_pct)}
                      style={{ transition: 'stroke-dashoffset 1s cubic-bezier(0.34,1.56,0.64,1)' }}
                    />
                    <defs>
                      <linearGradient id="gaugeGradOCR" x1="0" y1="0" x2="1" y2="0">
                        <stop stopColor="#a78bfa"/>
                        <stop offset="1" stopColor="#38bdf8"/>
                      </linearGradient>
                    </defs>
                  </svg>
                  <div className="conf-value">{resultData.ocr_confidence_pct?.toFixed(1) || '—'}%</div>
                </div>
                <div className={`conf-quality ${qualityClass(resultData.ocr_quality)}`}>{resultData.ocr_quality || '—'}</div>
              </div>

              <div className="confidence-card">
                <div className="conf-label">Translation Confidence</div>
                <div className="conf-gauge-wrap">
                  <svg className="conf-gauge" viewBox="0 0 120 60">
                    <path d="M10 55 A50 50 0 0 1 110 55" fill="none" stroke="#1e293b" strokeWidth="10" strokeLinecap="round"/>
                    <path 
                      d="M10 55 A50 50 0 0 1 110 55" 
                      fill="none" 
                      stroke="url(#gaugeGradTrans)" 
                      strokeWidth="10" 
                      strokeLinecap="round" 
                      strokeDasharray="157" 
                      strokeDashoffset={getGaugeOffset(resultData.translation_confidence_pct)}
                      style={{ transition: 'stroke-dashoffset 1s cubic-bezier(0.34,1.56,0.64,1)' }}
                    />
                    <defs>
                      <linearGradient id="gaugeGradTrans" x1="0" y1="0" x2="1" y2="0">
                        <stop stopColor="#f472b6"/>
                        <stop offset="1" stopColor="#fb923c"/>
                      </linearGradient>
                    </defs>
                  </svg>
                  <div className="conf-value">{resultData.translation_confidence_pct?.toFixed(1) || '—'}%</div>
                </div>
                <div className={`conf-quality ${qualityClass(resultData.translation_quality)}`}>{resultData.translation_quality || '—'}</div>
              </div>

              <div className="confidence-card confidence-card--overall">
                <div className="conf-label">Overall Score</div>
                <div className="conf-big">{(resultData.overall_confidence_pct ?? 0).toFixed(1)}%</div>
                <div className="overall-bar-wrap">
                  <div className="overall-bar" style={{ width: `${resultData.overall_confidence_pct || 0}%` }}></div>
                </div>
                <div className={`conf-quality ${qualityClass((resultData.overall_confidence_pct ?? 0) >= 85 ? 'High' : (resultData.overall_confidence_pct ?? 0) >= 65 ? 'Medium' : 'Low')}`}>
                  {(resultData.overall_confidence_pct ?? 0) >= 85 ? 'High' : (resultData.overall_confidence_pct ?? 0) >= 65 ? 'Medium' : 'Low'}
                </div>
              </div>
            </div>

            <div className="text-panels">
              <div className="text-panel">
                <div className="panel-header">
                  <span className="panel-title">Raw OCR Output</span>
                  <button className="btn-copy" onClick={(e) => copyToClipboard(resultData.raw_ocr_text, e.currentTarget)} title="Copy text">⧉</button>
                </div>
                <div className="panel-body">
                  <p className="panel-text tamil-text">{resultData.raw_ocr_text || '—'}</p>
                </div>
              </div>

              <div className="text-panel text-panel--english">
                <div className="panel-header">
                  <span className="panel-title">English Translation</span>
                  <button className="btn-copy" onClick={(e) => copyToClipboard(resultData.english_translation, e.currentTarget)} title="Copy text">⧉</button>
                </div>
                <div className="panel-body">
                  <p className="panel-text">{resultData.english_translation || '—'}</p>
                </div>
              </div>
            </div>

            <div className="result-actions">
              <button className="btn-secondary" onClick={() => { clearFile(); document.getElementById('upload-section')?.scrollIntoView({ behavior: 'smooth' }); }}>Process Another Image</button>
              <button className="btn-secondary" onClick={() => document.getElementById('history-section')?.scrollIntoView({ behavior: 'smooth' })}>View History</button>
            </div>
          </div>
        </section>
      )}

      {errorMessage && (
        <div className="error-banner">
          <div className="error-inner">
            <span>{errorMessage}</span>
            <button className="error-close" onClick={() => setErrorMessage(null)}>✕</button>
          </div>
        </div>
      )}

      <section className="history-section" id="history-section">
        <div className="section-container">
          <div className="history-header">
            <h2 className="section-title">Processing History</h2>
            <button className="btn-refresh" onClick={loadHistory} title="Refresh">↻ Refresh</button>
          </div>
          <div className="history-table-wrap">
            <table className="history-table">
              <thead>
                <tr>
                  <th>#</th>
                  <th>Image</th>
                  <th>Tamil Preview</th>
                  <th>English Preview</th>
                  <th>OCR %</th>
                  <th>Trans %</th>
                  <th>Time</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {history.length === 0 ? (
                  <tr className="history-empty-row">
                    <td colSpan={8} className="history-empty">No records yet. Upload and process an image to see results here.</td>
                  </tr>
                ) : (
                  history.map(r => (
                    <tr key={r.result_id}>
                      <td><strong>{r.result_id}</strong></td>
                      <td style={{ maxWidth: '140px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', color: 'var(--text2)', fontSize: '12px' }}>{r.image_filename}</td>
                      <td className="history-tamil" style={{ maxWidth: '180px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{r.tamil_preview || '—'}</td>
                      <td style={{ maxWidth: '200px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', color: 'var(--text2)' }}>{r.english_preview || '—'}</td>
                      <td><span className={`conf-badge ${confidenceBadgeClass(r.ocr_confidence_pct)}`}>{r.ocr_confidence_pct?.toFixed(1) ?? '—'}%</span></td>
                      <td><span className={`conf-badge ${confidenceBadgeClass(r.translation_confidence_pct)}`}>{r.translation_confidence_pct?.toFixed(1) ?? '—'}%</span></td>
                      <td style={{ color: 'var(--text3)', fontSize: '12px', whiteSpace: 'nowrap' }}>{formatDate(r.timestamp)}</td>
                      <td>
                        <button className="btn-view-detail" onClick={() => openModal(r.result_id!)}>View</button>
                        <button className="btn-del" onClick={() => deleteRecord(r.result_id!)}>✕</button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      {/* Footer removed as requested */}

      {modalOpen && modalData && (
        <div className="modal-overlay" onClick={(e) => { if (e.target === e.currentTarget) setModalOpen(false) }}>
          <div className="modal">
            <div className="modal-header">
              <h3 className="modal-title">Result Detail <span id="modal-result-id">#{modalData.result_id}</span></h3>
              <button className="modal-close" onClick={() => setModalOpen(false)}>✕</button>
            </div>
            <div className="modal-body">
              <div className="modal-columns">
                <div className="modal-row">
                  <label>Raw OCR</label>
                  <p className="tamil-text modal-raw">{modalData.raw_ocr_text || '—'}</p>
                </div>
                <div className="modal-row">
                  <label>English Translation</label>
                  <p>{modalData.english_translation || '—'}</p>
                </div>
              </div>
              <div className="modal-conf">
                <span className="modal-conf-item">OCR: <strong>{(modalData.ocr_confidence_pct ?? 0).toFixed(1)}%</strong></span>
                <span className="modal-conf-item">Trans: <strong>{(modalData.translation_confidence_pct ?? 0).toFixed(1)}%</strong></span>
              </div>
              <div className="modal-actions">
                <button className="btn-danger" onClick={() => deleteRecord(modalData.result_id!)}>Delete Record</button>
              </div>
            </div>
          </div>
        </div>
      )}
    </>
  )
}
