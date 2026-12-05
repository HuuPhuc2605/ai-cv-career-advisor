import { useEffect, useRef, useState } from 'react';
import { ArrowUp, Square, Sparkles, MessageSquare } from 'lucide-react';
type Message = {
  id: number;
  question: string;
  answer: string;
  state: 'streaming' | 'done' | 'interrupted';
};
const answers = {
  ats: 'Trong CV mẫu, React, JavaScript và responsive CSS là các từ khóa có dẫn chứng. Hãy dùng chúng trong mô tả dự án, gắn với công việc bạn đã thực hiện. Không thêm unit testing nếu bạn chưa có trải nghiệm để chứng minh.',
  gap: 'CV mẫu chưa có dẫn chứng về unit testing. Nếu đã viết kiểm thử, bạn có thể bổ sung công cụ và một ví dụ cụ thể. Với responsive UI, hãy làm rõ cách kiểm tra trên các kích thước màn hình. Đây là gợi ý bổ sung thông tin, không tự tạo kỹ năng.',
  general:
    'Ở bản demo, mình minh họa cách làm rõ mô tả dự án, từ khóa ATS và dẫn chứng kỹ năng. Các nhận xét dùng hồ sơ mẫu và chưa phân tích nội dung chỉnh sửa hoặc tệp cá nhân. Bạn luôn duyệt đề xuất trước khi áp dụng.',
};
export function ChatPanel() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [question, setQuestion] = useState('');
  const [busy, setBusy] = useState(false);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);
  const bottom = useRef<HTMLDivElement>(null);
  useEffect(
    () => () => {
      if (timer.current) clearInterval(timer.current);
    },
    [],
  );
  useEffect(() => {
    bottom.current?.scrollIntoView({ block: 'nearest', behavior: 'instant' });
  }, [messages.length]);
  function stop() {
    if (timer.current) clearInterval(timer.current);
    timer.current = null;
    setBusy(false);
    setMessages((old) =>
      old.map((message) =>
        message.state === 'streaming'
          ? { ...message, state: 'interrupted' }
          : message,
      ),
    );
  }
  function send(text: string) {
    if (!text.trim() || busy) return;
    const answer = /ats|từ khóa/i.test(text)
      ? answers.ats
      : /thiếu|gap|bổ sung|kỹ năng/i.test(text)
        ? answers.gap
        : answers.general;
    const id = Date.now();
    const reduced = window.matchMedia(
      '(prefers-reduced-motion: reduce)',
    ).matches;
    setQuestion('');
    setMessages((old) => [
      ...old,
      {
        id,
        question: text,
        answer: reduced ? answer : '',
        state: reduced ? 'done' : 'streaming',
      },
    ]);
    if (reduced) return;
    setBusy(true);
    let index = 0;
    timer.current = setInterval(() => {
      if (document.hidden) return;
      index += 4;
      setMessages((old) =>
        old.map((message) =>
          message.id === id
            ? {
                ...message,
                answer: answer.slice(0, index),
                state: index >= answer.length ? 'done' : 'streaming',
              }
            : message,
        ),
      );
      if (index >= answer.length) {
        if (timer.current) clearInterval(timer.current);
        timer.current = null;
        setBusy(false);
      }
    }, 24);
  }
  return (
    <section className="panel chat-box">
      <div className="panel-title">
        <span className="icon-tile">
          <Sparkles size={22} />
        </span>
        <div>
          <h2>CVision AI Assistant</h2>
          <p>Cùng bạn làm rõ bước tiếp theo.</p>
        </div>
        <span className="badge">CHAT DEMO</span>
      </div>
      <div className="chat-scroll">
        <div className="chat-intro">
          <span className="chat-avatar">
            <Sparkles size={18} />
          </span>
          <div>
            <strong>Một khởi đầu tốt. Cùng làm CV rõ nét hơn nhé!</strong>
            <p>
              CV mẫu có nền tảng React và JavaScript. Phần dự án là điểm sáng;
              hãy làm rõ vai trò và cách triển khai giao diện.
            </p>
            <div className="assistant-callout">
              <MessageSquare size={16} />
              <span>Mọi đề xuất đều cần bạn xem lại và duyệt.</span>
            </div>
          </div>
        </div>
        {messages.map((message) => (
          <div key={message.id} className="message-pair">
            <div className="question-bubble">{message.question}</div>
            <div className="answer-bubble">
              <Sparkles size={17} />
              <p>
                {message.answer}
                {message.state === 'streaming' && (
                  <span className="cursor" aria-hidden="true">
                    ▍
                  </span>
                )}
                {message.state === 'interrupted' && (
                  <small className="warning-text">
                    Đã dừng · Phản hồi chưa hoàn tất
                  </small>
                )}
              </p>
            </div>
          </div>
        ))}
        <div ref={bottom} />
      </div>
      <div className="chat-composer">
        <div className="chips">
          <button disabled={busy} onClick={() => send('Tối ưu từ khóa ATS')}>
            Từ khóa ATS <ArrowUp size={12} />
          </button>
          <button disabled={busy} onClick={() => send('Mình cần bổ sung gì?')}>
            Mình cần bổ sung gì? <ArrowUp size={12} />
          </button>
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            send(question);
          }}
        >
          <label className="sr-only" htmlFor="question">
            Câu hỏi cho trợ lý demo
          </label>
          <input
            id="question"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            maxLength={500}
            placeholder="Hỏi AI về CV mẫu…"
          />
          {busy ? (
            <button
              type="button"
              className="send-button"
              aria-label="Dừng phản hồi"
              onClick={stop}
            >
              <Square size={15} />
            </button>
          ) : (
            <button
              className="send-button"
              aria-label="Gửi câu hỏi"
              disabled={!question.trim()}
            >
              <ArrowUp size={18} />
            </button>
          )}
        </form>
        <span className="caption tiny" role="status">
          {busy
            ? 'Đang tạo phản hồi mẫu…'
            : 'Dữ liệu minh họa · Không tự áp dụng chỉnh sửa'}
        </span>
      </div>
    </section>
  );
}
