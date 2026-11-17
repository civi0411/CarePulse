export interface NavItem {
  id: string
  label: string
}

export const navItems: NavItem[] = [
  { id: 'tong-quan', label: 'Tổng quan' },
  { id: 'luong-hoat-dong', label: 'Luồng hoạt động' },
  { id: 'ca-minh-hoa', label: 'Ca minh họa' },
  { id: 'ba-vai-tro', label: 'Ba vai trò' },
  { id: 'duyet-y-lenh', label: 'Duyệt y lệnh' },
  { id: 'ke-hoach-dieu-duong', label: 'Kế hoạch điều dưỡng' },
  { id: 'cho-xac-nhan', label: 'Đang chờ khoa xác nhận' },
]
