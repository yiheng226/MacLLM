# 使用說明書

- **Manual_Assistant_User_Guide.pdf**：給客戶看的英文使用說明，每個功能都有截圖，要按的地方畫了紅框和編號；第 3 章寫 Mac 擋住 Start 時怎麼辦。
- **工讀生安裝說明.pdf**：給負責安裝的工讀生（中文）：裝 Ollama 和模型、裝 Amphetamine 讓 Mac 不睡覺、貼指令把系統拿下來、點 Start、建管理員、打開開機自動啟動，最後有檢查清單。用 `產生工讀生安裝說明.py` 產生，截圖是在 Mac 上用瀏覽器截的。
- 截圖裡的公司、產品、人名都是假資料（測試資料/出圖測試 裡的 Printex 示範資料）。

## 畫面改了之後重做說明書

1. 啟動截圖用的假模型：`python3 截圖用假模型.py`（只在開發用的電腦上用，回答是照抄手冊的第一句，讓截圖看起來像真的在用）
2. 用一份乾淨的系統（沒有 data 資料夾）啟動在 8140：`OLLAMA_URL=http://127.0.0.1:11998 python3 run.py --port 8140 --no-browser`
3. 截圖：`python3 截圖程式.py`（截圖存在程式裡寫的 OUT 資料夾）
4. 組成 PDF：`python3 產生說明書.py <截圖資料夾> Manual_Assistant_User_Guide.pdf`
