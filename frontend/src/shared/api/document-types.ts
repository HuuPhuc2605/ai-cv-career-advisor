export type DocumentRole = 'cv' | 'jd';
export type ParsedArtifact = { cvId: string; taskId: string; jobId: string; filename: string; data: Record<string, unknown>;
  revisionId?: string; confirmed?: boolean; superseded?: boolean };
