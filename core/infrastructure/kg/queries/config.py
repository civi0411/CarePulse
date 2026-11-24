"""Cấu hình hiển thị trực quan Node và Edge cho Clinical Knowledge Graph."""

NODE_TYPE_CONFIG = {
    "Condition": {"color": "#ef4444", "size": 24, "icon": "activity", "label_vi": "Bệnh lý / ICD-10"},
    "Drug": {"color": "#3b82f6", "size": 20, "icon": "pill", "label_vi": "Dược chất"},
    "DrugClass": {"color": "#60a5fa", "size": 18, "icon": "layers", "label_vi": "Nhóm thuốc"},
    "Symptom": {"color": "#f59e0b", "size": 18, "icon": "alert-circle", "label_vi": "Triệu chứng lâm sàng"},
    "Evidence": {"color": "#fbbf24", "size": 16, "icon": "help-circle", "label_vi": "Bằng chứng hỏi bệnh"},
    "LabTest": {"color": "#10b981", "size": 18, "icon": "flask-conical", "label_vi": "Xét nghiệm LOINC"},
    "NursingProtocol": {"color": "#8b5cf6", "size": 20, "icon": "clipboard-list", "label_vi": "Quy trình điều dưỡng"},
    "HourlyTask": {"color": "#a78bfa", "size": 16, "icon": "clock", "label_vi": "Y lệnh theo giờ"},
    "OrganFunction": {"color": "#ec4899", "size": 18, "icon": "heart-pulse", "label_vi": "Chức năng cơ quan"},
    "SpecialtyHub": {"color": "#0284c7", "size": 22, "icon": "building", "label_vi": "Khoa / Trung tâm Chuyên khoa"},
    "DiseaseCluster": {"color": "#7c3aed", "size": 20, "icon": "layers", "label_vi": "Cụm bệnh liên khoa"},
    "PhysiologicalState": {"color": "#f43f5e", "size": 18, "icon": "heart", "label_vi": "Trạng thái sinh lý"},
    "NANDADiagnosis": {"color": "#9333ea", "size": 20, "icon": "book-open", "label_vi": "Chẩn đoán Điều dưỡng NANDA"},
    "NOCOutcome": {"color": "#06b6d4", "size": 18, "icon": "target", "label_vi": "Mục tiêu Chăm sóc NOC"},
    "NICIntervention": {"color": "#14b8a6", "size": 18, "icon": "check-square", "label_vi": "Can thiệp Điều dưỡng NIC"},
}

EDGE_RELATION_CONFIG = {
    "INTERACTS_WITH": {"color": "#ef4444", "width": 2.5, "dashed": False, "label_vi": "Tương tác thuốc (DDI)"},
    "DOSE_ADJUSTED_FOR": {"color": "#f97316", "width": 2.0, "dashed": True, "label_vi": "Chỉnh liều theo thận"},
    "CROSS_REACTS_WITH": {"color": "#dc2626", "width": 2.0, "dashed": True, "label_vi": "Dị ứng chéo"},
    "BELONGS_TO": {"color": "#93c5fd", "width": 1.5, "dashed": False, "label_vi": "Thuộc nhóm dược lý"},
    "PRESENTS_SYMPTOM": {"color": "#f59e0b", "width": 1.5, "dashed": False, "label_vi": "Biểu hiện triệu chứng"},
    "HAS_CANDIDATE_DDX": {"color": "#6366f1", "width": 1.5, "dashed": True, "label_vi": "Chẩn đoán phân biệt"},
    "INDICATES_WORKUP": {"color": "#10b981", "width": 2.0, "dashed": False, "label_vi": "Chỉ định cận lâm sàng"},
    "MONITORED_BY": {"color": "#34d399", "width": 1.5, "dashed": True, "label_vi": "Theo dõi xét nghiệm"},
    "TRIGGERS": {"color": "#8b5cf6", "width": 2.0, "dashed": False, "label_vi": "Kích hoạt phác đồ điều dưỡng"},
    "SCHEDULES": {"color": "#a78bfa", "width": 1.5, "dashed": False, "label_vi": "Lên lịch can thiệp theo giờ"},
    "IV_INCOMPATIBLE_WITH": {"color": "#e11d48", "width": 2.5, "dashed": True, "label_vi": "Tương kỵ đường truyền tĩnh mạch"},
    "MANAGED_BY_HUB": {"color": "#0284c7", "width": 2.0, "dashed": False, "label_vi": "Chuyên khoa quản lý"},
    "PART_OF_CLUSTER": {"color": "#7c3aed", "width": 2.0, "dashed": False, "label_vi": "Thuộc cụm bệnh liên khoa"},
    "LACTATION_RISK": {"color": "#f43f5e", "width": 2.0, "dashed": True, "label_vi": "Nguy cơ cho con bú (LactMed)"},
    "NOC_OUTCOME": {"color": "#06b6d4", "width": 1.5, "dashed": False, "label_vi": "Mục tiêu kết quả chăm sóc"},
    "NANDA_INTERVENTION": {"color": "#14b8a6", "width": 1.5, "dashed": False, "label_vi": "Can thiệp điều dưỡng"},
    "BYT_5948_CONTRAINDICATED": {"color": "#b91c1c", "width": 3.0, "dashed": False, "label_vi": "Chống chỉ định chính thức QĐ 5948/QĐ-BYT"},
}

