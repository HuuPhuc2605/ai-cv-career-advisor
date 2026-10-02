'use strict';
const $ = (selector) => document.querySelector(selector);
const selectedFiles = { cv: null, jd: null };
let mode = 'jd';
let streamTimer = null;
let streamResolve = null;
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
const analysisText = $('#stream-text').textContent;

function renderFiles() {
  $('#files').replaceChildren();
  for (const [kind, file] of Object.entries(selectedFiles)) {
    if (!file || (kind === 'jd' && mode === 'cv')) continue;
    const row = document.createElement('div');
    row.className = 'file-item';
    const label = document.createElement('span');
    label.textContent = `${kind.toUpperCase()}: ${file.name}`;
    const remove = document.createElement('button');
    remove.textContent = '×';
    remove.setAttribute('aria-label', `Bỏ tệp ${kind.toUpperCase()}`);
    remove.onclick = () => { selectedFiles[kind] = null; $(`#${kind}-file`).value = ''; renderFiles(); };
    row.append(label, remove);
    $('#files').append(row);
  }
}

function selectFile(kind, file) {
  if (!file) return;
  const extensions = kind === 'cv' ? /\.(pdf|docx)$/i : /\.(pdf|docx|txt)$/i;
  if (!extensions.test(file.name) || file.size > 10 * 1024 * 1024) {
    $('#upload-status').textContent = `${kind.toUpperCase()}: chọn tệp đúng định dạng và không quá 10 MB.`;
    return;
  }
  selectedFiles[kind] = file;
  $('#upload-status').textContent = 'Tệp đã chọn trên thiết bị. Chưa gửi lên máy chủ.';
  renderFiles();
}
for (const kind of ['cv', 'jd']) $(`#${kind}-file`).addEventListener('change', (event) => selectFile(kind, event.target.files[0]));
document.querySelectorAll('[data-mode]').forEach((button) => button.addEventListener('click', () => {
  mode = button.dataset.mode;
  document.querySelectorAll('[data-mode]').forEach((tab) => { tab.classList.toggle('active', tab === button); tab.setAttribute('aria-pressed', String(tab === button)); });
  $('#jd-label').hidden = mode === 'cv';
  $('#drop-zone h3').textContent = mode === 'cv' ? 'Tải lên CV' : 'Tải lên CV & JD';
  $('#upload-status').textContent = '';
  renderFiles();
}));
const dropZone = $('#drop-zone');
for (const type of ['dragenter', 'dragover']) dropZone.addEventListener(type, (event) => { event.preventDefault(); dropZone.classList.add('dragging'); });
dropZone.addEventListener('dragleave', (event) => { if (!dropZone.contains(event.relatedTarget)) dropZone.classList.remove('dragging'); });
dropZone.addEventListener('drop', (event) => {
  event.preventDefault(); dropZone.classList.remove('dragging');
  const files = [...event.dataTransfer.files];
  if (files.length > (mode === 'cv' ? 1 : 2)) { $('#upload-status').textContent = 'Chọn tối đa một CV và một JD. Tệp đầu tiên là CV, tệp thứ hai là JD.'; return; }
  files.forEach((file, index) => selectFile(index === 0 ? 'cv' : 'jd', file));
});

function stopStream() {
  clearInterval(streamTimer);
  streamTimer = null;
  if (streamResolve) { streamResolve(); streamResolve = null; }
  document.querySelectorAll('.streaming').forEach((element) => element.classList.remove('streaming'));
}
function streamText(element, text) {
  stopStream();
  if (reducedMotion.matches) { element.textContent = text; return Promise.resolve(); }
  element.textContent = '';
  element.classList.add('streaming');
  let index = 0;
  return new Promise((resolve) => {
    streamResolve = resolve;
    streamTimer = setInterval(() => {
      if (document.hidden) return;
      index += 3;
      element.textContent = text.slice(0, index);
      if (index >= text.length) stopStream();
    }, 22);
  });
}
async function playDemo() {
  $('#how').scrollIntoView({ behavior: reducedMotion.matches ? 'instant' : 'smooth' });
  await streamText($('#stream-text'), analysisText);
}
$('#watch-demo').addEventListener('click', playDemo);
$('#replay').addEventListener('click', playDemo);
$('#analyze').addEventListener('click', () => {
  if (!selectedFiles.cv) { $('#upload-status').textContent = 'Hãy chọn CV để bắt đầu.'; $('#cv-file').focus(); return; }
  if (mode === 'jd' && !selectedFiles.jd) { $('#upload-status').textContent = 'Hãy chọn JD hoặc chuyển sang chế độ Chỉ CV.'; $('#jd-file').focus(); return; }
  $('#upload-status').textContent = 'Đây là bản demo: kết quả bên dưới dùng hồ sơ mẫu, chưa phân tích tệp của bạn.';
  playDemo();
});
const responses = {
  ats: 'Trong hồ sơ mẫu, React, JavaScript và responsive UI là các từ khóa liên quan đến JD. Hãy đặt chúng trong mô tả dự án có dẫn chứng. Không thêm kỹ năng bạn chưa sử dụng chỉ để khớp từ khóa.',
  gap: 'JD mẫu yêu cầu unit testing nhưng CV mẫu chưa có dẫn chứng. Nếu bạn đã viết kiểm thử, hãy bổ sung công cụ và ví dụ cụ thể. Nếu chưa, đây có thể là mục tiêu học tập tiếp theo. Phần responsive UI nên mô tả rõ cách triển khai.',
  edit: 'Bạn có thể làm rõ mô tả dự án: “Xây dựng giao diện quản lý công việc bằng React, tích hợp API và triển khai CSS responsive.” Đề xuất giữ nguyên dữ kiện của CV mẫu; hãy xem và duyệt ở phần so sánh.',
  general: 'Trong bản demo này, mình có thể minh họa tối ưu từ khóa ATS, đối chiếu kỹ năng hoặc chỉnh sửa mô tả dự án. Hãy thử hỏi về một trong các chủ đề đó. Phân tích CV cá nhân sẽ cần kết nối backend AI.'
};
async function sendMessage(question, topic) {
  stopStream();
  const block = document.createElement('div'); block.className = 'reply';
  const heading = document.createElement('p'); heading.className = 'reply-question'; heading.textContent = question;
  const answer = document.createElement('p'); block.append(heading, answer); $('#chat-replies').append(block);
  const key = topic || (/ats|từ khóa/i.test(question) ? 'ats' : /thiếu|bổ sung|gap|kỹ năng/i.test(question) ? 'gap' : /sửa|dự án|tối ưu/i.test(question) ? 'edit' : 'general');
  await streamText(answer, responses[key]);
}
document.querySelectorAll('[data-prompt]').forEach((button) => button.addEventListener('click', () => sendMessage(button.textContent.replace(' ↗', ''), button.dataset.prompt)));
$('#chat-form').addEventListener('submit', (event) => { event.preventDefault(); const question = $('#chat-input').value.trim(); if (!question) return; $('#chat-input').value = ''; sendMessage(question); });
$('#approve').addEventListener('click', () => {
  const approved = $('#approve').getAttribute('aria-pressed') === 'true';
  $('#approve').setAttribute('aria-pressed', String(!approved));
  $('#approve').textContent = approved ? '✓ Duyệt đề xuất mẫu' : '↶ Hoàn tác duyệt';
  $('.optimized .paper-label .pill').textContent = approved ? 'Chờ bạn duyệt' : 'Đã duyệt';
  $('#approve-status').textContent = approved ? 'Đã hoàn tác. Đề xuất đang chờ duyệt.' : 'Đã duyệt đề xuất minh họa. Bản CV gốc vẫn được giữ nguyên.';
});
window.addEventListener('pagehide', stopStream);
