# 使用說明書

- **Manual_Assistant_User_Guide.pdf**：給客戶看的英文使用說明，每個功能都有截圖，要按的地方畫了紅框和編號；第 3 章寫 Mac 擋住 Start 時怎麼辦。
- **工讀生安裝說明.pdf**：給負責安裝的工讀生，全英文、字很少，每一步都有圖（網頁是在 Mac 上真的截圖，Mac 本身的視窗是照實際畫面畫的示意圖）：怎麼開 Terminal、怎麼貼指令、裝 Python、裝 Ollama 和模型、裝 Amphetamine、下載系統、Start、建管理員、開機自動啟動、檢查清單。用 `產生工讀生安裝說明.py` 產生。
- 截圖裡的公司、產品、人名都是假資料（測試資料/出圖測試 裡的 Printex 示範資料）。

## 畫面改了之後重做說明書

在 Mac 上做（截圖用真的模型，回答就是客戶會看到的樣子）：

1. 先裝好 `gemma4:e4b` 和 `nomic-embed-text`
2. 用一份乾淨的資料啟動在 8140（不會動到原本的資料）：在 `正式版` 執行 `MACLLM_DATA=/tmp/說明書資料 .venv/bin/python run.py --port 8140 --no-browser`
3. 截圖（會開 Chrome 自己操作，約 10 分鐘）：`python 截圖程式.py <截圖資料夾>`
4. 組成 PDF：`python3 產生說明書.py <截圖資料夾> Manual_Assistant_User_Guide.pdf`

`截圖用假模型.py` 只給沒有 Ollama 的電腦試畫面流程用，它不會用工具查資料，不要拿來拍說明書。
