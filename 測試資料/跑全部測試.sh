#!/bin/zsh
# 在 Mac 上跑全部測試：每一段都用乾淨的資料重新啟動系統，先跑原本那套完整流程（確認沒改壞），再跑出圖全面測試、描述與連結測試、修正與解法測試、盲測。
# 用法：zsh 測試資料/跑全部測試.sh 批次編號      例：zsh 測試資料/跑全部測試.sh M10
# 不跑盲測：在前面加 NO_BLIND=1，例：NO_BLIND=1 zsh 測試資料/跑全部測試.sh M28
# 結果存在 測試報告/結果/<批次編號>_回歸.json、_出圖.json、_描述連結.json、_修正.json；畫面紀錄在 /tmp/macllm_ui.log。
# 原本的資料不會刪掉，會搬到 ~/MacLLM-test-data/ 底下。
set -u
B=${1:?請給批次編號，例如 M10}
ROOT=$(cd "$(dirname "$0")/.." && pwd)
APP=$ROOT/正式版; PY=$APP/.venv/bin/python; OUTDIR=$ROOT/測試報告/結果
mkdir -p ~/MacLLM-test-data "$OUTDIR"
fresh() {
  [ -f /tmp/macllm_8124.pid ] && kill $(cat /tmp/macllm_8124.pid) 2>/dev/null; sleep 2
  pkill -9 -f "run.py --port 8124" 2>/dev/null; sleep 1      # 上一段卡住沒停的也強制停掉
  [ -d "$APP/data" ] && mv "$APP/data" ~/MacLLM-test-data/data_$(date +%m%d_%H%M%S)
  (cd "$APP" && nohup "$PY" run.py --port 8124 --no-browser > /tmp/macllm_8124.log 2>&1 & echo $! > /tmp/macllm_8124.pid)
  for i in {1..30}; do curl -s -o /dev/null http://127.0.0.1:8124/ && return 0; sleep 1; done
  echo "系統沒有啟動，看 /tmp/macllm_8124.log"; exit 1
}
echo "\n===== $B 回歸測試（原本的整套流程）=====" | tee -a /tmp/macllm_ui.log
fresh; "$PY" -u "$ROOT/測試資料/回歸測試/完整流程測試.py" "$OUTDIR/${B}_回歸.json" 2>&1 | tee -a /tmp/macllm_ui.log
echo "\n===== $B 出圖全面測試 =====" | tee -a /tmp/macllm_ui.log
fresh; "$PY" -u "$ROOT/測試資料/出圖測試/出圖全面測試.py" "$OUTDIR/${B}_出圖.json" 2>&1 | tee -a /tmp/macllm_ui.log
echo "\n===== $B 描述與連結測試 =====" | tee -a /tmp/macllm_ui.log
fresh; "$PY" -u "$ROOT/測試資料/出圖測試/描述與連結測試.py" "$OUTDIR/${B}_描述連結.json" 2>&1 | tee -a /tmp/macllm_ui.log
echo "\n===== $B 修正與解法測試 =====" | tee -a /tmp/macllm_ui.log
fresh; "$PY" -u "$ROOT/測試資料/修正測試/修正與解法測試.py" "$OUTDIR/${B}_修正.json" 2>&1 | tee -a /tmp/macllm_ui.log
if [ "${NO_BLIND:-0}" != 1 ]; then
  echo "\n===== $B 盲測（gemma4 出的題目，只拿來打分數）=====" | tee -a /tmp/macllm_ui.log
  fresh; "$PY" -u "$ROOT/測試資料/盲測/盲測.py" "$OUTDIR/${B}_盲測.json" 2>&1 | tee -a /tmp/macllm_ui.log
fi
echo "\n===== $B 全部跑完 =====" | tee -a /tmp/macllm_ui.log
