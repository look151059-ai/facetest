const $ = id => document.getElementById(id);

let uploadedFile = null;
let videoStream = null;
let realtimeTimer = null;
let analyzingNow = false;
let realtimeFrameCount = 0;

async function loadStats() {
  try {
    const res = await fetch('/api/stats');
    const data = await res.json();
    $('statsBar').textContent = `總檢測 ${data.total_detections} 次 | 成年 ${data.adult_faces} | 未成年 ${data.minor_faces} | 平均年齡 ${data.avg_estimated_age}`;
  } catch {
    $('statsBar').textContent = '統計資料載入失敗';
  }
}

async function loadHistory() {
  const tbody = $('historyBody');
  tbody.innerHTML = '<tr><td colspan="5" class="empty-row">載入中...</td></tr>';
  try {
    const res = await fetch('/api/history?limit=30');
    const data = await res.json();
    if (!data.logs.length) {
      tbody.innerHTML = '<tr><td colspan="5" class="empty-row">目前沒有歷史紀錄。</td></tr>';
      return;
    }

    tbody.innerHTML = data.logs.map(log => `
      <tr>
        <td>${log.id}</td>
        <td>${escapeHtml(log.timestamp || '-')}</td>
        <td>${escapeHtml(log.source || '-')}</td>
        <td>${log.faces_count}</td>
        <td><span class="pill ${log.all_adults ? 'pill-yes' : 'pill-no'}">${log.all_adults ? '是' : '否'}</span></td>
      </tr>
    `).join('');
  } catch {
    tbody.innerHTML = '<tr><td colspan="5" class="empty-row">歷史紀錄載入失敗。</td></tr>';
  }
}

document.querySelectorAll('.tab').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    btn.classList.add('active');
    const target = btn.dataset.tab;
    $('tabUpload').classList.toggle('hidden', target !== 'upload');
    $('tabCamera').classList.toggle('hidden', target !== 'camera');
    if (target !== 'camera') stopCamera();
  });
});

const dropZone = $('dropZone');
const fileInput = $('fileInput');
const btnChooseFile = $('btnChooseFile');

if (dropZone && fileInput) {
  dropZone.addEventListener('click', () => fileInput.click());
  dropZone.addEventListener('dragover', e => {
    e.preventDefault();
    dropZone.classList.add('drag-over');
  });
  dropZone.addEventListener('dragleave', () => dropZone.classList.remove('drag-over'));
  dropZone.addEventListener('drop', e => {
    e.preventDefault();
    dropZone.classList.remove('drag-over');
    const file = e.dataTransfer.files[0];
    if (file) handleFileSelect(file);
  });

  fileInput.addEventListener('change', () => {
    if (fileInput.files[0]) handleFileSelect(fileInput.files[0]);
  });
}

if (btnChooseFile && fileInput) {
  btnChooseFile.addEventListener('click', e => {
    e.stopPropagation();
    fileInput.click();
  });
}

function handleFileSelect(file) {
  if (!file.type.startsWith('image/')) {
    alert('請選擇圖片檔案。');
    return;
  }
  uploadedFile = file;
  const reader = new FileReader();
  reader.onload = e => {
    $('previewUpload').src = e.target.result;
    $('previewUpload').classList.remove('hidden');
  };
  reader.readAsDataURL(file);
  $('btnAnalyzeUpload').disabled = false;
}

$('btnAnalyzeUpload').addEventListener('click', async () => {
  if (!uploadedFile) return;
  const form = new FormData();
  form.append('file', uploadedFile);
  await analyze(form, 'multipart');
});

$('btnCamStart').addEventListener('click', async () => {
  if (videoStream) {
    stopCamera();
    return;
  }
  const cameraIssue = getCameraBlockedReason();
  if (cameraIssue) {
    alert(cameraIssue);
    return;
  }
  try {
    videoStream = await navigator.mediaDevices.getUserMedia({ video: true });
    $('video').srcObject = videoStream;
    $('btnCamStart').textContent = '停止攝影機';
    $('btnSnap').disabled = true;
    $('btnRealtime').disabled = true;
    $('btnRealtime').textContent = '即時偵測中';
    startRealtimeDetection();
  } catch {
    alert('無法使用攝影機，請確認瀏覽器權限。');
  }
});

function getCameraBlockedReason() {
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    return '此瀏覽器不支援攝影機功能。';
  }
  const host = window.location.hostname || '';
  const isLocalHost = host === 'localhost' || host === '127.0.0.1';
  const isSecureHttp = window.location.protocol === 'https:';
  if (!isSecureHttp && !isLocalHost) {
    return `目前網址 ${window.location.origin} 不是安全來源，瀏覽器會封鎖攝影機。請改用 https 或 http://127.0.0.1:5000。`;
  }
  return '';
}

$('btnSnap').addEventListener('click', async () => {
  if (realtimeTimer) stopRealtimeDetection();
  const video = $('video');
  const canvas = $('snapCanvas');
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  canvas.getContext('2d').drawImage(video, 0, 0);
  const dataUrl = canvas.toDataURL('image/jpeg', 0.9);
  await analyze(JSON.stringify({ image: dataUrl }), 'json', { preserveLastResult: false });
});

$('btnRealtime').addEventListener('click', () => {
  // Realtime mode is controlled automatically with camera start/stop.
});

function startRealtimeDetection() {
  $('btnRealtime').textContent = '即時偵測中';
  realtimeTimer = setInterval(captureAndAnalyzeFrame, 1200);
  captureAndAnalyzeFrame();
}

function stopRealtimeDetection() {
  if (realtimeTimer) {
    clearInterval(realtimeTimer);
    realtimeTimer = null;
  }
  $('btnRealtime').textContent = '開始即時偵測';
  $('btnSnap').disabled = true;
}

async function captureAndAnalyzeFrame() {
  if (analyzingNow || !videoStream) return;
  const video = $('video');
  if (!video.videoWidth || !video.videoHeight) return;

  const canvas = $('snapCanvas');
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  canvas.getContext('2d').drawImage(video, 0, 0);
  const dataUrl = canvas.toDataURL('image/jpeg', 0.8);
  await analyze(JSON.stringify({ image: dataUrl }), 'json', { preserveLastResult: true, silentSpinner: true, realtime: true });
}

function stopCamera() {
  stopRealtimeDetection();
  if (videoStream) {
    videoStream.getTracks().forEach(t => t.stop());
    videoStream = null;
  }
  $('video').srcObject = null;
  $('btnCamStart').textContent = '啟動攝影機';
  $('btnSnap').disabled = true;
  $('btnRealtime').disabled = true;
  $('btnRealtime').textContent = '開始即時偵測';
}

async function analyze(body, bodyType, options = {}) {
  const preserveLastResult = Boolean(options.preserveLastResult);
  const silentSpinner = Boolean(options.silentSpinner);
  const isRealtime = Boolean(options.realtime);
  if (analyzingNow) return;
  analyzingNow = true;

  if (!silentSpinner) showSpinner(true);
  if (!preserveLastResult) hideResult();

  try {
    const opts = { method: 'POST' };
    if (bodyType === 'json') {
      opts.headers = { 'Content-Type': 'application/json' };
      if (isRealtime) {
        try {
          const parsed = JSON.parse(body);
          parsed.realtime = true;
          opts.body = JSON.stringify(parsed);
        } catch {
          opts.body = body;
        }
      } else {
        opts.body = body;
      }
    } else {
      opts.body = body;
    }

    const res = await fetch('/api/analyze', opts);
    const text = await res.text();
    let data = null;
    try {
      data = JSON.parse(text);
    } catch {
      data = { error: `伺服器回傳非 JSON 內容（HTTP ${res.status}）` };
    }

    if (!res.ok || data.error) {
      showError(data.error || '分析失敗。');
      return;
    }

    showResult(data);
    if (isRealtime) {
      realtimeFrameCount += 1;
      if (realtimeFrameCount % 10 === 0) {
        await loadStats();
      }
    } else {
      realtimeFrameCount = 0;
      await loadStats();
      await loadHistory();
    }
  } catch (err) {
    showError(`網路錯誤：${err.message}`);
  } finally {
    if (!silentSpinner) showSpinner(false);
    analyzingNow = false;
  }
}

function showResult(data) {
  $('resultEmpty').classList.add('hidden');
  $('resultContent').classList.remove('hidden');

  const banner = $('resultBanner');
  if (!data.faces_detected) {
    setBanner(banner, 'warn', data.message);
  } else if (data.all_adults) {
    setBanner(banner, 'success', data.message);
  } else {
    setBanner(banner, 'danger', data.message);
  }

  $('resultImage').src = data.annotated_image;

  const list = $('faceList');
  list.innerHTML = '';
  data.faces.forEach((face, i) => {
    const div = document.createElement('div');
    div.className = 'face-item';

    let status = '年齡未知';
    let badgeClass = 'badge-minor';
    let icon = '?';

    if (face.has_age) {
      status = face.is_adult ? '成年 (18+)' : '未成年 (<18)';
      badgeClass = face.is_adult ? 'badge-adult' : 'badge-minor';
      icon = face.is_adult ? 'A' : 'M';
    }

    const ageText = face.has_age ? `年齡：${face.age}` : '年齡模型暫不可用';
    const idText = face.identity ? ` | 身分：${escapeHtml(face.identity)}` : '';

    div.innerHTML = `
      <div class="face-badge ${badgeClass}">${icon}</div>
      <div class="face-info">
        <strong>人臉 ${i + 1}：${status}</strong>
        <span>${ageText}${idText}</span>
      </div>
    `;
    list.appendChild(div);
  });
}

function setBanner(el, type, text) {
  el.className = `banner ${type}`;
  el.textContent = text;
}

function hideResult() {
  $('resultContent').classList.add('hidden');
  $('resultEmpty').classList.remove('hidden');
}

function showSpinner(on) {
  $('spinner').classList.toggle('hidden', !on);
}

function showError(msg) {
  $('resultEmpty').classList.remove('hidden');
  $('resultEmpty').textContent = `錯誤：${msg}`;
  $('resultContent').classList.add('hidden');
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

loadStats();
loadHistory();
