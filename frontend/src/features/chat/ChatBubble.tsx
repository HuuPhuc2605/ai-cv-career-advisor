import { useEffect, useRef, useState } from 'react';
import { MessageCircle, X } from 'lucide-react';
import { LiveChatPanel } from './LiveChatPanel';

export function ChatBubble() {
  const [opened, setOpened] = useState(false);
  const [visited, setVisited] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    if (!opened) { dialog.current?.close(); return; }
    dialog.current?.showModal();
    const previous = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => { document.body.style.overflow = previous; };
  }, [opened]);
  return <>
    <button className="advisor-bubble" aria-label="Mở chat tư vấn AI" aria-haspopup="dialog"
      aria-expanded={opened} aria-controls="advisor-popover" onClick={() => { setVisited(true); setOpened(true); }}>
      <MessageCircle size={24} aria-hidden="true" /><span>Tư vấn AI</span>
    </button>
    <dialog ref={dialog} id="advisor-popover" className="advisor-popover" aria-labelledby="advisor-popover-title"
      onCancel={event => { event.preventDefault(); setOpened(false); }} onClose={() => setOpened(false)}>
      <header className="advisor-popover-header"><div><strong id="advisor-popover-title">CVision AI</strong><p>Trợ lý nghề nghiệp của bạn</p></div>
        <button className="icon-button" autoFocus aria-label="Thu gọn chat tư vấn" onClick={() => setOpened(false)}><X size={22} /></button></header>
      <div className="advisor-popover-content">{visited && <LiveChatPanel compact />}</div>
    </dialog>
  </>;
}
