# 區域網測驗系統

一個基於 Flask 的區域網選擇題測驗系統，支持批量管理用戶和題目，以及成績查看功能。

## 功能特點

1. **批量增加用戶**：支持通過 CSV/Excel 文件批量導入學生和教師賬號
2. **批量增加題目**：支持通過 CSV/Excel 文件批量導入選擇題
3. **修改題目**：提供網頁界面添加、編輯和刪除題目
4. **成績查看**：教師可按班級/組別篩選查看學生的考試成績
5. **區域網訪問**：支持區域網內所有設備訪問

## 安裝步驟

### 1. 安裝依賴

```bash
cd /workspace/quiz_system
pip install -r requirements.txt
```

### 2. 運行系統

```bash
python app.py
```

系統將啟動在 `http://0.0.0.0:5000`，區域網內的其他設備可以通過 `http://<你的IP>:5000` 訪問。

### 3. 默認登錄賬號

- 用戶名：`admin`
- 密碼：`admin123`

## 使用說明

### 批量導入用戶格式

創建 CSV 或 Excel 文件，包含以下列：

| username | password | role | group_name |
|----------|----------|------|------------|
| student1 | pass123  | student | 三年一班 |
| student2 | pass123  | student | 三年一班 |
| teacher1 | pass123  | teacher | 教師組 |

- `username`: 用戶名（唯一）
- `password`: 密碼
- `role`: 角色（`student` 或 `teacher`）
- `group_name`: 組別/班級名稱

### 批量導入題目格式

創建 CSV 或 Excel 文件，包含以下列：

| content | option_a | option_b | option_c | option_d | answer |
|---------|----------|----------|----------|----------|--------|
| 1+1=? | 1 | 2 | 3 | 4 | B |
| 中國首都是？| 上海 | 廣州 | 北京 | 深圳 | C |

- `content`: 題目內容
- `option_a` ~ `option_d`: 四個選項
- `answer`: 正確答案（A/B/C/D）

### 教師功能

1. **用戶管理**：批量導入學生賬號，查看用戶列表
2. **題目管理**：批量導入題目，或手動添加/編輯/刪除題目
3. **成績查看**：按班級篩選查看學生的考試成績和正確率

### 學生功能

1. **參加測驗**：在線完成所有題目的選擇題測驗
2. **查看結果**：提交後立即顯示得分

## 技術棧

- **後端**: Flask + SQLAlchemy
- **數據庫**: SQLite
- **前端**: Bootstrap 5
- **數據處理**: Pandas (支持 CSV/Excel)

## 目錄結構

```
quiz_system/
├── app.py                 # 主應用程序
├── requirements.txt       # Python 依賴
├── database.db           # SQLite 數據庫（運行後自動生成）
├── uploads/              # 臨時上傳文件目錄
└── templates/            # HTML 模板
    ├── login.html
    ├── dashboard.html
    ├── manage_users.html
    ├── manage_questions.html
    ├── take_quiz.html
    └── view_results.html
```

## 注意事項

1. 首次運行會自動創建數據庫和默認教師賬號
2. 上傳的 CSV/Excel 文件會在處理後自動刪除
3. 確保防火牆允許 5000 端口訪問以便區域網訪問
4. 生產環境建議使用 Gunicorn 等 WSGI 服務器部署
