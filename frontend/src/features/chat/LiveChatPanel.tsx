import { useEffect, useRef, useState } from 'react';
import { ArrowUp, Copy, PanelLeft, Plus, Sparkles, Trash2 } from 'lucide-react';
import { createSession, listSessions, readSession, deleteSession, sendMessage, contextOptions } from './api';
import type { ChatContext, ChatSession, ChatTurn, ContextOption } from './api';

const kinds = { general: 'Tư vấn chung', cv: 'Theo CV đã xác nhận', matching: 'Theo kết quả đối chiếu', github:'Theo GitHub đã duyệt' };
export function LiveChatPanel({ compact = false, initialSessionId, initialQuestion }: { compact?: boolean; initialSessionId?:string; initialQuestion?: string }) {
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [selected, setSelected] = useState<ChatSession | null>(null);
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [kind, setKind] = useState<'general'|'cv'|'matching'>('general');
  const [choices, setChoices] = useState<ContextOption[]>([]);
  const [source, setSource] = useState('');
  const [title, setTitle] = useState('');
  const [question, setQuestion] = useState(initialQuestion ?? '');
  const [historyOpen, setHistoryOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState('');
  const [moreSessions, setMoreSessions] = useState(false);
  const [moreTurns, setMoreTurns] = useState(false);
  const [moreChoices, setMoreChoices] = useState(false);
  const [pending, setPending] = useState<{ requestId: string; question: string; language: 'vi' | 'en' } | null>(null);
  const creation = useRef<string | null>(null);
  const alive = useRef(true);
  const sourceGeneration = useRef(0);
  const scrollArea = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    const area = scrollArea.current;
    if (area) area.scrollTop = area.scrollHeight;
  }, [turns.at(-1)?.request_id, generating, pending]);
  useEffect(() => {
    const area = input.current;
    if (area) { area.style.height = 'auto'; area.style.height = `${Math.min(area.scrollHeight, 160)}px`; }
  }, [question]);
  useEffect(() => {
    alive.current = true;
    void listSessions().then(items => { if (alive.current) { setSessions(items); setMoreSessions(items.length === 20); } })
      .catch(e => { if (alive.current) setError(String(e.message)); });
    if(initialSessionId)void readSession(initialSessionId).then(data=>{if(alive.current){setSelected(data.session);setTurns(data.turns);}}).catch(e=>{if(alive.current)setError(String(e.message));});
    return () => { alive.current = false; };
  }, []);
  useEffect(() => {
    const generation = ++sourceGeneration.current;
    setChoices([]); setSource(''); setMoreChoices(false); creation.current = null;
    if (kind === 'general') return;
    void contextOptions(kind).then(items => { if (alive.current && generation === sourceGeneration.current) {
      setChoices(items); setMoreChoices(items.length === 20);
    } }).catch(e => { if (alive.current && generation === sourceGeneration.current) setError(String(e.message)); });
  }, [kind]);
  async function run(task: () => Promise<void>) {
    if (busy) return;
    setBusy(true); setError('');
    try { await task(); }
    catch (e) { if (alive.current) setError(e instanceof Error ? e.message : 'Không thể hoàn tất yêu cầu.'); }
    finally { if (alive.current) setBusy(false); }
  }
  async function open(session: ChatSession) {
    await run(async () => {
      const data = await readSession(session.id);
      if (alive.current) { setSelected(data.session); setTurns(data.turns); setPending(null); setQuestion(''); setMoreTurns(data.turns.length === 20); }
    });
  }
  async function send(retry = false, saved?: { requestId: string; question: string; language: 'vi' | 'en' }) {
    const body = saved || (retry ? pending : { requestId: crypto.randomUUID(), question: question.trim(), language: turns.at(-1)?.language || 'vi' });
    if (!body?.question) return;
    setPending(body);
    setGenerating(true);
    await run(async () => {
      let current = selected;
      if (!current) {
        creation.current ||= crypto.randomUUID();
        const context: ChatContext = kind === 'cv' ? { kind, cvRevisionId: source } : kind === 'matching' ? { kind, taskId: source } : { kind };
        current = await createSession({ id: creation.current, title: title.trim() || body.question.slice(0, 80), context });
        if (!alive.current) return;
        const created = current;
        setSelected(created); setSessions(old => [created, ...old.filter(s => s.id !== created.id)]);
        setMoreTurns(false); creation.current = null;
      }
      try {
        const turn = await sendMessage(current.id, body);
        if (alive.current) { setTurns(old => [...old.filter(t => t.request_id !== turn.request_id), turn]); setPending(null); setQuestion(''); }
      } catch (e) {
        // Refresh persisted status even if the HTTP reply was lost; keep same requestId for retry.
        try {
          const data = await readSession(current.id);
          if (alive.current) {
            setTurns(data.turns); setMoreTurns(data.turns.length === 20);
            if (data.turns.some(t => t.request_id === body.requestId && t.state === 'COMPLETED')) { setPending(null); setQuestion(''); return; }
          }
        } catch { /* The original failure remains visible. */ }
        throw e;
      }
    });
    if (alive.current) setGenerating(false);
  }
  const latest = turns.at(-1);
  const running = latest?.state === 'RUNNING';
  const canSend = !busy && !pending && !running && Boolean(question.trim()) && (Boolean(selected) || kind === 'general' || Boolean(source));
  function newChat() {
    setSelected(null); setTurns([]); setPending(null); setQuestion(''); setTitle(''); setError('');
    setMoreTurns(false); creation.current = null; setHistoryOpen(false);
    requestAnimationFrame(() => input.current?.focus());
  }
  return <section className={`advisor-page advisor-chatgpt ${compact ? 'is-compact' : ''} ${historyOpen ? 'advisor-history-open' : ''}`}>
    <header className="advisor-toolbar">
      <button className="icon-button" aria-label="Lịch sử hội thoại" aria-expanded={historyOpen} onClick={() => setHistoryOpen(v => !v)}><PanelLeft size={20} /></button>
      <div className="advisor-toolbar-title"><strong>{selected?.title || 'CVision AI'}</strong><span>{selected ? kinds[selected.context.kind] : 'Trợ lý nghề nghiệp'}</span></div>
      <button className="icon-button" aria-label="Cuộc chat mới" disabled={busy} onClick={newChat}><Plus size={21} /></button>
      {selected && <button className="icon-button" aria-label="Xóa cuộc chat" disabled={busy} onClick={() => void run(async () => {
        await deleteSession(selected.id); if (alive.current) { setSessions(old => old.filter(s => s.id !== selected.id)); newChat(); }
      })}><Trash2 size={18} /></button>}
    </header>
    <div className="advisor-layout">
      {historyOpen && <aside className="advisor-sidebar" aria-label="Các cuộc hội thoại">
        <button className="button secondary" disabled={busy} onClick={newChat}><Plus size={16} /> Cuộc chat mới</button>
        <span className="caption">Hội thoại gần đây</span>
        {!sessions.length && <p className="caption">Chưa có cuộc hội thoại.</p>}
        {sessions.map(item => <button key={item.id} className="advisor-history-item" aria-pressed={selected?.id === item.id} disabled={busy} onClick={() => {
          void open(item).then(() => setHistoryOpen(false));
        }}>{item.title}</button>)}
        {moreSessions && <button className="button plain" disabled={busy} onClick={() => void run(async () => {
          const items = await listSessions(sessions.at(-1)?.id); if (alive.current) { setSessions(old => [...old, ...items]); setMoreSessions(items.length === 20); }
        })}>Thêm hội thoại</button>}
      </aside>}
      <div className="advisor-conversation" aria-busy={busy}>
        <div className="advisor-messages" ref={scrollArea} aria-live="polite" role="log" aria-label="Nội dung hội thoại">
          {!selected && !pending && <div className="advisor-welcome"><span className="advisor-welcome-mark"><Sparkles size={26} /></span>
            <h2>Mình có thể giúp gì cho bạn?</h2><p>Cùng tìm hướng đi và làm rõ câu chuyện trong CV của bạn.</p>
            <div className="advisor-prompts">{['Mình nên cải thiện CV thế nào?', 'How can I prepare for a backend internship?', 'Gợi ý lộ trình học cho mình'].map(text =>
              <button key={text} onClick={() => { setQuestion(text); input.current?.focus(); }}>{text}</button>)}</div>
          </div>}
          {!selected && <details className="advisor-context-settings"><summary>Ngữ cảnh: {kinds[kind]}</summary><div className="advisor-form">
            <label htmlFor="chat-title">Tên cuộc chat (tùy chọn)</label><input id="chat-title" value={title} maxLength={120} disabled={busy || !!pending} onChange={e => { setTitle(e.target.value); creation.current = null; }} />
            <label htmlFor="chat-kind">Ngữ cảnh</label><select id="chat-kind" value={kind} disabled={busy || !!pending} onChange={e => setKind(e.target.value as 'general'|'cv'|'matching')}>
              {Object.entries(kinds).filter(([key])=>key!=='github').map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select>
            {kind !== 'general' && <><label htmlFor="chat-source">{kind === 'cv' ? 'Phiên bản CV' : 'Lượt đối chiếu hoàn tất'}</label>
              <select id="chat-source" value={source} disabled={busy || !!pending} onChange={e => { setSource(e.target.value); creation.current = null; }}><option value="">Chọn nguồn dữ liệu</option>
                {choices.map(item => <option key={item.id} value={item.id}>{item.label} · {new Date(item.time).toLocaleString('vi-VN')}</option>)}</select>
              {!choices.length && <p className="caption">Chưa có nguồn phù hợp. Bạn có thể tư vấn chung hoặc xác nhận CV trước.</p>}
              {moreChoices && <button className="button plain" disabled={busy} onClick={() => void run(async () => {
                const items = await contextOptions(kind, choices.at(-1)); if (alive.current) { setChoices(old => [...old, ...items]); setMoreChoices(items.length === 20); }
              })}>Thêm nguồn</button>}
            </>}
          </div></details>}
          {moreTurns && selected && <button className="button plain" disabled={busy} onClick={() => void run(async () => {
            const data = await readSession(selected.id, turns[0]?.id); if (alive.current) { setTurns(old => [...data.turns, ...old]); setMoreTurns(data.turns.length === 20); }
          })}>Tin nhắn cũ hơn</button>}
          {turns.map(turn => <article key={turn.request_id} className="advisor-turn">
            <div className="advisor-user-message"><span className="sr-only">Bạn: </span>{turn.question}</div>
            {turn.reply && <div className="advisor-assistant-message"><span className="sr-only">CVision AI: </span>
              {turn.reply.superseded && <p className="caption">CV có phiên bản mới hơn. Tạo chat mới để dùng bản mới.</p>}
              {turn.reply.blocks.map((block, index) => <div className="advisor-answer-block" key={index}>
                {['cv_fact', 'match_fact', 'self_report', 'rewrite'].includes(block.kind) && <small className="advisor-source-tag">{({ cv_fact: 'Từ CV', match_fact: 'Từ đối chiếu', self_report: 'Thông tin bạn cung cấp', rewrite: 'Gợi ý diễn đạt' } as Record<string, string>)[block.kind]}</small>}
                <p>{block.text}</p>
                {block.citations.length > 0 && <details className="advisor-citations"><summary>Xem dẫn chứng ({block.citations.length})</summary>
                  {block.citations.map(id => <div key={id}><small>{id}</small><p>{turn.reply?.sources[id]?.text}</p></div>)}
                </details>}
              </div>)}
              <button className="icon-button advisor-copy" aria-label="Sao chép phản hồi" onClick={() => void run(async () => {
                await navigator.clipboard.writeText(turn.reply?.blocks.map(b => b.text).join('\n\n') || '');
              })}><Copy size={16} /></button>
            </div>}
            {turn.state === 'FAILED' && <p className="warning-text">Lượt trả lời chưa hoàn tất. {turn.error_code === 'SOURCE_UNAVAILABLE' ? 'Nguồn không còn truy cập được; hãy tạo chat mới.' : 'Bạn có thể thử lại.'}</p>}
            {turn.state === 'RUNNING' && <p role="status">Đang xử lý hoặc chờ phục hồi lượt bị ngắt…</p>}
          </article>)}
          {pending && !turns.some(t => t.request_id === pending.requestId) && <div className="advisor-user-message">{pending.question}</div>}
          {generating && <p className="advisor-thinking" role="status"><span /> Đang trả lời…</p>}
        </div>
        <div className="advisor-composer-dock">
          {error && <p className="match-error" role="alert">{error}</p>}
          {running && selected && <button className="button plain" disabled={busy} onClick={() => void open(selected)}>Cập nhật trạng thái</button>}
          {(pending || latest?.state === 'FAILED') && !busy && <button className="button plain" disabled={running || latest?.error_code === 'SOURCE_UNAVAILABLE'} onClick={() => {
            if (!pending && latest) { void send(true, { requestId: latest.request_id, question: latest.question, language: latest.language }); return; }
            void send(true);
          }}>Thử lại cùng lượt</button>}
          <form className="advisor-composer" onSubmit={e => { e.preventDefault(); if (canSend) void send(); }}>
            <label className="sr-only" htmlFor="chat-question">Câu hỏi của bạn</label>
            <textarea ref={input} id="chat-question" value={question} maxLength={4000} disabled={busy || !!pending || running} onChange={e => setQuestion(e.target.value)} rows={1}
              placeholder="Hỏi bất cứ điều gì về CV và nghề nghiệp…" onKeyDown={e => {
                if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); if (canSend) void send(); }
              }} />
            <button type="submit" className="advisor-send" aria-label="Gửi câu hỏi" disabled={!canSend}><ArrowUp size={20} /></button>
          </form>
          <p className="advisor-footnote">AI có thể mắc lỗi. Kiểm tra lại lời khuyên và dẫn chứng.</p>
          <details className="advisor-privacy"><summary>Thông tin dữ liệu</summary><p>Câu hỏi, lịch sử gần đây và hồ sơ liên quan được gửi Google Gemini. Không tự áp dụng sửa CV.</p></details>
        </div>
      </div>
    </div>
  </section>;
}
