export const jobStateLabels: Record<string, string> = {
  UPLOADED: 'Đã tải lên',
  PENDING: 'Đang chờ',
  QUEUED: 'Đang chờ',
  RUNNING: 'Đang xử lý',
  GENERATING: 'Đang tạo',
  REVIEW: 'Cần duyệt',
  COMPLETED: 'Hoàn tất',
  FAILED: 'Có lỗi',
  STOPPED: 'Đã dừng',
  CANCELLED: 'Đã dừng',
};

export function jobStateLabel(state: string) {
  return jobStateLabels[state] || state;
}

export function isActiveJobState(state: string) {
  return ['PENDING', 'QUEUED', 'RUNNING', 'GENERATING'].includes(state);
}
