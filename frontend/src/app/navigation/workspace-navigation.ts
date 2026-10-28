import {
  FileCheck2,
  FileOutput,
  FileSearch,
  Github,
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
  { id: 'home', label: 'CV của tôi', icon: FileSearch },
  { id: 'analysis', label: 'Đối chiếu & bằng chứng', icon: FileCheck2 },
  { id: 'builder', label: 'Tạo CV & PDF', icon: FileOutput },
  { id: 'history', label: 'Lịch sử', icon: History },
  { id: 'chat', label: 'Tư vấn AI', icon: MessageCircle },
  { id: 'github', label: 'GitHub & CV', icon: Github },
  { id: 'account', label: 'Tài khoản & dữ liệu', icon: Settings2 },
];

export const demoNavigation: WorkspaceNavigationItem[] = [
  { id: 'home', label: 'Tổng quan', icon: FileSearch },
  { id: 'analysis', label: 'Phân tích CV', icon: FileCheck2 },
  { id: 'versions', label: 'Phiên bản CV', icon: History },
  { id: 'account', label: 'Tài khoản & dữ liệu', icon: Settings2 },
];
