import { BookOpen, FileCheck, LayoutDashboard, ScrollText, Users } from 'lucide-react';

export const adminNavigation = [
  { id: 'overview', path: '/admin', label: 'Tổng quan', title: 'Tổng quan hệ thống', description: 'Theo dõi tài khoản, nguồn tham chiếu và tình trạng các dịch vụ.', icon: LayoutDashboard },
  { id: 'users', path: '/admin/users', label: 'Tài khoản', title: 'Quản lý tài khoản', description: 'Kiểm soát quyền truy cập và trạng thái tài khoản.', icon: Users },
  { id: 'catalog', path: '/admin/catalog', label: 'Nghề & kỹ năng', title: 'Danh mục nghề & kỹ năng', description: 'Quản lý tiêu chí nghề nghiệp và các phiên bản nguồn tham chiếu.', icon: BookOpen },
  { id: 'sample_jd', path: '/admin/sample-jds', label: 'JD mẫu', title: 'Thư viện JD mẫu', description: 'Kiểm duyệt nguồn tuyển dụng trước khi đưa vào sử dụng.', icon: FileCheck },
  { id: 'audit', path: '/admin/audit', label: 'Nhật ký', title: 'Nhật ký quản trị', description: 'Tra cứu các thay đổi tài khoản và nguồn tham chiếu.', icon: ScrollText },
] as const;
export type AdminSection = typeof adminNavigation[number]['id'];
