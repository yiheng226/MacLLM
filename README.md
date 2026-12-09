# MacLLM：離線 AI 產品手冊問答系統

放在 Mac mini 上、不連網也能用的產品手冊問答系統。用 Ollama 在本機跑模型，文件不會送到外面。

## 資料夾

| 資料夾 | 內容 |
|---|---|
| `正式版/` | 給客戶用的版本：登入、文件管理、權限、提問與出處、記憶、設定、Test 分頁 |
| `試驗版/` | 驗證用的版本：比較切法、批次測試、自動出題、找不到就往下找 |
| `預覽頁/` | 做功能前給使用者挑做法的畫面預覽 |
| `測試資料/` | 測試用的手冊 PDF、真機測試截圖 |

## 在 Mac 上第一次拿下來

```
git clone https://github.com/yiheng226/MacLLM.git
cd MacLLM/正式版
xattr -dr com.apple.quarantine . && chmod +x *.command
```

之後點兩下這些檔案（都在 `正式版/` 裡）：

| 檔案 | 做什麼 |
|---|---|
| `Start.command` | 啟動（第一次會先安裝，要等幾分鐘） |
| `Stop.command` | 停止 |
| `Autostart On.command` | 打開「開機自動啟動」（見下面） |
| `Autostart Off.command` | 關掉「開機自動啟動」 |
| `Reset Password.command` | 管理員忘記密碼時，在這台 Mac 上重設 |

Mac 如果擋住不讓打開，就是上面那行 `xattr` 還沒跑（或更新後要再跑一次）。

## 客戶的 Mac：只拿正式版和說明書

在客戶那台 Mac 打開「終端機」，**一行一行貼，每貼一行按一次 Return**：

```
cd ~
git clone https://github.com/yiheng226/MacLLM.git
cd MacLLM
git config core.sparseCheckout true
printf '/正式版/\n/使用說明書/Manual_Assistant_User_Guide.pdf\n' > .git/info/sparse-checkout
git read-tree -mu HEAD
cd 正式版 && xattr -dr com.apple.quarantine . && chmod +x *.command
```

做的事依序是：整份下載 → 告訴 git 只要 `正式版/` 和那個 PDF → 把其他資料夾收掉 → 放行正式版裡的檔案。這個做法連舊版的 git 都能用。

完成後，個人資料夾（Finder 側邊欄有小房子的那個）裡的 `MacLLM` 只會有兩樣：`正式版/` 整個資料夾，和 `使用說明書/Manual_Assistant_User_Guide.pdf`。

### 已經整份下載過了怎麼辦

不用重新下載，在終端機一行一行貼：

```
cd ~/MacLLM
git config core.sparseCheckout true
printf '/正式版/\n/使用說明書/Manual_Assistant_User_Guide.pdf\n' > .git/info/sparse-checkout
git read-tree -mu HEAD
cd 正式版 && xattr -dr com.apple.quarantine . && chmod +x *.command
```

`正式版/data/`（帳號、文件、對話）不會被刪。

### 之後更新

```
cd ~/MacLLM
git pull
cd 正式版 && xattr -dr com.apple.quarantine . && chmod +x *.command
```
```
~/MacLLM/正式版/.venv/bin/python -c "import hashlib,sys; print(sys.version); print(hasattr(hashlib,'scrypt'))"
```
```
cd ~/MacLLM && git pull
rm -rf ~/MacLLM/正式版/.venv
```
更新時一樣只會拿這兩樣。

## 之後每次更新

```
cd MacLLM
git pull
cd 正式版 && xattr -dr com.apple.quarantine . && chmod +x *.command
```

文件、帳號、對話都存在 `正式版/data/`，這個資料夾不在 GitHub 上，更新不會蓋掉。

## 開機自動啟動

正式要用的那台 Mac 才需要打開，測試用的電腦不用。打開之後，這台 Mac 一登入就會在背景啟動，不會跳出視窗；萬一當掉，約 4 秒後會自己重新啟動。

**打開**

1. 先點兩下 `Start.command`，等它裝好、瀏覽器打開過一次（只需要做一次）
2. 關掉 Start 的終端機視窗
3. 點兩下 `Autostart On.command`，看到「Autostart is on.」按 Return 關掉視窗
4. 用瀏覽器打開 `http://127.0.0.1:8000` 確認可以用

**關掉**

1. 點兩下 `Autostart Off.command`，看到「Autostart is off」就完成了，背景那一個也會一起停止
2. 之後要用就照平常點兩下 Start

**注意**

- 打開自動啟動的時候，點 Stop 停不住它（停了會自己再起來），要停就點 Autostart Off
- 把資料夾搬到別的地方之後，要先點 Autostart Off、再點 Autostart On
- Ollama 也要設成開機啟動（Ollama 的 App 預設就會）；沒開的話系統照常啟動，只是答不出來
- 啟動失敗的原因記在 `正式版/data/autostart.log`

## 完整說明

- 中文：[正式版/README.md](正式版/README.md)
- 給客戶的英文說明書（有截圖）：[使用說明書/Manual_Assistant_User_Guide.pdf](使用說明書/Manual_Assistant_User_Guide.pdf)，開機自動啟動在第 6 章
