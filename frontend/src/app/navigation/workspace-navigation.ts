import {
  ClipboardList,
  FileCheck2,
  FileOutput,
  FileSearch,
  History,
  MessageCircle,
  Settings2,
} from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import type { WorkspaceView } from '../../pages/WorkspacePage';

export type WorkspaceNavigationItem = {
  id: WorkspaceView;
  label: string;
  icon: LucideIcon;
};

export const userNavigation: WorkspaceNavigationItem[] = [
  { id: 'home', label: 'CV, Đối chiếu & Bằng chứng', icon: FileCheck2 },
  { id: 'history', label: 'Lịch sử CV', icon: History },
  { id: 'builder', label: 'GitHub, CV & Tạo PDF', icon: FileOutput },
  { id: 'chat', label: 'Lịch sử tư vấn AI', icon: MessageCircle },
  { id: 'interview', label: 'Luyện tập phỏng vấn', icon: ClipboardList },
  { id: 'account', label: 'Tài khoản & dữ liệu', icon: Settings2 },
];

export const demoNavigation: WorkspaceNavigationItem[] = [
  { id: 'home', label: 'Tổng quan', icon: FileSearch },
  { id: 'analysis', label: 'Phân tích CV', icon: FileCheck2 },
  { id: 'versions', label: 'Phiên bản CV', icon: History },
  { id: 'account', label: 'Tài khoản & dữ liệu', icon: Settings2 },
];
