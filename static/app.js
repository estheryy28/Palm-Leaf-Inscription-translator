/* ── Animated background canvas ── */
const canvas = document.getElementById('bg-canvas');
const ctx = canvas.getContext('2d');
let W, H, particles = [];

function resize() {
  W = canvas.width = window.innerWidth;
  H = canvas.height = window.innerHeight;
}
resize();
window.addEventListener('resize', resize);

function mkParticle() {
  return {
    x: Math.random() * W, y: Math.random() * H,
    r: Math.random() * 1.5 + 0.3,
    vx: (Math.random() - 0.5) * 0.3, vy: (Math.random() - 0.5) * 0.3,
    alpha: Math.random() * 0.6 + 0.1,
    color: Math.random() > 0.5 ? '#a78bfa' : '#38bdf8'
  };
}
for (let i = 0; i < 120; i++) particles.push(mkParticle());

function drawBg() {
  ctx.clearRect(0, 0, W, H);
  // Subtle gradient blobs
  const g1 = ctx.createRadialGradient(W * 0.2, H * 0.3, 0, W * 0.2, H * 0.3, W * 0.35);
  g1.addColorStop(0, 'rgba(167,139,250,0.08)');
  g1.addColorStop(1, 'transparent');
  ctx.fillStyle = g1; ctx.fillRect(0, 0, W, H);

  const g2 = ctx.createRadialGradient(W * 0.8, H * 0.7, 0, W * 0.8, H * 0.7, W * 0.3);
  g2.addColorStop(0, 'rgba(56,189,248,0.07)');
  g2.addColorStop(1, 'transparent');
  ctx.fillStyle = g2; ctx.fillRect(0, 0, W, H);

  particles.forEach(p => {
    ctx.beginPath();
    ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
    ctx.fillStyle = p.color;
    ctx.globalAlpha = p.alpha;
    ctx.fill();
    ctx.globalAlpha = 1;
    p.x += p.vx; p.y += p.vy;
    if (p.x < 0 || p.x > W) p.vx *= -1;
    if (p.y < 0 || p.y > H) p.vy *= -1;
  });
  requestAnimationFrame(drawBg);
}
drawBg();

/* ── State ── */
const API = '/api';
let currentFile = null;
let currentFilePath = null;

/* ── Elements ── */
const dropzone      = document.getElementById('dropzone');
const dropzoneInner = document.getElementById('dropzone-inner');
const dzPreview     = document.getElementById('dz-preview');
const fileInput     = document.getElementById('file-input');
const btnBrowse     = document.getElementById('btn-browse');
const btnClear      = document.getElementById('btn-clear');
const previewImg    = document.getElementById('preview-img');
const previewName   = document.getElementById('preview-name');
const previewSize   = document.getElementById('preview-size');
const btnProcess    = document.getElementById('btn-process');
const btnProcessTxt = document.getElementById('btn-process-text');
const btnSpinner    = document.getElementById('btn-spinner');
const progressCont  = document.getElementById('progress-container');
const resultsSection = document.getElementById('results-section');
const errorBanner   = document.getElementById('error-banner');
const errorMsg      = document.getElementById('error-message');
const errorClose    = document.getElementById('error-close');
const historyTbody  = document.getElementById('history-tbody');
const modalOverlay  = document.getElementById('modal-overlay');
const modal         = document.getElementById('modal');
const modalClose    = document.getElementById('modal-close');
const modalDelete   = document.getElementById('modal-delete');

/* ── Helpers ── */
function showError(msg) {
  errorMsg.textContent = msg;
  errorBanner.style.display = 'flex';
  setTimeout(() => errorBanner.style.display = 'none', 6000);
}
errorClose.addEventListener('click', () => errorBanner.style.display = 'none');

function formatSize(bytes) {
  if (bytes < 1024) return bytes + ' B';
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
  return (bytes / (1024 * 1024)).toFixed(2) + ' MB';
}

function formatDate(ts) {
  if (!ts) return '—';
  const d = new Date(ts);
  return d.toLocaleString();
}

function qualityClass(q) {
  if (q === 'High') return 'quality-high';
  if (q === 'Medium') return 'quality-medium';
  return 'quality-low';
}

function confidenceBadgeClass(pct) {
  if (pct >= 85) return 'conf-high';
  if (pct >= 65) return 'conf-medium';
  return 'conf-low';
}

function formatProvider(provider) {
  if (!provider) return '—';
  const value = String(provider).toLowerCase();
  if (value.includes('google') && value.includes('cloud')) return 'Google Cloud';
  if (value.startsWith('google')) return 'Google (free)';
  if (value === 'nllb' || value === 'local') return 'NLLB';
  if (value === 'unavailable') return 'Unavailable';
  if (value === 'none') return '—';
  return provider;
}

function providerClass(provider) {
  if (!provider) return 'provider-unknown';
  const value = String(provider).toLowerCase();
  if (value.includes('google')) return 'provider-google';
  if (value === 'nllb' || value === 'local') return 'provider-local';
  if (value === 'unavailable') return 'provider-off';
  return 'provider-unknown';
}

/* ── Drop Zone ── */
btnBrowse.addEventListener('click', () => fileInput.click());

fileInput.addEventListener('change', e => {
  if (e.target.files[0]) handleFile(e.target.files[0]);
});

dropzone.addEventListener('click', e => {
  if (e.target === btnClear || e.target === btnBrowse) return;
  if (!currentFile) fileInput.click();
});

dropzone.addEventListener('dragover', e => {
  e.preventDefault();
  dropzone.classList.add('drag-over');
});
dropzone.addEventListener('dragleave', () => dropzone.classList.remove('drag-over'));
dropzone.addEventListener('drop', e => {
  e.preventDefault();
  dropzone.classList.remove('drag-over');
  if (e.dataTransfer.files[0]) handleFile(e.dataTransfer.files[0]);
});

function handleFile(file) {
  const allowed = ['.jpg', '.jpeg', '.png', '.pdf'];
  const ext = file.name.slice(file.name.lastIndexOf('.')).toLowerCase();
  if (!allowed.includes(ext)) {
    showError(`Unsupported file type: ${ext}. Please upload JPG, PNG, or PDF.`);
    return;
  }
  if (file.size > 20 * 1024 * 1024) {
    showError('File exceeds 20MB limit.');
    return;
  }
  currentFile = file;
  currentFilePath = null;

  if (ext !== '.pdf') {
    const reader = new FileReader();
    reader.onload = ev => { previewImg.src = ev.target.result; };
    reader.readAsDataURL(file);
  } else {
    previewImg.src = 'data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><text y="48" font-size="48">📄</text></svg>';
  }

  previewName.textContent = file.name;
  previewSize.textContent = formatSize(file.size);
  dropzoneInner.style.display = 'none';
  dzPreview.style.display = 'flex';
  btnProcess.disabled = false;
}

btnClear.addEventListener('click', e => {
  e.stopPropagation();
  clearFile();
});

function clearFile() {
  currentFile = null;
  currentFilePath = null;
  fileInput.value = '';
  previewImg.src = '';
  dropzoneInner.style.display = 'flex';
  dzPreview.style.display = 'none';
  btnProcess.disabled = true;
  progressCont.style.display = 'none';
  resetProgress();
}

/* ── Progress Steps ── */
const STEPS = ['prog-upload', 'prog-preprocess', 'prog-ocr', 'prog-translate', 'prog-done'];

function resetProgress() {
  STEPS.forEach(id => {
    const el = document.getElementById(id);
    el.classList.remove('active', 'done');
  });
  document.querySelectorAll('.prog-line').forEach(l => l.classList.remove('done'));
}

function setStep(stepIdx) {
  STEPS.forEach((id, i) => {
    const el = document.getElementById(id);
    el.classList.remove('active', 'done');
    if (i < stepIdx) {
      el.classList.add('done');
      const lines = document.querySelectorAll('.prog-line');
      if (lines[i]) lines[i].classList.add('done');
    } else if (i === stepIdx) {
      el.classList.add('active');
    }
  });
}

/* ── Process ── */
btnProcess.addEventListener('click', async () => {
  if (!currentFile) return;

  btnProcess.disabled = true;
  btnProcessTxt.style.display = 'none';
  btnSpinner.style.display = 'block';
  progressCont.style.display = 'block';
  resultsSection.style.display = 'none';
  resetProgress();

  try {
    // Step 1: Upload
    setStep(0);
    const formData = new FormData();
    formData.append('file', currentFile);

    const upRes = await fetch(`${API}/upload`, { method: 'POST', body: formData });
    if (!upRes.ok) {
      const err = await upRes.json();
      throw new Error(err.detail || 'Upload failed');
    }
    const upData = await upRes.json();
    currentFilePath = upData.file_path;

    // Step 2: Preprocessing (simulated — happens server-side during /process)
    setStep(1);
    await delay(400);

    // Step 3: OCR
    setStep(2);
    await delay(300);

    // Step 4: Translate — POST /process
    setStep(3);
    const procRes = await fetch(`${API}/process`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ file_path: currentFilePath })
    });
    if (!procRes.ok) {
      const err = await procRes.json();
      throw new Error(err.detail || 'Processing failed');
    }
    const result = await procRes.json();

    // Done
    setStep(4);
    await delay(400);

    displayResults(result);
    loadHistory();

  } catch (err) {
    showError(err.message || 'An unexpected error occurred.');
    resetProgress();
  } finally {
    btnProcess.disabled = false;
    btnProcessTxt.style.display = 'inline';
    btnSpinner.style.display = 'none';
  }
});

function delay(ms) { return new Promise(r => setTimeout(r, ms)); }

/* ── Display Results ── */
function displayResults(data) {
  resultsSection.style.display = 'block';
  resultsSection.scrollIntoView({ behavior: 'smooth', block: 'start' });

  document.getElementById('result-id').textContent = data.result_id;
  document.getElementById('result-provider').textContent = formatProvider(data.translation_provider);
  document.getElementById('result-timestamp').textContent = formatDate(data.timestamp);

  // Text panels
  document.getElementById('raw-ocr-text').textContent = data.raw_ocr_text || '(empty)';
  document.getElementById('cleaned-tamil-text').textContent = data.cleaned_tamil_text || '(empty)';
  document.getElementById('english-translation').textContent = data.english_translation || '(empty)';

  // Confidence
  animateGauge('gauge-ocr-path', data.ocr_confidence_pct);
  animateGauge('gauge-trans-path', data.translation_confidence_pct);

  document.getElementById('conf-ocr-value').textContent = data.ocr_confidence_pct?.toFixed(1) + '%';
  document.getElementById('conf-trans-value').textContent = data.translation_confidence_pct?.toFixed(1) + '%';
  document.getElementById('conf-overall-value').textContent = (data.overall_confidence_pct ?? 0).toFixed(1) + '%';

  const oq = document.getElementById('conf-ocr-quality');
  oq.textContent = data.ocr_quality || '—';
  oq.className = 'conf-quality ' + qualityClass(data.ocr_quality);

  const tq = document.getElementById('conf-trans-quality');
  tq.textContent = data.translation_quality || '—';
  tq.className = 'conf-quality ' + qualityClass(data.translation_quality);

  const overallPct = data.overall_confidence_pct ?? 0;
  const ovQ = document.getElementById('conf-overall-quality');
  ovQ.textContent = overallPct >= 85 ? 'High' : overallPct >= 65 ? 'Medium' : 'Low';
  ovQ.className = 'conf-quality ' + qualityClass(ovQ.textContent);

  // Bar animation
  setTimeout(() => {
    document.getElementById('overall-bar').style.width = overallPct + '%';
  }, 100);
}

function animateGauge(pathId, pct) {
  const path = document.getElementById(pathId);
  if (!path) return;
  const total = 157; // half-circle arc length
  const offset = total - (total * Math.min(pct, 100) / 100);
  path.style.transition = 'stroke-dashoffset 1s cubic-bezier(0.34,1.56,0.64,1)';
  setTimeout(() => { path.style.strokeDashoffset = offset; }, 100);
}

/* ── Copy buttons ── */
document.querySelectorAll('.btn-copy').forEach(btn => {
  btn.addEventListener('click', () => {
    const target = btn.dataset.target;
    const text = document.getElementById(target)?.textContent;
    if (text && text !== '—') {
      navigator.clipboard.writeText(text).then(() => {
        btn.textContent = '✓';
        setTimeout(() => btn.textContent = '⧉', 1500);
      });
    }
  });
});

/* ── New / History buttons ── */
document.getElementById('btn-new').addEventListener('click', () => {
  clearFile();
  document.getElementById('upload-section').scrollIntoView({ behavior: 'smooth' });
});

document.getElementById('btn-view-history').addEventListener('click', () => {
  document.getElementById('history-section').scrollIntoView({ behavior: 'smooth' });
});

/* ── History ── */
async function loadHistory() {
  try {
    const res = await fetch(`${API}/history`);
    if (!res.ok) throw new Error('Failed to load history');
    const records = await res.json();
    renderHistory(records);
  } catch {
    // silently fail — history may be empty on first load
  }
}

function renderHistory(records) {
  if (!records || records.length === 0) {
    historyTbody.innerHTML = `<tr class="history-empty-row"><td colspan="9" class="history-empty">No records yet. Upload and process an image to see results here.</td></tr>`;
    return;
  }
  historyTbody.innerHTML = records.map(r => `
    <tr>
      <td><strong>${r.result_id}</strong></td>
      <td style="max-width:140px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--text2);font-size:12px">${r.image_filename}</td>
      <td class="history-tamil" style="max-width:180px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${r.tamil_preview || '—'}</td>
      <td style="max-width:200px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--text2)">${r.english_preview || '—'}</td>
      <td><span class="provider-chip ${providerClass(r.translation_provider)}">${formatProvider(r.translation_provider)}</span></td>
      <td><span class="conf-badge ${confidenceBadgeClass(r.ocr_confidence_pct)}">${r.ocr_confidence_pct?.toFixed(1) ?? '—'}%</span></td>
      <td><span class="conf-badge ${confidenceBadgeClass(r.translation_confidence_pct)}">${r.translation_confidence_pct?.toFixed(1) ?? '—'}%</span></td>
      <td style="color:var(--text3);font-size:12px;white-space:nowrap">${formatDate(r.timestamp)}</td>
      <td>
        <button class="btn-view-detail" data-id="${r.result_id}">View</button>
        <button class="btn-del" data-id="${r.result_id}">✕</button>
      </td>
    </tr>
  `).join('');

  // View detail
  historyTbody.querySelectorAll('.btn-view-detail').forEach(btn => {
    btn.addEventListener('click', () => openModal(parseInt(btn.dataset.id)));
  });
  // Delete
  historyTbody.querySelectorAll('.btn-del').forEach(btn => {
    btn.addEventListener('click', () => deleteRecord(parseInt(btn.dataset.id)));
  });
}

document.getElementById('btn-refresh-history').addEventListener('click', loadHistory);

/* ── Modal ── */
let modalResultId = null;

async function openModal(id) {
  try {
    const res = await fetch(`${API}/result/${id}`);
    if (!res.ok) throw new Error('Not found');
    const data = await res.json();
    modalResultId = id;

    document.getElementById('modal-result-id').textContent = `#${id}`;
    document.getElementById('modal-tamil').textContent = data.cleaned_tamil_text || '—';
    document.getElementById('modal-english').textContent = data.english_translation || '—';
    document.getElementById('modal-provider').textContent = formatProvider(data.translation_provider);
    document.getElementById('modal-raw').textContent = data.raw_ocr_text || '—';
    document.getElementById('modal-ocr-conf').textContent = (data.ocr_confidence_pct ?? 0).toFixed(1) + '%';
    document.getElementById('modal-trans-conf').textContent = (data.translation_confidence_pct ?? 0).toFixed(1) + '%';

    modalOverlay.style.display = 'flex';
  } catch {
    showError('Could not load result details.');
  }
}

modalClose.addEventListener('click', () => { modalOverlay.style.display = 'none'; });
modalOverlay.addEventListener('click', e => { if (e.target === modalOverlay) modalOverlay.style.display = 'none'; });

modalDelete.addEventListener('click', async () => {
  if (modalResultId == null) return;
  await deleteRecord(modalResultId);
  modalOverlay.style.display = 'none';
});

async function deleteRecord(id) {
  try {
    const res = await fetch(`${API}/result/${id}`, { method: 'DELETE' });
    if (!res.ok) throw new Error('Delete failed');
    loadHistory();
  } catch {
    showError('Could not delete record.');
  }
}

/* ── Init ── */
loadHistory();
