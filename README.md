# MacLLM：離線 AI 產品手冊問答系統

放在 Mac mini 上、不連網也能用的產品手冊問答系統。用 Ollama 在本機跑模型，文件不會送到外面。

## 資料夾

| 資料夾 | 內容 |
|---|---|
| `正式版/` | 給客戶用的版本：登入、文件管理、權限、提問與出處、記憶、設定、Test 分頁 |
| `試驗版/` | 驗證用的版本：比較切法、批次測試、自動出題、找不到就往下找 |
| `文件/` | 專案框架、需求書及交付物、技術路線比較、資安框架、分潤約定、企劃書、開發紀錄 |
| `預覽頁/` | 做功能前給使用者挑做法的畫面預覽 |
| `參考書/` | 使用指導、文件切分指導書、STAIR 科普頁、《先讓他選，別讓他改》 |
| `測試資料/` | 測試用的手冊 PDF、真機測試截圖 |
| `圖片/` | 參考書用的插圖 |

## 在 Mac 上第一次拿下來

```
git clone https://github.com/yiheng226/MacLLM.git
cd MacLLM/正式版
xattr -dr com.apple.quarantine . && chmod +x Start.command Stop.command
```

之後點兩下 `Start.command` 啟動，`Stop.command` 停止。

## 之後每次更新

```
cd MacLLM
git pull
cd 正式版 && xattr -dr com.apple.quarantine . && chmod +x Start.command Stop.command
```

文件、帳號、對話都存在 `正式版/data/`，這個資料夾不在 GitHub 上，更新不會蓋掉。
