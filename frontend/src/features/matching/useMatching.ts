import { useCallback, useEffect, useRef, useState } from 'react';
import { readMatching, startMatching } from './api';
import type { MatchInput, MatchResponse, ReviewDocument } from './contracts';
import { ApiError } from '../../shared/api/client';

export function useMatching() {
  const [taskId, setTaskId] = useState('');
  const [reply, setReply] = useState<MatchResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [started, setStarted] = useState(false);
  const identity = useRef(crypto.randomUUID());
  const epoch = useRef(0);
  const input = useRef<MatchInput | null>(null);
  const document = useRef<ReviewDocument | null>(null);
  const signature = useRef('');
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const creating = useRef(false);
  const invalidate = useCallback(() => {
    epoch.current++; clearTimeout(timer.current); identity.current = crypto.randomUUID(); signature.current = '';
    input.current = null; document.current = null; creating.current = false; setStarted(false); setBusy(false); setTaskId(''); setReply(null); setError('');
  }, []);
  useEffect(() => () => { epoch.current++; clearTimeout(timer.current); }, []);
  function poll(id: string, generation: number) {
    const began = Date.now();
    setBusy(true); setError('');
    async function check() {
      if (!input.current || !document.current) return;
      try {
        const value = await readMatching(id, input.current, document.current);
        if (generation !== epoch.current) return;
        if (value.superseded) throw new Error('Đầu vào đã có phiên bản mới. Hãy kiểm tra và xác nhận lại nội dung.');
        setReply(value);
        if (value.state === 'COMPLETED') {
          if (!value.result) throw new Error('Kết quả đối chiếu chưa đầy đủ.');
          setBusy(false); return;
        }
        if (value.state === 'FAILED' || value.state === 'CANCELLED') {
          setBusy(false); setError('Lượt đối chiếu đã dừng. Kiểm tra phiên bản đầu vào và dịch vụ trước khi tạo lượt mới.'); return;
        }
        if (Date.now() - began > 10 * 60 * 1000) throw new Error('Đã chờ 10 phút. Bấm Kiểm tra kết quả để tiếp tục lượt này.');
        timer.current = setTimeout(() => void check(), 1200);
      } catch (error) {
        if (generation === epoch.current) { setBusy(false); setError(error instanceof Error ? error.message : 'Không lấy được kết quả.'); }
      }
    }
    void check();
  }
  async function start(next: MatchInput, cv: ReviewDocument, newRun = false) {
    if (busy || creating.current) return;
    const key = JSON.stringify(next);
    const changed = signature.current !== key || newRun;
    if (changed) { epoch.current++; clearTimeout(timer.current); identity.current = crypto.randomUUID(); setTaskId(''); setReply(null); }
    signature.current = key; input.current = next; document.current = cv;
    const generation = epoch.current;
    creating.current = true; setStarted(true); setBusy(true); setError('');
    try {
      const id = !changed && taskId ? taskId : await startMatching(next, identity.current);
      if (generation !== epoch.current) return;
      setTaskId(id); poll(id, generation);
    } catch (error) {
      if (generation === epoch.current) {
        setBusy(false); setError(error instanceof ApiError && error.status === 409 ? 'Đầu vào hoặc danh mục đã thay đổi. Xác nhận lại trước khi đối chiếu.' : error instanceof Error ? error.message : 'Không tạo được lượt đối chiếu.');
      }
    } finally { if (generation === epoch.current) creating.current = false; }
  }
  return { taskId, reply, busy, error, started, invalidate, start,
    resume: () => { if (taskId) { epoch.current++; clearTimeout(timer.current); poll(taskId, epoch.current); } } };
}
