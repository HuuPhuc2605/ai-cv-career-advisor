export type AnalysisMode = 'career_reference' | 'specific_jd';
export function inferMode(hasJd: boolean): AnalysisMode {
  return hasJd ? 'specific_jd' : 'career_reference';
}
export function validateDocument(file: {
  name: string;
  size: number;
}): string | null {
  if (!/\.(pdf|docx)$/i.test(file.name)) return 'Chỉ hỗ trợ tệp PDF hoặc DOCX.';
  if (file.size === 0) return 'Tệp trống. Hãy chọn một tệp khác.';
  if (file.size > 10 * 1024 * 1024)
    return 'Tệp vượt quá 10 MB. Hãy chọn một tệp nhỏ hơn.';
  return null;
}
