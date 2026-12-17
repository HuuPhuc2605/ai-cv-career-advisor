import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError } from '../../shared/api/client';
import { readComparison, startComparison } from './api';
import type { ComparisonInput, ComparisonResponse, ReviewDocument } from './contracts';

export function useComparison() {
  const [comparisonId, setComparisonId] = useState('');
  const [reply, setReply] = useState<ComparisonResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [started, setStarted] = useState(false);
  const identity = useRef(crypto.randomUUID());
  const epoch = useRef(0);
  const input = useRef<ComparisonInput | null>(null);
  const cv = useRef<ReviewDocument | null>(null);
  const signature = useRef('');
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const creating = useRef(false);

  const invalidate = useCallback(() => {
    epoch.current++;
    clearTimeout(timer.current);
    identity.current = crypto.randomUUID();
    input.current = null;
    cv.current = null;
    signature.current = '';
    creating.current = false;
    setComparisonId('');
    setReply(null);
    setBusy(false);
    setStarted(false);
    setError('');
  }, []);

  useEffect(() => () => { epoch.current++; clearTimeout(timer.current); }, []);

  function poll(id: string, generation: number) {
    const began = Date.now();
    setBusy(true);
    setError('');
    async function check() {
      if (!cv.current) return;
      try {
        const value = await readComparison(id, cv.current, input.current?.cvRevisionId || '');
        if (generation !== epoch.current) return;
        setReply(value);
        if (value.state === 'COMPLETED' || value.state === 'FAILED') {
          setBusy(false);
          return;
        }
        if (Date.now() - began > 10 * 60 * 1000) throw new Error('Đã chờ 10 phút. Bấm kiểm tra kết quả để tiếp tục lượt này.');
        timer.current = setTimeout(() => void check(), 1200);
      } catch (error) {
        if (generation === epoch.current) {
          setBusy(false);
          setError(error instanceof Error ? error.message : 'Không lấy được kết quả so sánh.');
        }
      }
    }
    void check();
  }

  async function start(next: ComparisonInput, document: ReviewDocument, newRun = false) {
    if (busy || creating.current) return;
    const key = JSON.stringify(next);
    const changed = signature.current !== key || newRun;
    if (changed) {
      epoch.current++;
      clearTimeout(timer.current);
      identity.current = crypto.randomUUID();
      setComparisonId('');
      setReply(null);
    }
    signature.current = key;
    input.current = next;
    cv.current = document;
    const generation = epoch.current;
    creating.current = true;
    setStarted(true);
    setBusy(true);
    setError('');
    try {
      const createComparison = async () => {
        try {
          return await startComparison(next, identity.current);
        } catch (error) {
          if (!(error instanceof ApiError) || error.status !== 409) throw error;
          // Keep the same idempotency identity. The serialized RPC owns the
          // retry race; changing it here turns one submission into a new
          // comparison and can create the misleading duplicate/conflict error.
          return startComparison(next, identity.current);
        }
      };
      const id = !changed && comparisonId ? comparisonId : await createComparison();
      if (generation !== epoch.current) return;
      setComparisonId(id);
      poll(id, generation);
    } catch (error) {
      if (generation === epoch.current) {
        const conflict = error instanceof ApiError && error.status === 409;
        if (conflict) {
          // The backend rejected this identity because it already belongs to
          // another payload. Keep the selected documents, but force a fresh
          // identity on the next user-initiated start.
          identity.current = crypto.randomUUID();
          signature.current = '';
          setComparisonId('');
          setReply(null);
          setStarted(false);
        }
        setBusy(false);
        setError(error instanceof ApiError && error.status === 409
          ? 'Đầu vào đã thay đổi hoặc lượt so sánh đã tồn tại. Hãy xác nhận lại trước khi chạy.'
          : error instanceof Error ? error.message : 'Không tạo được lượt so sánh.');
      }
    } finally {
      if (generation === epoch.current) creating.current = false;
    }
  }

  return {
    comparisonId, reply, busy, error, started, invalidate, start,
    resume: () => {
      if (comparisonId && cv.current) {
        epoch.current++;
        clearTimeout(timer.current);
        poll(comparisonId, epoch.current);
      }
    },
  };
}
