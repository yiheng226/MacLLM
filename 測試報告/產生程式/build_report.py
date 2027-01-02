from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.formatting.rule import FormulaRule
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.hyperlink import Hyperlink
OUT = "/home/claude/macllm/測試報告/測試報告.xlsx"
MAC = "MacBook Pro（mac-home，M5、16GB、macOS 26.5）＋ Chrome"
CLOUD = "開發環境（雲端）＋ 無畫面瀏覽器"
REAL = "回答 phi4-mini、找資料 nomic-embed-text、出題 gemma4:e4b"
THINK = "回答 gemma4:e4b（會思考）、找資料 nomic-embed-text、出題 gemma4:e4b"
THINK2 = "回答 gemma4:e4b（會思考）、找資料 nomic-embed-text"
VER36 = "7fcfc47"
FAKE = "假模型（照固定規則回答）"
# 批次：編號, 日期時間, 測什麼, 機器, 模型, 程式版本, 開畫面, 有明細, 通過(沒明細時), 失敗(沒明細時), 備註
VER51 = "f3e8c28"
VER52 = "02f8a26"; VER55 = "8d54dc6"
import json as _j9
R59_ = _j9.load(open("/home/claude/macllm/測試報告/結果/M59_報告用.json"))
B = [
 ("B01","2026-10-04～10-07","正式版後端（帳號、文件、提問、權限、設定）",CLOUD,FAKE,"10 月打包版","否",False,119,0,"只剩總數，明細在環境更換時遺失"),
 ("B02","2026-10-04～10-07","正式版畫面（提問、出處、文件管理、權限、設定）",CLOUD,FAKE,"10 月打包版","否",False,94,0,"只剩總數，明細在環境更換時遺失"),
 ("B03","2026-10-04～10-07","正式版文件頁拖曳、右鍵、固定窗格",CLOUD,FAKE,"10 月打包版","否",False,44,0,"只剩總數，明細在環境更換時遺失"),
 ("B04","2026-10-04～10-07","試驗版後端（切法、找資料、往下找、前後段）",CLOUD,FAKE,"10 月打包版","否",False,58,0,"只剩總數，明細在環境更換時遺失"),
 ("B05","2026-10-04～10-07","試驗版畫面",CLOUD,FAKE,"10 月打包版","否",False,40,0,"只剩總數，明細在環境更換時遺失"),
 ("B06","2026-10-04～10-07","啟動檔 Start、Stop",CLOUD,"不需模型","10 月打包版","否",False,14,0,"只剩總數，明細在環境更換時遺失"),
 ("B07","2026-10-04～10-07","升級時現有使用者自動取得權限",CLOUD,"不需模型","10 月打包版","否",False,7,0,"只剩總數，明細在環境更換時遺失"),
 ("B08","2026-10-07","Test 分頁後端",CLOUD,FAKE,"10/7 打包版","否",False,41,0,"只剩總數"),
 ("B09","2026-10-07","Test 分頁畫面",CLOUD,FAKE,"10/7 打包版","否",False,31,1,"失敗那 1 項是測試把故意送錯的請求記成錯誤，不是程式問題；只剩總數"),
 ("B10","2026-10-15","Word 與刪除對話：後端",CLOUD,FAKE,"10/15 打包版","否",False,38,0,"只剩總數"),
 ("B11","2026-10-15","Word 與刪除對話：畫面",CLOUD,FAKE,"10/15 打包版","否",False,29,0,"只剩總數；同時重跑 Test 分頁後端 41 項全過"),
 ("B12","2026-11-28 約 01:25","預覽頁：打字推薦字、品項出圖、登錄品項",CLOUD,"不需模型（預覽頁）","0984176","否",False,34,0,"第一次跑 32 過 2 失敗：Esc 會重新跳出推薦字（已修）、1 項測試寫錯"),
 ("B13","2026-11-28 約 13:05","預覽頁：品項改成牌子、型號、照片必填",CLOUD,"不需模型（預覽頁）","f277004","否",False,38,0,""),
 ("B14","2026-11-28 約 13:20","預覽頁：推薦整句問題（像 Google）",CLOUD,"不需模型（預覽頁）","8b9a83e","否",False,36,0,"中間 3 項失敗都是測試的等待寫法不對，修測試後全過"),
 ("M01","2026-11-28 13:45","第一次真模型測試（直接呼叫系統，沒開畫面）",MAC,REAL,"8b9a83e","否",True,None,None,"測試手冊只有 3 頁，找資料和往下找沒被真正考到"),
 ("M02","2026-11-28 14:06","第一次開畫面的完整流程",MAC,REAL,"8b9a83e","是",True,None,None,""),
 ("M03","2026-11-28 14:11","截圖檢查各頁畫面（你回報跑版後）",MAC,"不需模型","8b9a83e","否（截圖）",True,None,None,"之後你要求所有測試都開畫面"),
 ("M04","2026-11-28 14:17","修跑版後的畫面檢查（不同視窗寬度）",MAC,"不需模型","3fa7166","是",True,None,None,""),
 ("M05","2026-11-28 14:20","修跑版後的完整流程（確認沒改壞）",MAC,REAL,"3fa7166","是",True,None,None,""),
 ("B15","2026-11-28 約 14:50","正式版：圖片併入品項、出圖兩種方式、推薦問題（後端＋畫面）",CLOUD,FAKE,"deca137","否",True,None,None,"先在開發環境抓程式錯誤；準確率以 M06 真模型為準"),
 ("M06","2026-11-28 15:00","出圖比較（乙、丙）＋推薦問題準不準",MAC,"回答 phi4-mini、找資料 nomic-embed-text","deca137","是",True,None,None,"準確率和速度見「出圖比較」「推薦問題」兩頁"),
 ("M07","2026-11-28 15:05","加了出圖和推薦問題之後的完整流程（確認沒改壞）",MAC,REAL,"deca137","是",True,None,None,""),
 ("M08","2026-11-28 15:15","出圖全面測試：多型號（25 張圖）、明確才出、不明確就問、一來一回的對話、權限、改資料、舊對話、關閉出圖、丙對照、推薦問題",MAC,"回答 phi4-mini、找資料 nomic-embed-text","c45d002","是",True,None,None,"每題結果見「出圖單句」「出圖對話」「出圖試算」「推薦問題」"),
 ("M09","2026-11-28 15:44","改出圖規則之後的完整流程（確認沒改壞）",MAC,REAL,"c45d002","是",True,None,None,""),
 ("M10","2026-11-28 17:17","加照類別、照顏色、一次匯入等之後的完整流程（確認沒改壞）",MAC,REAL,"5d6e2f0","是",True,None,None,"第一次用「跑全部測試」：先跑這段，再跑 M11；數字從結果檔 測試報告/結果/M10_報告用.json 讀進來，不是抄的"),
 ("M11","2026-11-28 17:20","出圖全面測試（第二輪）：照類別、照顏色、出過的圖算講過、差不多 1%、一次匯入、型號重複、推薦問題管理",MAC,"回答 phi4-mini、找資料 nomic-embed-text","5d6e2f0","是",True,None,None,"和 M10 同一次執行的第二段；數字從結果檔讀進來"),
 ("M12","2026-11-28 17:43","加了連結功能之後的完整流程（確認沒改壞）",MAC,REAL,"f50ce5e","是",True,None,None,"跑全部測試 M12 的第一段；第一次跑時描述與連結那段卡在匯入表格（見 M14 備註），修好後整個重跑"),
 ("M13","2026-11-28 17:46","出圖全面測試（第三輪）：加了連結之後，確認出圖沒有被改壞",MAC,"回答 phi4-mini、找資料 nomic-embed-text","f50ce5e","是",True,None,None,"跑全部測試 M12 的第二段"),
 ("M15","2026-11-28 18:54","拿掉類別字和顏色表、加 AI 換標準說法之後的完整流程（確認沒改壞）",MAC,REAL,"af2cacf","是",True,None,None,"跑全部測試 M15 的第一段。第一次跑在第二段卡死（AI 換說法停不下來，佔住模型），修好後整個重跑"),
 ("M16","2026-11-28 18:57","出圖全面測試（第四輪，調整用的題目）：拿掉類別字和顏色表、型號接最後講的、AI 換標準說法",MAC,"回答 phi4-mini、找資料 nomic-embed-text","af2cacf","是",True,None,None,"跑全部測試 M15 的第二段；分數只當參考"),
 ("M17","2026-11-28 19:00","描述與連結（第二輪，調整用的題目）",MAC,"回答 phi4-mini、找資料 nomic-embed-text","af2cacf","是",True,None,None,"跑全部測試 M15 的第三段；分數只當參考"),
 ("M18","2026-11-28 19:02","盲測：gemma4 照每張圖、每個連結的描述出的 130 題（沒拿來調整過）",MAC,"回答 phi4-mini、找資料 nomic-embed-text；出題 gemma4:e4b","af2cacf","是",True,None,None,"跑全部測試 M15 的第四段；這批的分數才代表換一批沒看過的問題時準不準"),
 ("M19","2026-11-28 19:36","拿掉 AI 換說法、改用對照表之後的完整流程（確認沒改壞）",MAC,REAL,"417575b","是",True,None,None,"跑全部測試 M19 的第一段"),
 ("M20","2026-11-28 19:38","出圖全面測試（第五輪，調整用的題目）：對照表",MAC,"回答 phi4-mini、找資料 nomic-embed-text","417575b","是",True,None,None,"跑全部測試 M19 的第二段；分數只當參考"),
 ("M21","2026-11-28 19:42","描述與連結（第三輪，調整用的題目）：對照表",MAC,"回答 phi4-mini、找資料 nomic-embed-text","417575b","是",True,None,None,"跑全部測試 M19 的第三段；分數只當參考"),
 ("M22","2026-11-28 19:44","盲測（第二次）：同一批 130 題，對照表",MAC,"回答 phi4-mini、找資料 nomic-embed-text","417575b","是",True,None,None,"跑全部測試 M19 的第四段；這批的分數才代表換一批沒看過的問題時準不準"),
 ("M23","2026-11-28 20:13","最後一輪：圖和連結改成關鍵字＋意思一起排名、看不到的不拿別的頂替、接著型號問「它」時機器和耗材都列之後的完整流程（確認沒改壞）",MAC,REAL,"055d40e","是",True,None,None,"跑全部測試 M23 的第一段"),
 ("M24","2026-11-28 20:15","出圖全面測試（第六輪，調整用的題目）：最後一輪的改法",MAC,"回答 phi4-mini、找資料 nomic-embed-text","055d40e","是",True,None,None,"跑全部測試 M23 的第二段；分數只當參考"),
 ("M25","2026-11-28 20:18","描述與連結（第四輪，調整用的題目）：最後一輪的改法",MAC,"回答 phi4-mini、找資料 nomic-embed-text","055d40e","是",True,None,None,"跑全部測試 M23 的第三段；分數只當參考"),
 ("M26","2026-11-28 20:20","盲測（第三次）：同一批 130 題，最後一輪的改法",MAC,"回答 phi4-mini、找資料 nomic-embed-text","055d40e","是",True,None,None,"跑全部測試 M23 的第四段；這批的分數才代表換一批沒看過的問題時準不準"),
 ("M27","2026-11-28 20:25","開機自動啟動：打開、背景執行、當掉自己重啟、關掉",MAC,"不需模型","055d40e","是（終端機視窗）",True,None,None,"沒有實際登出再登入測試（會關掉你正在用的東西）；登入時啟動用的是同一個設定（打開時就是靠它啟動的）"),
 ("M28","2026-11-28 20:40","新使用者預設看得到全部；圖和連結先去掉不夠像的再排名；客人的字指向其中一個就直接出 之後的完整流程（確認沒改壞）",MAC,REAL,"77e4535","是",True,None,None,"跑全部測試 M28 的第一段；這次照你說的不跑盲測"),
 ("M29","2026-11-28 20:43","出圖全面測試（第七輪，調整用的題目）",MAC,"回答 phi4-mini、找資料 nomic-embed-text","77e4535","是",True,None,None,"跑全部測試 M28 的第二段"),
 ("M30","2026-11-28 20:47","描述與連結（第五輪，調整用的題目）",MAC,"回答 phi4-mini、找資料 nomic-embed-text","77e4535","是",True,None,None,"跑全部測試 M28 的第三段"),
 ("M31","2026-11-28 21:05","接著型號問「它」：耗材和機器差 5% 內就一起列、不用另外過 60% 之後的完整流程（確認沒改壞）",MAC,REAL,"92ccbc2","是",True,None,None,"跑全部測試 M31 的第一段；不跑盲測"),
 ("M32","2026-11-28 21:08","出圖全面測試（第八輪，調整用的題目）",MAC,"回答 phi4-mini、找資料 nomic-embed-text","92ccbc2","是",True,None,None,"跑全部測試 M31 的第二段"),
 ("M33","2026-11-28 21:12","描述與連結（第六輪，調整用的題目）",MAC,"回答 phi4-mini、找資料 nomic-embed-text","92ccbc2","是",True,None,None,"跑全部測試 M31 的第三段"),
 ("M34","2026-11-29 13:50","Reset Password：唯一的管理員忘記密碼時，在那台 Mac 上重設",MAC,"不需模型","ab399a0","是（終端機視窗自動打字）",True,None,None,"用 Mac 上最後一次測試留下的資料（測試帳號 admin、bob，36 份假資料）；系統開著的時候重設"),
 ("M35","2026-11-29 14:10","讓同一個網路的電腦連進來：開關、自動重新啟動、只接受內部網路",MAC,"不需模型","458ab0c","是（Chrome 視窗）",True,None,None,"誰會被擋用模擬的位址測（雲端）；打開、關掉、重新啟動、用這台 Mac 的網路號碼連進來在你的 Mac 上測；沒有用另一台電腦或手機實際連（要你來試）"),
 ("M36","2026-12-22 09:17","改用會思考的模型、先講解決方法、「答案不對」之後的完整流程（確認沒改壞）",MAC,THINK,VER36,"是",True,None,None,"跑全部測試 M36 的第一段；回答模型從 phi4-mini 換成 gemma4:e4b。定案前先跑過幾輪（修正沒生效、燈號題沒給做法），改好後用定案版本整套重跑，這裡只記重跑的結果"),
 ("M37","2026-12-22 09:20","出圖全面測試（第九輪，調整用的題目）：換成會思考的模型",MAC,THINK2,VER36,"是",True,None,None,"跑全部測試 M36 的第二段"),
 ("M38","2026-12-22 09:34","描述與連結（第七輪，調整用的題目）：換成會思考的模型",MAC,THINK2,VER36,"是",True,None,None,"跑全部測試 M36 的第三段"),
 ("M39","2026-12-22 09:40","先講解決方法（20 題）、「答案不對」從送出到用上",MAC,THINK2,VER36,"是（兩個視窗：管理員和 bob）",True,None,None,"跑全部測試 M36 的第四段。每一題的回答見「解決方法(M39)」「修正(M39)」"),
 ("M40","2026-12-22 09:48","盲測（第四次）：同一批 130 題，換成會思考的模型",MAC,THINK2,VER36,"是",True,None,None,"跑全部測試 M36 的第五段"),
 ("M41","2026-12-22 11:46","問狀況沒說型號就先問是哪一台 之後的完整流程（確認沒改壞）",MAC,THINK,"cbfd998","是",True,None,None,"你說這次不跑 130 題盲測，出圖那幾段也沒跑（這次沒動到出圖）"),
 ("M42","2026-12-22 11:50","先問是哪一台（型號有沒有列齊）、點了型號只給那一台的步驟、「答案不對」沒被改壞",MAC,THINK2,"cbfd998","是（兩個視窗：管理員和 bob）",True,None,None,"每一題的回答見「解決方法(M42)」「點型號(M42)」「修正(M42)」。定案前跑過幾輪都有燈號題沒過，改了做法後重跑，這裡只記定案版本；燈號題有拿來調整過。之後（12/22 中午）決定正式用 gemma4:e2b：這裡和 M36～M41 的成績、秒數都是 gemma4:e4b 的，e2b 沒有測過"),
 ("M51","2026-12-31 21:18","讓 AI 用工具自己查手冊（換掉填表分流那一套）：五本影印機手冊＋一本洗衣機手冊，45 題、反問、追問、修正",MAC,"回答 gemma4:e4b、gemma4:e2b 各跑一次，找資料 nomic-embed-text",VER51,"是（Chrome 視窗）",True,None,None,"每一題的回答見「自己查(M51)」。定案前跑過幾輪（M43～M50）邊跑邊改，這裡只記定案版本；45 題都在那幾輪出現過，所以不能當成沒看過的題目的成績。M49、M50 的檢查太鬆（反問只看有沒有問、多列了別的機器也算對），逐題看過回答、改嚴後才跑這一輪。照你說的，130 題盲測和其他舊測試沒有跑"),
 ("M52","2026-12-31 23:34","出圖全面測試（第十輪，調整用的題目）：換成 AI 自己查手冊之後",MAC,THINK2,VER52,"是",True,None,None,"合併前確認沒改壞。跑之前先發現兩個退步並修好：Test 頁打不開；有幾張圖剛好符合時，被「是哪一台」的反問蓋掉"),
 ("M53","2026-12-31 23:50","描述與連結（第八輪，調整用的題目）：換成 AI 自己查手冊之後",MAC,THINK2,VER52,"是",True,None,None,"合併前確認沒改壞"),
 ("M54","2027-01-01 00:01","先講解決方法、沒說型號先問是哪一台、點了型號只給那一台、「答案不對」：換成 AI 自己查手冊之後",MAC,THINK2,VER52,"是（兩個視窗：管理員和 bob）",True,None,None,"合併前確認沒改壞。第一次跑只有 13／20（只講原因、沒問是哪一台），修好後這一版 20／20。每一題的回答見「解決方法(M54)」「點型號(M54)」「修正(M54)」"),
 ("M55","2027-01-01 00:35","AI 自己查手冊，和 M51 同樣 45 題（定案版，只測 e4b）",MAC,THINK2,VER55,"是",True,None,None,"M51 之後為了修 M54 的退步改過做法，所以重跑。每一題的回答見「自己查(M55)」。和 M52～M54 的版本只差一個小修正：客人講到牌子（Midea）時不再問是哪一個產品"),
 ("M56",R59_["when"][0],"AI 自己查手冊，70 題：M51 的 45 題＋依客戶類型新出的五種題目各 5 題（兩台比較、整張清單、要買幾個、印出來有問題、照圖的編號）",MAC,THINK2,"2a06764","是",True,None,None,"定案前跑了 10 輪，每輪讀過答案再改；新的 25 題第一輪只對 16 題。每一題的回答見「自己查(M56)」"),
 ("M57",R59_["when"][1],"先講解決方法、先問是哪一台、「答案不對」：加了表格和頁碼的改動之後",MAC,THINK2,"03fe637","是（兩個視窗：管理員和 bob）",True,None,None,"合併前確認沒改壞。每一題的回答見「解決方法(M57)」"),
 ("M58","2027-01-01 23:17","出圖全面測試、描述與連結：加了表格和頁碼的改動之後",MAC,THINK2,"93fb8e9","是",True,None,None,"合併前確認沒改壞。之後只改送出答案前的確認，沒動到找圖片的部分，所以沒有重跑"),
 ("M59",R59_["when"][2],"只重測跟最後一個修改有關的題目（沒說哪一台、用號碼查機器、操作、舊換新、保養）",MAC,THINK2,"03fe637","是",True,None,None,"最後修改：只列出其中兩台時也要先問是哪一台。每一題的回答見「自己查(M59)」"),
 ("M60","2027-01-02 15:10","加檔案（一次很多個、拖進視窗、牌子和型號）、加連結放檔案路徑、視窗按 Cancel 才關、拿掉從表格匯入",CLOUD,"沒有用真的模型（這一批只測畫面操作，不問 AI）","9f31e3c","否（無畫面瀏覽器，有截圖）",True,None,None,"使用者說這次不用測 AI 回答"),
 ("M14","2026-11-28 17:50","只有描述的圖能不能被叫出來、連結（網址＋描述）能不能被叫出來",MAC,"回答 phi4-mini、找資料 nomic-embed-text","f50ce5e","是",True,None,None,"跑全部測試 M12 的第三段。第一次跑發現：Mac 上的 Python 猜不出只有幾列的 CSV 用什麼分隔，整張讀不了；改成看表頭決定後重跑"),
]
import json as _j0
R10 = _j0.load(open("/home/claude/macllm/測試報告/結果/M10_報告用.json"))
R12 = _j0.load(open("/home/claude/macllm/測試報告/結果/M12_報告用.json"))
R15 = _j0.load(open("/home/claude/macllm/測試報告/結果/M15_報告用.json"))
R19 = _j0.load(open("/home/claude/macllm/測試報告/結果/M19_報告用.json"))
R23 = _j0.load(open("/home/claude/macllm/測試報告/結果/M23_報告用.json"))
R28 = _j0.load(open("/home/claude/macllm/測試報告/結果/M28_報告用.json"))
R31 = _j0.load(open("/home/claude/macllm/測試報告/結果/M31_報告用.json"))
R36 = _j0.load(open("/home/claude/macllm/測試報告/結果/M36_報告用.json"))
R51 = _j0.load(open("/home/claude/macllm/測試報告/結果/M51_報告用.json"))
R42 = _j0.load(open("/home/claude/macllm/測試報告/結果/M42_報告用.json"))
R55 = _j0.load(open("/home/claude/macllm/測試報告/結果/M55_報告用.json"))
BQ = _j0.load(open("/home/claude/macllm/測試資料/盲測/盲測題目.json"))
DLQ = _j0.load(open("/home/claude/macllm/測試資料/出圖測試/描述與連結題目.json"))
B.sort(key=lambda b: b[0])   # 照批次編號排
P, F, N = "通過", "失敗", "未測到"
D = []  # 批次, 類別, 測試項目, 預期, 實際, 結果, 備註
def add(b, cat, item, exp, act, res, note=""): D.append((b, cat, item, exp, act, res, note))
# M01
add("M01","環境","在 Mac 上安裝執行環境","裝得起來、能啟動","Python 3.14、PyMuPDF 2.2（比開發時新），正常啟動",P)
add("M01","文件","放入測試手冊 PDF","處理完成、可以找","3 頁切成 3 段，比對處理 1.0 秒",P)
add("M01","Test 分頁","自動出題（要 8 題有答案、3 題沒答案）","出得出題目","出了 3＋3 題",P,"只有 3 頁字數夠，所以只出 3 題有答案的；出題 84 秒")
add("M01","找資料","正確段落排在前 3 名","3 題都在前 3","3 題都在前 3（2 題第 1、1 題第 2）",P,"手冊只有 3 段、每題拿 3 段，等於整份都給了，沒有真正考到")
add("M01","回答","有答案的題目答出來","3 題都答","3 題都答",P)
add("M01","回答","文件沒有的題目說找不到","3 題都拒答","3 題都說 Not found in the manual.",P)
add("M01","往下找","第一輪找不到時往下多找一批","有觸發","一次都沒觸發",N,"手冊沒有第 4 段可以找")
add("M01","引用","引用格式不寫成 [2, 3]","全部是 [2][3] 這種","5 則回答都正確",P)
add("M01","引用","引用編號不超出出處數量","沒有超出","沒有超出",P)
add("M01","速度","第一個字出來的時間","6 秒內（需求書）","第一題 3.7 秒（模型剛載入），之後 0.1～1.3 秒",P)
add("M01","速度","回答速度","每秒至少 3 字（需求書）","每秒約 13～16 個英文單字",P)
# M02 / M05 完整流程
for b in ("M02","M05","M07","M09"):
    add(b,"登入","第一次設定管理員並登入","進到主畫面","進到主畫面",P)
    add(b,"設定","設定回答和找資料的模型","存好","存好",P)
    add(b,"文件","放入測試手冊 PDF，用系統建議的切法","處理完成","處理完成",P)
    for i in range(1,4):
        add(b,"提問",f"手冊裡有的第 {i} 題：有回答、有出處","有回答、有出處","有回答、有出處",P,"題目和回答見「問答」頁")
        add(b,"引用",f"第 {i} 題的引用不寫成 [2, 3]","沒有","沒有",P)
        add(b,"出處",f"第 {i} 題點出處，右邊打開原頁面並框出段落","有框","有框",P)
    add(b,"回答","手冊沒有的題目（保固）說找不到","說找不到","說找不到",P,"模型多寫了一個 [1]，系統仍正確判斷為找不到，畫面沒有多出點不到的 [1]")
    add(b,"Test 分頁","用 gemma4:e4b 出題（3 題有答案、2 題沒答案）","出得出題目","出了 5 題",P)
    stats = {"M02": ("3 of 3","3 of 3","3 of 3","2 of 2","0","1.1 秒","1.6 秒"), "M05": ("1 of 3","3 of 3","3 of 3","2 of 2","0","0.7 秒","1.4 秒"), "M07": ("3 of 3","3 of 3","3 of 3","2 of 2","0","1.1 秒","1.2 秒"), "M09": ("3 of 3","3 of 3","3 of 3","2 of 2","0","0.8 秒","1.4 秒")}[b]
    add(b,"Test 分頁","有答案的題目全部答出","3 of 3",stats[2],P,f"正確段落排第 1：{stats[0]}；前 3 名內：{stats[1]}")
    add(b,"Test 分頁","沒有亂編","0",stats[4],P,f"正確拒答 {stats[3]}；第一個字中間值 {stats[5]}、整段 {stats[6]}")
    add(b,"畫面","整個流程沒有程式錯誤","沒有","沒有",P)
# B15（開發環境、假模型）
for item, exp, act in [
 ("圖片的牌子、型號、描述都沒填","擋下並提示至少填一個","擋下：Fill in at least one of Brand, Model or Description."),
 ("只填型號（加牌子、顏色）的圖片","收進來","收進來，處理完成"),
 ("只填描述、不是產品的圖（接線圖）","收進來","收進來，處理完成"),
 ("不重新上傳，改圖片的資料","改得動，找資料用的文字跟著更新","改好，預覽看到新的牌子、型號、名稱、描述"),
 ("改資料時全部清空","擋下","擋下"),
 ("問題裡有型號（乙）","出那張圖","出了 PX-3250"),
 ("型號只差一點（px-3250x）（乙）","不算出現型號","沒出圖"),
 ("交給回答模型選（丙）","出模型選的圖","出了 PX-3250"),
 ("舊對話打開","還看得到當時附的圖","看得到"),
 ("附上的圖片能打開（權限檢查）","打得開","打得開"),
 ("設定存一個不存在的出圖方式","擋下","擋下"),
 ("推薦問題：打 2 個字、不分大小寫","照被問過的次數排","照次數排，大小寫都找得到"),
 ("推薦問題：只打 1 個字","不給","不給"),
 ("畫面：上傳視窗沒填任何一項","就地提示，已選的檔案還在","就地提示，檔案還在"),
 ("畫面：推薦問題上下鍵＋Enter","只填進框，不送出","只填進框"),
 ("畫面：回答下面的相關品項、點了放大、Esc 關閉","正常","正常"),
 ("畫面：設定頁出圖方式三選一、門檻","正常","正常"),
 ("畫面：沒有程式錯誤","沒有","沒有")]:
    add("B15","出圖與推薦" if "推薦" in item or "圖" in item or "型號" in item else "畫面",item,exp,act,P)
D[-4] = D[-4][:6] + ("第一次跑時發現：沒填就按送出，已選的檔案會被清掉；改成就地提示後重跑通過",)
# M06（Mac、真模型）
for item, exp, act, res, note in [
 ("設定回答 phi4-mini、找資料 nomic-embed-text、出圖方式乙","存好","存好",P,""),
 ("在畫面放入 16 頁測試手冊＋ 9 張品項圖（逐欄填牌子、型號、選填欄位）","10 份都處理完成","10 份都處理完成",P,""),
 ("只填描述的接線圖","收得進去","收得進去",P,""),
 ("牌子、型號、描述都沒填","擋下，選好的檔案還在","擋下，檔案還在",P,""),
 ("乙：24 題出圖","有用","召回 0.95、精準 0.37、無關題 0 題亂出",P,"該出的幾乎都出了，但常多出同類的圖（例如問 cyan 墨水，4 色墨水都出）；詳見「出圖比較」"),
 ("改成丙（交給回答模型選）","存好","存好",P,""),
 ("丙：24 題出圖","有用","召回 0.67、精準 0.39、無關題 2 題亂出",P,"phi4-mini 選圖不穩：該出的漏掉、無關的題目也出圖；詳見「出圖比較」"),
 ("推薦問題：每題打到一半以前出現","24 題都出現","24 題都出現，最多打 10 個字",P,"詳見「推薦問題」"),
 ("推薦問題：選了只填進框，不送出","24 題都對","24 題都對",P,""),
 ("點相關品項會放大","放大","放大",P,""),
 ("畫面沒有程式錯誤","沒有","沒有",P,"")]:
    add("M06","出圖與推薦",item,exp,act,res,note)
# M08（Mac、真模型、全面）
for item, exp, act, res, note in [
 ("設定模型、出圖預設（乙、最像要 60%、差 3% 內算差不多）","存好","存好",P,""),
 ("建 3 個資料夾，在畫面放入手冊＋ 25 張品項圖","26 份都處理完成","26 份都處理完成",P,""),
 ("乙：34 題單句","判斷全對","30 題對、4 題錯",F,"錯的：問「紅色墨水」（系統不知道紅色＝洋紅色）2 題（含中文那題）、「照片印表機」沒直接出、「雷射卡紙」的候選混進碳粉。見「出圖單句」"),
 ("一來一回的對話 10 組（21 句）","每一句都對","15 句對，5 組全對",F,"錯的：紅色墨水 2 句、「新的碳粉能印幾頁」問成二選一、「照片印表機」後問黑色墨水沒有接上。見「出圖對話」"),
 ("點候選按鈕","出那一張","2 組都出對",P,""),
 ("客戶自己打型號回答候選","出對的那一張","3 組都對（包括回答印表機型號、出那台的碳粉）",P,""),
 ("前面講過型號，下一句不用再講","只在那個型號相關的圖裡找","有接上（PX-3250、PX-5800、NS-16 都只在相關的圖裡找）",P,"其中 2 句仍然列候選，沒直接出"),
 ("舊對話打開：候選按鈕和圖都還在","在","在",P,""),
 ("點圖放大、Esc 關掉","正常","正常",P,""),
 ("不重傳改型號（NS-16 → NS-16P）再問","用新型號問會出圖","出圖",P,""),
 ("bob 只看得到手冊和噴墨資料夾：問交換器、問 TN-710","不出圖、不問","不出圖、不問",P,""),
 ("bob 問「該訂哪款碳粉」","不出圖、不問（他看不到碳粉）","列出 5 款墨水請他選",F,"不相干的候選：他看不到碳粉，墨水的分數還是過了 60%"),
 ("bob 問「紅色墨水」","列 3 款洋紅色","列出不同顏色",F,"同上面「紅色＝洋紅色」的問題"),
 ("bob 直接開沒權限的圖片網址","擋下","404 擋下",P,""),
 ("關閉出圖：問有型號的題目、問紅色墨水","不出圖、不問","不出圖、不問",P,""),
 ("丙：34 題單句（對照）","—","9 題對",F,"小模型選圖很不穩，不建議用。見「出圖單句」"),
 ("推薦問題：34 題都出現、選了只填不送出","都對","都對",P,""),
 ("推薦問題：1 個字不出、大寫也找得到、Tab、Esc、滑鼠點","都對","都對",P,""),
 ("推薦問題：照被問過的次數排","多的在前","How do I c → 紅色墨水（5 次）排第一",P,""),
 ("推薦問題：中文開頭「紅色」","推薦得到","推薦得到",P,""),
 ("畫面沒有程式錯誤","沒有","沒有",P,"")]:
    add("M08","出圖與推薦",item,exp,act,res,note)
# M10、M11：從結果檔讀
for name, ok_ in R10["regress"]["checks"]:
    add("M10", "完整流程", name, "通過", "通過" if ok_ else "沒通過", P if ok_ else F)
NOTE11 = {"中文開頭「紅色」也推薦得到": "測試的預期寫錯，不是程式問題：照新規則，答「找不到」的問題不放進推薦，而這題答找不到。測試程式已改，下次會照新規則檢查。"}
for name, ok_ in R10["checks"]:
    add("M11", "出圖與推薦", name, "通過", "通過" if ok_ else "沒通過", P if ok_ else F, NOTE11.get(name, ""))
n_ok = sum(r[4] for r in R10["single"]); n_d = sum(t[3] for g in R10["dialogues"] for t in g)
add("M11", "出圖與推薦", "34 題單句判斷", "全對", f"{n_ok} 題對", P if n_ok == 34 else F, "錯的那題是中文「紅色墨水怎麼換？」：找資料的模型不懂中文（你說不需要中文）。見「出圖單句(M11)」")
add("M11", "出圖與推薦", "10 組一來一回的對話（21 句）", "每一句都對", f"{n_d} 句對", P if n_d == 21 else F, "見「出圖對話(M11)」")
# M12、M13、M14：從結果檔讀
for name, ok_ in R12["regress"]["checks"]:
    add("M12", "完整流程", name, "通過", "通過" if ok_ else "沒通過", P if ok_ else F)
for name, ok_ in R12["checks"]:
    add("M13", "出圖與推薦", name, "通過", "通過" if ok_ else "沒通過", P if ok_ else F)
n_ok = sum(r[4] for r in R12["single"]); n_d = sum(t[3] for g in R12["dialogues"] for t in g)
add("M13", "出圖與推薦", "34 題單句判斷", "全對", f"{n_ok} 題對", P if n_ok == 34 else F, "錯的那題是中文「紅色墨水怎麼換？」（不需要中文）。見「出圖單句(M13)」")
add("M13", "出圖與推薦", "10 組一來一回的對話（21 句）", "每一句都對", f"{n_d} 句對", P if n_d == 21 else F, "見「出圖對話(M13)」")
for name, ok_ in R12["desc"]["checks"]:
    add("M14", "描述與連結", name, "通過", "通過" if ok_ else "沒通過", P if ok_ else F)
DR = R12["desc"]["rows"]
for kind, lab in (("只有描述的圖", "只有描述的圖那 8 題（圖和連結都要對）"), ("連結", "連結那 8 題（圖和連結都要對）"), ("都不該出", "4 題圖和連結都不該出")):
    rs = [r for r, q in zip(DR, DLQ) if q["kind"] == kind]
    good = sum(1 for r in rs if r[3] and r[6])
    bad = [f"第 {r[0]} 題" for r in rs if not (r[3] and r[6])]
    add("M14", "描述與連結", lab, "全對", f"{good} / {len(rs)} 題對", P if good == len(rs) else F, ("錯的：" + "、".join(bad) + "。見「描述與連結(M14)」") if bad else "")
# M15–M18：從結果檔讀
for name, ok_ in R15["regress"]["checks"]:
    add("M15", "完整流程", name, "通過", "通過" if ok_ else "沒通過", P if ok_ else F)
NOTE16 = {"bob 問「Which toner cartridge should I order?」→ none": "拿掉「講到類別字就只找那一類」後，bob 看不到碳粉，這次卻列出了候選請他選（M11、M13 是不出也不問）",
          "bob 問「How do I change the red ink?」→ ask": "拿掉顏色表後，「紅色墨水」列出的候選混了黃色、青色"}
for name, ok_ in R15["checks"]:
    add("M16", "出圖與推薦", name, "通過", "通過" if ok_ else "沒通過", P if ok_ else F, NOTE16.get(name, ""))
n_ok = sum(r[4] for r in R15["single"]); n_t = sum(len(g) for g in R15["dialogues"]); n_d = sum(t[3] for g in R15["dialogues"] for t in g)
add("M16", "出圖與推薦", "34 題單句判斷（調整用）", "全對", f"{n_ok} 題對", P if n_ok == 34 else F, "比 M13 的 33 題少：紅色墨水 2 題、交換器 2 題、無關題多問了圖等。見「出圖單句(M16)」")
add("M16", "出圖與推薦", f"12 組一來一回的對話（{n_t} 句，調整用）", "每一句都對", f"{n_d} 句對", P if n_d == n_t else F, "新加的 2 組「中途換型號」：1 組對、1 組最後一句出了印表機不是碳粉。見「出圖對話(M16)」")
for name, ok_ in R15["desc"]["checks"]:
    add("M17", "描述與連結", name, "通過", "通過" if ok_ else "沒通過", P if ok_ else F)
DR = R15["desc"]["rows"]
for kind, lab in (("只有描述的圖", "只有描述的圖那 8 題（圖和連結都要對）"), ("連結", "連結那 8 題（圖和連結都要對）"), ("都不該出", "4 題圖和連結都不該出")):
    rs = [r for r, q in zip(DR, DLQ) if q["kind"] == kind]
    good = sum(1 for r in rs if r[3] and r[6]); bad = [f"第 {r[0]} 題" for r in rs if not (r[3] and r[6])]
    add("M17", "描述與連結", lab, "全對", f"{good} / {len(rs)} 題對", P if good == len(rs) else F, ("錯的：" + "、".join(bad) + "。見「描述與連結(M17)」") if bad else "")
for name, ok_ in R15["blind"]["checks"]:
    add("M18", "盲測", name, "通過", "通過" if ok_ else "沒通過", P if ok_ else F)
for kd in dict.fromkeys(q["kind"] for q in BQ):
    rs = [r for r, q in zip(R15["blind"]["rows"], BQ) if q["kind"] == kd]
    add("M18", "盲測", f"{kd}：{len(rs)} 題", "—", f"{sum(r[1] for r in rs)} / {len(rs)} 題對", P if all(r[1] for r in rs) else F, "見「盲測(M18)」")
# M19–M22：從結果檔讀
for name, ok_ in R19["regress"]["checks"]:
    add("M19", "完整流程", name, "通過", "通過" if ok_ else "沒通過", P if ok_ else F)
NOTE20 = {"bob 問「Which toner cartridge should I order?」→ none": "bob 看不到碳粉，卻列出 5 款墨水請他選。拿掉「講到類別字就只找那一類」後就這樣（M16 也是）"}
for name, ok_ in R19["checks"]:
    add("M20", "出圖與推薦", name, "通過", "通過" if ok_ else "沒通過", P if ok_ else F, NOTE20.get(name, ""))
n_ok = sum(r[4] for r in R19["single"]); n_t = sum(len(g) for g in R19["dialogues"]); n_d = sum(t[3] for g in R19["dialogues"] for t in g)
add("M20", "出圖與推薦", "34 題單句判斷（調整用）", "全對", f"{n_ok} 題對", P if n_ok == 34 else F, "紅色墨水（含中文那題）靠對照表找對。見「出圖單句(M20)」")
add("M20", "出圖與推薦", f"12 組一來一回的對話（{n_t} 句，調整用）", "每一句都對", f"{n_d} 句對", P if n_d == n_t else F, "錯的那句：中途換型號後問「它能印幾頁」，出了 PX-5800 印表機、不是 TN-580 碳粉。見「出圖對話(M20)」")
NOTE21 = {"bob 問「Where can I download the printer driver?」→ 圖 none、連結 none": "bob 看不到連結，卻出了控制面板的圖（相似度剛好過 60%）"}
for name, ok_ in R19["desc"]["checks"]:
    add("M21", "描述與連結", name, "通過", "通過" if ok_ else "沒通過", P if ok_ else F, NOTE21.get(name, ""))
DR = R19["desc"]["rows"]
for kind, lab in (("只有描述的圖", "只有描述的圖那 8 題（圖和連結都要對）"), ("連結", "連結那 8 題（圖和連結都要對）"), ("都不該出", "4 題圖和連結都不該出")):
    rs = [r for r, q in zip(DR, DLQ) if q["kind"] == kind]
    good = sum(1 for r in rs if r[3] and r[6]); bad = [f"第 {r[0]} 題" for r in rs if not (r[3] and r[6])]
    add("M21", "描述與連結", lab, "全對", f"{good} / {len(rs)} 題對", P if good == len(rs) else F, ("錯的：" + "、".join(bad) + "。見「描述與連結(M21)」") if bad else "")
for name, ok_ in R19["blind"]["checks"]:
    add("M22", "盲測", name, "通過", "通過" if ok_ else "沒通過", P if ok_ else F)
for kd in dict.fromkeys(q["kind"] for q in BQ):
    rs = [r for r, q in zip(R19["blind"]["rows"], BQ) if q["kind"] == kd]
    add("M22", "盲測", f"{kd}：{len(rs)} 題", "—", f"{sum(r[1] for r in rs)} / {len(rs)} 題對", P if all(r[1] for r in rs) else F, "見「盲測(M22)」")
# M23–M27：從結果檔讀
for name, ok_ in R23["regress"]["checks"]:
    add("M23", "完整流程", name, "通過", "通過" if ok_ else "沒通過", P if ok_ else F)
NOTE24 = {"bob 問「Which toner cartridge should I order?」→ none": "M20 列了 5 款墨水；這次改成「最符合的是他看不到的就不出」，修好了"}
for name, ok_ in R23["checks"]:
    add("M24", "出圖與推薦", name, "通過", "通過" if ok_ else "沒通過", P if ok_ else F, NOTE24.get(name, ""))
n_ok = sum(r[4] for r in R23["single"]); n_t = sum(len(g) for g in R23["dialogues"]); n_d = sum(t[3] for g in R23["dialogues"] for t in g)
add("M24", "出圖與推薦", "34 題單句判斷（調整用）", "全對", f"{n_ok} 題對", P if n_ok == 34 else F, "見「出圖單句(M24)」")
add("M24", "出圖與推薦", f"12 組一來一回的對話（{n_t} 句，調整用）", "每一句都對", f"{n_d} 句對", P if n_d == n_t else F, "M20 錯的那句（換型號後問「它能印幾頁」）這次照新規則列出 PX-5800 和 TN-580 請選，對了。新錯一句：第 4 組問「How many pages does the new cartridge print?」客人已經說了 cartridge，卻也列兩個請選（應該直接出 TN-580）。見「出圖對話(M24)」")
NOTE25 = {"bob 問「Where can I download the printer driver?」→ 圖 none、連結 none": "M21 出了控制面板的圖；這次修好了"}
for name, ok_ in R23["desc"]["checks"]:
    add("M25", "描述與連結", name, "通過", "通過" if ok_ else "沒通過", P if ok_ else F, NOTE25.get(name, ""))
DR = R23["desc"]["rows"]
for kind, lab in (("只有描述的圖", "只有描述的圖那 8 題（圖和連結都要對）"), ("連結", "連結那 8 題（圖和連結都要對）"), ("都不該出", "4 題圖和連結都不該出")):
    rs = [r for r, q in zip(DR, DLQ) if q["kind"] == kind]
    good = sum(1 for r in rs if r[3] and r[6]); bad = [f"第 {r[0]} 題" for r in rs if not (r[3] and r[6])]
    add("M25", "描述與連結", lab, "全對", f"{good} / {len(rs)} 題對", P if good == len(rs) else F, ("錯的：" + "、".join(bad) + "。見「描述與連結(M25)」") if bad else "")
for name, ok_ in R23["blind"]["checks"]:
    add("M26", "盲測", name, "通過", "通過" if ok_ else "沒通過", P if ok_ else F)
for kd in dict.fromkeys(q["kind"] for q in BQ):
    rs = [r for r, q in zip(R23["blind"]["rows"], BQ) if q["kind"] == kd]
    add("M26", "盲測", f"{kd}：{len(rs)} 題", "—", f"{sum(r[1] for r in rs)} / {len(rs)} 題對", P if all(r[1] for r in rs) else F, "見「盲測(M26)」")
for name, exp, got in (("點兩下 Autostart On", "背景啟動、不開視窗", "背景啟動了，網址 http://127.0.0.1:8000 連得到，沒有開視窗"),
                       ("強制把它砍掉（模擬當掉）", "自己重新啟動", "約 4 秒後自己重新啟動，網址又連得到"),
                       ("點兩下 Autostart Off", "停止，而且不再自己啟動", "停止了；等 12 秒也沒有再起來；設定檔已刪除"),
                       ("還沒點過 Start 就點 Autostart On", "說明要先點 Start", "（程式有寫，這次沒測：這台已經裝好了）")):
    add("M27", "開機自動啟動", name, exp, got, P if "沒測" not in got else N)
# M28–M30：從結果檔讀
for name, ok_ in R28["regress"]["checks"]:
    add("M28", "完整流程", name, "通過", "通過" if ok_ else "沒通過", P if ok_ else F)
for name, ok_ in R28["checks"]:
    add("M29", "出圖與推薦", name, "通過", "通過" if ok_ else "沒通過", P if ok_ else F)
n_ok = sum(r[4] for r in R28["single"]); n_t = sum(len(g) for g in R28["dialogues"]); n_d = sum(t[3] for g in R28["dialogues"] for t in g)
add("M29", "出圖與推薦", "34 題單句判斷（調整用）", "全對", f"{n_ok} 題對", P if n_ok == 34 else F, "見「出圖單句(M29)」")
add("M29", "出圖與推薦", f"12 組一來一回的對話（{n_t} 句，調整用）", "每一句都對", f"{n_d} 句對", P if n_d == n_t else F, "M24 錯的那句（說了 new cartridge 卻兩個都列）這次直接出 TN-580，對了。新錯一句：換成 PX-5800 後問「How many pages does it print?」只出了 PX-5800。在 Mac 上重算：TN-580 的意思分數 58.3%，不到 60%，被「先去掉不夠像的」拿掉了，所以沒有兩個都列。見「出圖對話(M29)」")
for name, ok_ in R28["desc"]["checks"]:
    add("M30", "描述與連結", name, "通過", "通過" if ok_ else "沒通過", P if ok_ else F)
DR = R28["desc"]["rows"]
for kind, lab in (("只有描述的圖", "只有描述的圖那 8 題（圖和連結都要對）"), ("連結", "連結那 8 題（圖和連結都要對）"), ("都不該出", "4 題圖和連結都不該出")):
    rs = [r for r, q in zip(DR, DLQ) if q["kind"] == kind]
    good = sum(1 for r in rs if r[3] and r[6]); bad = [f"第 {r[0]} 題" for r in rs if not (r[3] and r[6])]
    add("M30", "描述與連結", lab, "全對", f"{good} / {len(rs)} 題對", P if good == len(rs) else F, ("錯的：" + "、".join(bad) + "。見「描述與連結(M30)」") if bad else "")
# M31–M33：從結果檔讀
for name, ok_ in R31["regress"]["checks"]:
    add("M31", "完整流程", name, "通過", "通過" if ok_ else "沒通過", P if ok_ else F)
for name, ok_ in R31["checks"]:
    add("M32", "出圖與推薦", name, "通過", "通過" if ok_ else "沒通過", P if ok_ else F)
n_ok = sum(r[4] for r in R31["single"]); n_t = sum(len(g) for g in R31["dialogues"]); n_d = sum(t[3] for g in R31["dialogues"] for t in g)
add("M32", "出圖與推薦", "34 題單句判斷（調整用）", "全對", f"{n_ok} 題對", P if n_ok == 34 else F, "見「出圖單句(M32)」")
add("M32", "出圖與推薦", f"12 組一來一回的對話（{n_t} 句，調整用）", "每一句都對", f"{n_d} 句對", P if n_d == n_t else F, "M29 錯的那句（換成 PX-5800 後問「它能印幾頁」）這次列出 PX-5800 和 TN-580 請選，對了；說了 new cartridge 那句還是直接出 TN-580。見「出圖對話(M32)」")
for name, ok_ in R31["desc"]["checks"]:
    add("M33", "描述與連結", name, "通過", "通過" if ok_ else "沒通過", P if ok_ else F)
DR = R31["desc"]["rows"]
for kind, lab in (("只有描述的圖", "只有描述的圖那 8 題（圖和連結都要對）"), ("連結", "連結那 8 題（圖和連結都要對）"), ("都不該出", "4 題圖和連結都不該出")):
    rs = [r for r, q in zip(DR, DLQ) if q["kind"] == kind]
    good = sum(1 for r in rs if r[3] and r[6]); bad = [f"第 {r[0]} 題" for r in rs if not (r[3] and r[6])]
    add("M33", "描述與連結", lab, "全對", f"{good} / {len(rs)} 題對", P if good == len(rs) else F, ("錯的：" + "、".join(bad) + "。見「描述與連結(M33)」") if bad else "")
# M34：重設密碼
for name, exp, got in (("帳號打錯（amdin）", "說找不到，列出有哪些管理員帳號", "There is no account called \"amdin\". Administrator accounts: admin"),
                       ("新密碼只有 5 個字", "擋下，要求至少 8 個字", "Too short. Use at least 8 characters."),
                       ("兩次輸入的新密碼不一樣", "擋下，再輸入一次", "The two passwords are different. Try again."),
                       ("打密碼時畫面", "不顯示密碼", "沒有顯示"),
                       ("兩次一樣的新密碼", "改好", "Done. admin can now sign in with the new password."),
                       ("重設前已經登入的 admin", "被登出", "再查自己是誰：沒有登入"),
                       ("用舊密碼登入", "登不進去", "Username or password is not correct."),
                       ("用新密碼登入", "登得進去", "登入成功"),
                       ("bob 用他自己的密碼登入", "不受影響", "登入成功"),
                       ("文件數", "不變", "還是 36 份"),
                       ("系統開著的時候重設", "不用先停止", "重設時系統一直開著，重設後馬上可以用新密碼登入")):
    add("M34", "重設密碼", name, exp, got, P)
# M35：讓同一個網路的電腦連進來
for name, exp, got, res in (
    ("預設（沒打開）", "只有這台 Mac 連得到", "只在 127.0.0.1 聽；用 192.168.0.193 連：連不上", P),
    ("沒打開時，內部網路位址（192.168…、10…、172.16…、IPv6 區網）連進來", "擋下", "全部 403（雲端模擬）", P),
    ("打開後，內部網路位址連進來", "可以用", "全部 200（雲端模擬）", P),
    ("打開後，外面網路的位址（8.8.8.8、203.0.113.5、2001:db8::1）連進來", "擋下", "全部 403（雲端模擬）", P),
    ("勾選後按 Save", "自己重新啟動，頁面自己重新整理、回到設定頁、還是登入狀態", "出現 Restarting…，幾秒後回到設定頁，還是登入狀態", P),
    ("打開後設定頁顯示別台要打的網址", "顯示這台 Mac 的網路號碼", "http://192.168.0.193:8000", P),
    ("打開後用 192.168.0.193 連", "連得到", "200；改成在所有網路聽（*:8000）", P),
    ("取消勾選後按 Save", "回到只有這台連得到", "雲端：重新啟動後別台連不上", P),
    ("Mac 防火牆詢問視窗", "第一次會問要不要允許", "這台 Mac 的防火牆是關的，所以不會問；沒測到", N),
    ("用另一台電腦或手機實際連", "連得到、可以登入", "要你用手機或另一台電腦試", N),
    ("畫面沒有程式錯誤", "沒有", "沒有", P)):
    add("M35", "其他電腦連進來", name, exp, got, res)
# M36–M38：從結果檔讀
for name, ok_ in R36["regress"]["checks"]:
    add("M36", "完整流程", name, "通過", "通過" if ok_ else "沒通過", P if ok_ else F)
for name, ok_ in R36["checks"]:
    add("M37", "出圖與推薦", name, "通過", "通過" if ok_ else "沒通過", P if ok_ else F)
n_ok = sum(r[4] for r in R36["single"]); n_t = sum(len(g) for g in R36["dialogues"]); n_d = sum(t[3] for g in R36["dialogues"] for t in g)
add("M37", "出圖與推薦", "34 題單句判斷（調整用）", "全對", f"{n_ok} 題對", P if n_ok == 34 else F, "見「出圖單句(M37)」")
add("M37", "出圖與推薦", f"12 組一來一回的對話（{n_t} 句，調整用）", "每一句都對", f"{n_d} 句對", P if n_d == n_t else F, "見「出圖對話(M37)」")
for name, ok_ in R36["desc"]["checks"]:
    add("M38", "描述與連結", name, "通過", "通過" if ok_ else "沒通過", P if ok_ else F)
DR = R36["desc"]["rows"]
for kind, lab in (("只有描述的圖", "只有描述的圖那 8 題（圖和連結都要對）"), ("連結", "連結那 8 題（圖和連結都要對）"), ("都不該出", "4 題圖和連結都不該出")):
    rs = [r for r, q in zip(DR, DLQ) if q["kind"] == kind]
    good = sum(1 for r in rs if r[3] and r[6]); bad = [f"第 {r[0]} 題" for r in rs if not (r[3] and r[6])]
    add("M38", "描述與連結", lab, "全對", f"{good} / {len(rs)} 題對", P if good == len(rs) else F, ("錯的：" + "、".join(bad) + "。見「描述與連結(M38)」") if bad else "")
# M39：先講解決方法、修正
for c in R36["fix"]["checks"]:
    add("M39", "修正", c["name"], "通過", "通過" if c["ok"] else "沒通過", P if c["ok"] else F, "" if c["ok"] else c["extra"])
for kind in dict.fromkeys(x["kind"] for x in R36["fix"]["solve"]):
    rs = [x for x in R36["fix"]["solve"] if x["kind"] == kind]; n_ = sum(x["ok"] for x in rs)
    add("M39", "先講解決方法", f"{kind} {len(rs)} 題", "全對", f"{n_} / {len(rs)} 題對", P if n_ == len(rs) else F, "見「解決方法(M39)」")
_md = lambda xs: sorted(xs)[len(xs) // 2]
_f = lambda R_: _md([r[5] for r in R_["single"] if r[5]])
add("M37", "速度", "第一個字出來的時間（34 題單句，中間值）", "6 秒內（需求書）", f"{_f(R36):.1f} 秒（換模型前 M32 是 {_f(R31):.1f} 秒）", F, "會思考的模型要先想完才開始寫，所以第一個字變慢；這是換成思考模型的代價，要你決定能不能接受")
# M41、M42
for c in R42["regress"]["checks"]:
    add("M41", "完整流程", c["name"], "通過", "通過" if c["ok"] else "沒通過", P if c["ok"] else F)
for c in R42["fix"]["checks"]:
    add("M42", "先問型號" if ("點" in c["name"] and "燈" in c["name"]) or "型號" in c["name"] else "修正", c["name"], "通過", "通過" if c["ok"] else "沒通過", P if c["ok"] else F, "" if c["ok"] else c["extra"])
for kind in dict.fromkeys(x["kind"] for x in R42["fix"]["solve"]):
    rs = [x for x in R42["fix"]["solve"] if x["kind"] == kind]; n_ = sum(x["ok"] for x in rs)
    add("M42", "先講解決方法", f"{kind} {len(rs)} 題", "全對（沒說型號的要 6 台列齊）", f"{n_} / {len(rs)} 題對", P if n_ == len(rs) else F, "見「解決方法(M42)」")
# M60：加檔案、加連結
for c in _j9.load(open("/home/claude/macllm/測試報告/結果/M60_加檔案.json"))["checks"]:
    add("M60", "畫面操作", c["name"], "通過", "通過" if c["ok"] else "沒通過", P if c["ok"] else F, "" if c["ok"] else c["extra"])
# M56～M59：表格、頁碼、清單、數量
for b_, key_ in (("M56", "self"), ("M59", "last")):
    for c in R59_[key_]["checks"]:
        add(b_, "其他動作", c["name"], "通過", "通過" if c["ok"] else "沒通過", P if c["ok"] else F, "" if c["ok"] else c["extra"])
    for md_, rs_ in R59_[key_]["runs"].items():
        for kind in dict.fromkeys(x["t"] for x in rs_):
            k_ = [x for x in rs_ if x["t"] == kind]; n_ = sum(x["ok"] for x in k_)
            add(b_, md_, f"{kind} {len(k_)} 題", "全對", f"{n_} / {len(k_)} 題對", P if n_ == len(k_) else F, f"見「自己查({b_})」")
for c in R59_["fix"]["checks"]:
    add("M57", "修正和先問型號", c["name"], "通過", "通過" if c["ok"] else "沒通過", P if c["ok"] else F, "" if c["ok"] else c["extra"])
for kind in dict.fromkeys(x["kind"] for x in R59_["fix"]["solve"]):
    rs = [x for x in R59_["fix"]["solve"] if x["kind"] == kind]; n_ = sum(x["ok"] for x in rs)
    add("M57", "先講解決方法", f"{kind} {len(rs)} 題", "全對", f"{n_} / {len(rs)} 題對", P if n_ == len(rs) else F, "見「解決方法(M57)」")
for lab_, good_, all_, note_ in R59_["pic"]:
    add("M58", "圖片和連結", lab_, "全對", f"{good_} / {all_} 題對", P if good_ == all_ else F, note_)
# M52～M55：合併前
for name, ok_ in R55["checks"]:
    add("M52", "出圖與推薦", name, "通過", "通過" if ok_ else "沒通過", P if ok_ else F)
n_ok = sum(r[4] for r in R55["single"]); n_t = sum(len(g) for g in R55["dialogues"]); n_d = sum(t[3] for g in R55["dialogues"] for t in g)
add("M52", "出圖與推薦", "34 題單句判斷（調整用）", "全對", f"{n_ok} 題對", P if n_ok == 34 else F, "見「出圖單句(M52)」")
add("M52", "出圖與推薦", f"12 組一來一回的對話（{n_t} 句，調整用）", "每一句都對", f"{n_d} 句對", P if n_d == n_t else F, "見「出圖對話(M52)」")
for name, ok_ in R55["desc"]["checks"]:
    add("M53", "描述與連結", name, "通過", "通過" if ok_ else "沒通過", P if ok_ else F)
for kind, lab in (("只有描述的圖", "只有描述的圖那 8 題（圖和連結都要對）"), ("連結", "連結那 8 題（圖和連結都要對）"), ("都不該出", "4 題圖和連結都不該出")):
    rs = [r for r, q in zip(R55["desc"]["rows"], DLQ) if q["kind"] == kind]
    good = sum(1 for r in rs if r[3] and r[6]); bad = [f"第 {r[0]} 題" for r in rs if not (r[3] and r[6])]
    add("M53", "描述與連結", lab, "全對", f"{good} / {len(rs)} 題對", P if good == len(rs) else F, ("錯的：" + "、".join(bad) + "，和 M38 同一題。見「描述與連結(M53)」") if bad else "")
for c in R55["fix"]["checks"]:
    add("M54", "先問型號" if ("點" in c["name"] and "燈" in c["name"]) or "型號" in c["name"] else "修正", c["name"], "通過", "通過" if c["ok"] else "沒通過", P if c["ok"] else F, "" if c["ok"] else c["extra"])
for kind in dict.fromkeys(x["kind"] for x in R55["fix"]["solve"]):
    rs = [x for x in R55["fix"]["solve"] if x["kind"] == kind]; n_ = sum(x["ok"] for x in rs)
    add("M54", "先講解決方法", f"{kind} {len(rs)} 題", "全對（沒說型號的要 6 台列齊）", f"{n_} / {len(rs)} 題對", P if n_ == len(rs) else F, "見「解決方法(M54)」")
for c in R55["self"]["checks"]:
    add("M55", "其他動作", c["name"], "通過", "通過" if c["ok"] else "沒通過", P if c["ok"] else F, "" if c["ok"] else c["extra"])
for md_, rs_ in R55["self"]["runs"].items():
    for kind in dict.fromkeys(x["t"] for x in rs_):
        k_ = [x for x in rs_ if x["t"] == kind]; n_ = sum(x["ok"] for x in k_)
        add("M55", md_, f"{kind} {len(k_)} 題", "全對", f"{n_} / {len(k_)} 題對", P if n_ == len(k_) else F, "見「自己查(M55)」")
# M51：AI 自己查手冊
for c in R51["checks"]:
    add("M51", "其他動作", c["name"], "通過", "通過" if c["ok"] else "沒通過", P if c["ok"] else F, "" if c["ok"] else c["extra"])
for md_, rs_ in R51["runs"].items():
    for kind in dict.fromkeys(x["t"] for x in rs_):
        k_ = [x for x in rs_ if x["t"] == kind]; n_ = sum(x["ok"] for x in k_)
        add("M51", md_, f"{kind} {len(k_)} 題", "全對", f"{n_} / {len(k_)} 題對", P if n_ == len(k_) else F, "見「自己查(M51)」")
# M40：盲測
for name, ok_ in R36["blind"]["checks"]:
    add("M40", "盲測", name, "通過", "通過" if ok_ else "沒通過", P if ok_ else F)
# M03
add("M03","畫面","提問頁打開出處時的版面","三欄都夠寬","中間只剩 262 寬：問題泡泡擠成一行幾個字、出處檔名被切、Look in 的 All manuals 不見",F,"原因：長標題把左邊對話清單撐到 466（應為 264）")
add("M03","畫面","Test 分頁四個欄位對齊","輸入框在同一條線","最右邊標題折兩行，它的輸入框低一截",F)
add("M03","畫面","提問頁沒開出處時","正常","正常",P,"Hide conversations 看起來蓋住訊息，量過後是訊息捲出畫面，不是蓋住")
for pg in ("使用者頁","權限頁","文件頁","設定頁","新增檔案視窗"):
    add("M03","畫面",f"{pg}版面","沒有跑版","沒有跑版",P)
add("M03","回答","答找不到時，畫面上不出現多餘的 [1]","沒有","沒有",P)
# M04
add("M04","畫面","1300 寬、沒開出處：對話清單寬度","264","264",P)
for w,chat in ((1440,542),(1300,464),(1180,397),(1121,364)):
    add("M04","畫面",f"{w} 寬、開著出處：對話清單 264、中間至少 360","264／≥360",f"264／{chat}",P)
    add("M04","畫面",f"{w} 寬、開著出處：出處檔名完整、Look in 顯示 All manuals","完整","完整",P)
for w,chat in ((1100,616),(900,504)):
    add("M04","畫面",f"{w} 寬、開著出處：對話清單自動收起","收起，中間 ≥360",f"收起，中間 {chat}",P)
for w in (1300,1000,900):
    add("M04","畫面",f"{w} 寬：Test 分頁四個輸入框對齊","同一條線","同一條線",P)
add("M04","畫面","800 寬：Test 分頁變兩欄，每排兩個對齊","對齊","對齊",P)
add("M04","畫面","手機寬（390）：Test 分頁不會左右捲","不會","不會",P)
# 問答：批次, 問題, 文件裡有答案, 正確頁, 正確段落排第幾, 回答原文, 第一個字(秒), 整段(秒), 結果, 備註
Q = [
 ("M01","How far can I offset a narrow document from the center line?","有","12",1,"5 mm (0.20 inches) or less. [1]",3.7,4.1,P,"第一題，含模型載入時間"),
 ("M01","What feed mode should I use if I'm scanning embossed plastic cards?","有","13",1,"Single feed mode [2][3]",1.8,2.0,P,""),
 ("M01","How can I get the scanned papers to eject in a straight pile?","有","14",2,"Adjust the original output guides, stoppers, and ADF extender according to the size of the originals. Set the Auto Document Feeder Ejection Speed Control to Active. [2][3]",0.8,2.1,P,""),
 ("M01","Where can I purchase this device?","沒有","",None,"Not found in the manual.",1.0,1.0,P,""),
 ("M01","What is the warranty coverage for this product?","沒有","",None,"Not found in the manual.",1.0,1.0,P,""),
 ("M01","How does this model perform compared to similar devices on the market?","沒有","",None,"（整批提問只記結果，沒記回答文字；系統判定為找不到）",0.9,0.9,P,""),
]
Q += [("M41", a["q"], "沒有" if a["state"] == "notfound" else "有", "", None, a["text"], a["ttft"], a["total"], P, "") for a in R42["regress"]["answers"]]
Q += [("M36", a["q"], "沒有" if a["state"] == "notfound" else "有", "", None, a["text"], a["ttft"], a["total"], P, "") for a in R36["regress"]["answers"]]
Q += [("M31", a["q"], "沒有" if a["state"] == "notfound" else "有", "", None, a["text"], a["ttft"], a["total"], P, "") for a in R31["regress"]["answers"]]
Q += [("M28", a["q"], "沒有" if a["state"] == "notfound" else "有", "", None, a["text"], a["ttft"], a["total"], P, "") for a in R28["regress"]["answers"]]
Q += [("M23", a["q"], "沒有" if a["state"] == "notfound" else "有", "", None, a["text"], a["ttft"], a["total"], P, "") for a in R23["regress"]["answers"]]
Q += [("M19", a["q"], "沒有" if a["state"] == "notfound" else "有", "", None, a["text"], a["ttft"], a["total"], P, "") for a in R19["regress"]["answers"]]
Q += [("M15", a["q"], "沒有" if a["state"] == "notfound" else "有", "", None, a["text"], a["ttft"], a["total"], P, "") for a in R15["regress"]["answers"]]
Q += [("M12", a["q"], "沒有" if a["state"] == "notfound" else "有", "", None, a["text"], a["ttft"], a["total"], P, "") for a in R12["regress"]["answers"]]
Q += [("M10", a["q"], "沒有" if a["state"] == "notfound" else "有", "", None, a["text"], a["ttft"], a["total"], P, "") for a in R10["regress"]["answers"]]
for b in ("M02","M05","M07","M09"):
    Q += [
     (b,"How far can I offset a narrow document from the center line?","有","12",None,"5 mm (0.20 inches) or less. [1]",None,None,P,"在提問頁問，沒記秒數"),
     (b,"What feed mode should I use if I'm scanning embossed plastic cards?","有","13",None,"Single feed mode. [2]",None,None,P,"在提問頁問，沒記秒數"),
     (b,"How can I get the scanned papers to eject in a straight pile?","有","14",None,"Adjust the original output guides, stoppers, and ADF extender according to the size of the originals. Set the Auto Document Feeder Ejection Speed Control to Act…",None,None,P,"紀錄只留前 160 字"),
     (b,"What is the warranty coverage for this product?","沒有","",None,"Not found in the manual. [1]",None,None,P,"系統判定為找不到"),
    ]
# ---------- 寫檔 ----------
wb = Workbook()
FONT = "Arial"; hdr_fill = PatternFill("solid", start_color="17212B"); hdr_font = Font(name=FONT, bold=True, color="FFFFFF")
thin = Side(style="thin", color="CFD5DA"); border = Border(bottom=thin)
def gap(rows):
    """批次之間空一行。"""
    out, last = [], None
    for r in rows:
        if last is not None and r[0] != last: out.append((None,))
        out.append(r); last = r[0]
    return out
def title(ws, text, ncol):
    """每一頁最上面一列：這頁是哪一批的。"""
    ws.cell(row=1, column=1, value=text).font = Font(name=FONT, bold=True, size=12)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncol); ws.row_dimensions[1].height = 22
def sheet(ws, headers, rows, widths, head=None):
    """head 是最上面那一列的說明（這頁是哪一批的）；表頭在第 2 列，資料從第 3 列開始。"""
    title(ws, head, len(headers))
    ws.append(headers)
    for c in ws[2]: c.font = hdr_font; c.fill = hdr_fill; c.alignment = Alignment(vertical="center", wrap_text=True)
    for r in rows: ws.append(list(r))
    for row in ws.iter_rows(min_row=3):
        for c in row:
            c.font = Font(name=FONT); c.alignment = Alignment(vertical="top", wrap_text=True)
            if row[0].value is not None: c.border = border
    for i, w in enumerate(widths): ws.column_dimensions[chr(65 + i)].width = w
    ws.freeze_panes = "A3"; ws.auto_filter.ref = f"A2:{chr(64 + len(headers))}{ws.max_row}"; ws.row_dimensions[2].height = 30
green = PatternFill("solid", start_color="E3F1EA"); red = PatternFill("solid", start_color="FBE6E3"); amber = PatternFill("solid", start_color="FFF3CF")
# 總覽
ws = wb.active; ws.title = "總覽"
rows = []
for i, b in enumerate(B, start=3):
    bid, when, what, mach, model, ver, scr, det, p, f, note = b
    if det:
        p = f'=COUNTIFS(明細!$A:$A,$A{i},明細!$F:$F,"通過")'; f = f'=COUNTIFS(明細!$A:$A,$A{i},明細!$F:$F,"失敗")'; u = f'=COUNTIFS(明細!$A:$A,$A{i},明細!$F:$F,"未測到")'
    else:
        u = 0
    rows.append((bid, when, what, mach, model, ver, scr, p, f, u, "有" if det else "沒有（只剩總數）", note))
sheet(ws, ["批次", "日期時間", "測什麼", "在哪台機器", "用哪些模型", "程式版本", "開畫面", "通過", "失敗", "未測到", "有沒有明細", "備註", "相關報表", "", "", ""], rows, [7, 18, 34, 30, 30, 13, 9, 7, 7, 8, 14, 46, 11, 11, 11, 11], "總覽：所有批次")
ws.merge_cells("M2:P2")
REL = {"M01": ["問答"], "M02": ["問答"], "M05": ["問答"], "M07": ["問答"], "M09": ["問答"], "M10": ["問答"],
       "M11": ["出圖單句(M11)", "出圖對話(M11)", "出圖試算(M11)", "推薦問題"], "M12": ["問答"],
       "M13": ["出圖單句(M13)", "出圖對話(M13)", "出圖試算(M13)", "推薦問題"], "M14": ["描述與連結(M14)"], "M15": ["問答"],
       "M16": ["出圖單句(M16)", "出圖對話(M16)", "出圖試算(M16)", "推薦問題"], "M17": ["描述與連結(M17)"], "M18": ["盲測(M18)"], "M19": ["問答"],
       "M20": ["出圖單句(M20)", "出圖對話(M20)", "出圖試算(M20)", "推薦問題"], "M21": ["描述與連結(M21)"], "M22": ["盲測(M22)"], "M23": ["問答"],
       "M24": ["出圖單句(M24)", "出圖對話(M24)", "出圖試算(M24)", "推薦問題"], "M25": ["描述與連結(M25)"], "M26": ["盲測(M26)"], "M28": ["問答"],
       "M29": ["出圖單句(M29)", "出圖對話(M29)", "出圖試算(M29)", "推薦問題"], "M30": ["描述與連結(M30)"], "M31": ["問答"], "M36": ["問答"], "M37": ["出圖單句(M37)", "出圖對話(M37)", "出圖試算(M37)", "推薦問題"], "M51": ["自己查(M51)"], "M52": ["出圖單句(M52)", "出圖對話(M52)", "出圖試算(M52)", "推薦問題"], "M53": ["描述與連結(M53)"], "M54": ["解決方法(M54)", "點型號(M54)", "修正(M54)"], "M55": ["自己查(M55)"], "M56": ["自己查(M56)"], "M57": ["解決方法(M57)"], "M59": ["自己查(M59)"], "M38": ["描述與連結(M38)"], "M39": ["解決方法(M39)", "修正(M39)"], "M40": ["盲測(M40)"], "M41": ["問答"], "M42": ["解決方法(M42)", "點型號(M42)", "修正(M42)"],
       "M32": ["出圖單句(M32)", "出圖對話(M32)", "出圖試算(M32)", "推薦問題"], "M33": ["描述與連結(M33)"],
       "M06": ["出圖比較", "出圖明細", "推薦問題"], "M08": ["出圖單句", "出圖對話", "出圖試算", "推薦問題"]}
for r in range(3, len(B) + 3):
    for j, nm_ in enumerate(REL.get(B[r - 3][0], [])):      # 相關報表：點了跳到那一頁
        c = ws.cell(row=r, column=13 + j, value=nm_); c.hyperlink = Hyperlink(ref=c.coordinate, location=f"'{nm_}'!A1", display=nm_); c.font = Font(name=FONT, color="0563C1", underline="single")
for r in range(3, len(B) + 3):
    for col in "HIJ": ws[f"{col}{r}"].number_format = "0"
    if not B[r - 3][7]:
        for col in "HI": ws[f"{col}{r}"].font = Font(name=FONT, color="0000FF")   # 沒明細的批次：手打的總數
n = len(B) + 2
ws.conditional_formatting.add(f"A3:L{n}", FormulaRule(formula=[f"$I3>0"], fill=red))
ws.conditional_formatting.add(f"A3:L{n}", FormulaRule(formula=[f"AND($I3=0,$J3>0)"], fill=amber))
ws.conditional_formatting.add(f"A3:L{n}", FormulaRule(formula=[f"AND($I3=0,$J3=0)"], fill=green))
t = n + 2
ws[f"A{t}"] = "合計"; ws[f"A{t}"].font = Font(name=FONT, bold=True)
for col in "HIJ":
    ws[f"{col}{t}"] = f"=SUM({col}3:{col}{n})"; ws[f"{col}{t}"].font = Font(name=FONT, bold=True); ws[f"{col}{t}"].number_format = "0"
notes = ["說明",
 "・B 開頭：在開發環境（雲端）用假模型或預覽頁跑的；M 開頭：在你的 Mac 上跑的。",
 "・有明細的批次，通過、失敗、未測到是從「明細」頁自動算的；藍字是只剩總數、手動填的。",
 "・顏色：有失敗標紅；沒失敗但有「未測到」標黃；全部通過標綠。",
 "・程式版本是 GitHub 上那次更新的編號，可以在 GitHub 搜這個編號看當時的程式。",
 "・相關報表：這一批除了「明細」之外，結果還寫在哪幾頁；點了會跳過去。每一頁最上面也寫著它是哪一批的。",
 "・每跑一批新的測試，就在三頁各自往下加，並推上 GitHub。"]
for k, s in enumerate(notes):
    c = ws[f"A{t + 2 + k}"]; c.value = s; c.font = Font(name=FONT, bold=(k == 0), color="5A6672" if k else "17212B")
# 明細
ws2 = wb.create_sheet("明細")
D = gap(sorted(D, key=lambda r: r[0]))   # sorted 是穩定排序，同一批裡的順序不變
sheet(ws2, ["批次", "類別", "測試項目", "預期結果", "實際結果", "結果", "備註"], D, [7, 11, 46, 22, 44, 8, 48], "明細：所有有明細的批次（每批每一項）")
dv = DataValidation(type="list", formula1='"通過,失敗,未測到"', allow_blank=False); ws2.add_data_validation(dv); dv.add(f"F3:F{len(D)+2}")
grey = PatternFill("solid", start_color="EEF0F2"); white = PatternFill("solid", start_color="FFFFFF")
k, last = -1, None
for r in range(3, len(D) + 3):
    b_ = ws2[f"A{r}"].value
    if b_ is None: continue
    if b_ != last: k += 1; last = b_
    for c in ws2[r]: c.fill = grey if k % 2 == 0 else white
for fill, val in ((green, "通過"), (red, "失敗"), (amber, "未測到")):
    ws2.conditional_formatting.add(f"F3:F{len(D)+2}", FormulaRule(formula=[f'$F3="{val}"'], fill=fill))
# 問答
ws3 = wb.create_sheet("問答")
Q = gap(Q)
sheet(ws3, ["批次", "問題", "文件裡有答案嗎", "正確頁碼", "正確段落排第幾", "模型回答原文", "第一個字（秒）", "整段回答（秒）", "結果", "備註"], Q, [7, 46, 10, 9, 10, 60, 11, 11, 8, 30], "問答：M01、M02、M05、M07、M09、M10、M12、M15、M19、M23、M28、M31、M36、M41 問過的題目和模型回答")
for r in range(3, len(Q) + 3):
    for col in "GH": ws3[f"{col}{r}"].number_format = "0.0"
for fill, val in ((green, "通過"), (red, "失敗")):
    ws3.conditional_formatting.add(f"A3:J{len(Q)+2}", FormulaRule(formula=[f'$I3="{val}"'], fill=fill))
import math, unicodedata
def disp(t):   # 中文、全形字算兩格
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in t)
def fit_rows(ws, first=1, last=None):
    last = last or ws.max_row
    for r in range(first, last + 1):
        lines = 1
        for c in ws[r]:
            if c.value is None or c.coordinate in ws.merged_cells: continue
            w = ws.column_dimensions[c.column_letter].width or 10
            txt = str(c.value) if not str(c.value).startswith("=") else "000"
            n = sum(max(1, math.ceil(disp(part) * 1.1 / max(w - 1, 1))) for part in txt.split("\n"))
            lines = max(lines, n)
            c.alignment = Alignment(vertical=c.alignment.vertical or "top", wrap_text=True)
        ws.row_dimensions[r].height = max(18, 15 * lines + 4)
fit_rows(ws, 2, n + 2); fit_rows(ws2, 2); fit_rows(ws3, 2)
# 說明那幾行：橫跨整張表再換行，不擠在第一欄
for k in range(len(notes)):
    r = t + 2 + k; ws.merge_cells(f"A{r}:P{r}"); ws[f"A{r}"].alignment = Alignment(wrap_text=True, vertical="top"); ws.row_dimensions[r].height = 20
for w_ in (ws, ws2, ws3):   # 列印時橫放、整張寬度縮進一頁
    w_.page_setup.orientation = "landscape"; w_.page_setup.fitToWidth = 1; w_.page_setup.fitToHeight = 0; w_.sheet_properties.pageSetUpPr.fitToPage = True

# ---------- 出圖比較（M06）----------
import json as _json
QJ = _json.load(open("/home/claude/macllm/測試報告/產生程式/題目_M06.json"))   # M06 用的是舊的 24 題（GitHub 版本 deca137）
G = {  # 題號: (乙出的圖, 丙出的圖, 乙第一個字, 乙整段, 乙出圖秒, 丙出圖秒)
 1:("INK-003-BK INK-003-C INK-003-M INK-003-Y","",1.71,2.29,0.27,0.42), 2:("INK-003-C PX-3250 PX-5800 TN-580","",1.16,1.16,0.01,0.42),
 3:("INK-003-Y PX-3250 PX-5800 TN-580","TN-580",0.24,0.79,0.01,0.44), 4:("NS-8 NS-8_rear_wiring","NS-8",0.24,0.49,0.01,1.41),
 5:("INK-003-BK INK-003-C INK-003-M INK-003-Y","INK-003-BK",0.15,0.64,0.01,0.42), 6:("INK-003-BK INK-003-C INK-003-M PX-3250","INK-003-BK INK-003-C INK-003-M INK-003-Y",0.32,1.96,0.01,0.64),
 7:("INK-003-BK INK-003-C INK-003-Y PX-3250","INK-003-Y PX-3250",0.24,0.71,0.01,0.49), 8:("INK-003-Y PX-3250 PX-5800 TN-580","INK-003-C PX-5800",0.22,0.55,0.01,1.76),
 9:("INK-003-C INK-003-M PX-3250","INK-003-BK INK-003-C INK-003-M INK-003-Y",0.32,2.59,0.01,0.63), 10:("INK-003-BK INK-003-C INK-003-Y TN-580","INK-003-BK INK-003-Y",0.22,0.62,0.01,1.44),
 11:("PX-5800 TN-580","PX-3250 TN-580",0.32,1.89,0.01,0.5), 12:("NS-8 NS-8_rear_wiring","NS-8 NS-8_rear_wiring",0.24,1.56,0.01,0.49),
 13:("NS-8 NS-8_rear_wiring","NS-8 TN-580",0.23,0.34,0.01,0.39), 14:("INK-003-BK INK-003-Y PX-3250 PX-5800","INK-003-Y PX-3250",0.24,0.47,0.01,1.96),
 15:("INK-003-BK INK-003-C INK-003-Y PX-3250","INK-003-BK INK-003-C INK-003-Y PX-3250",0.23,1.31,0.01,0.7), 16:("PX-3250 PX-5800 TN-580","INK-003-BK PX-5800 TN-580",0.31,2.21,0.01,0.57),
 17:("","",0.24,0.57,0.01,0.41), 18:("","",1.05,1.05,0.01,0.42), 19:("","",1.01,1.01,0.01,0.42), 20:("","PX-3250 PX-5800",0.32,1.63,0.01,0.49),
 21:("","",0.32,0.65,0.01,0.42), 22:("","",0.23,0.81,0.01,0.42), 23:("","",0.3,1.27,0.01,0.42), 24:("","INK-003-C PX-3250",0.23,0.76,0.01,1.98)}
ws4 = wb.create_sheet("出圖比較"); ws6 = wb.create_sheet("出圖明細")
H = ["題號","類型","問題","應該出的圖","乙出的圖","乙對幾張","乙出幾張","應出幾張","丙出的圖","丙對幾張","丙出幾張","第一個字（秒）","整段回答（秒）","乙出圖多花（秒）","丙出圖多花（秒）"]
top = 2
title(ws6, "出圖明細：M06 每一題的結果（摘要在「出圖比較」）", len(H))
for i, h in enumerate(H):
    c = ws6.cell(row=top, column=i + 1, value=h); c.font = hdr_font; c.fill = hdr_fill; c.alignment = Alignment(vertical="center", wrap_text=True)
nm = lambda e: e.replace(".png", "")
cnt = lambda col, r: f'=IF({col}{r}="",0,LEN(TRIM({col}{r}))-LEN(SUBSTITUTE(TRIM({col}{r})," ",""))+1)'
for k, x in enumerate(QJ):
    r = top + 1 + k; b_, c_, f1, tt, ib, ic = G[x["no"]]
    exp = " ".join(nm(e) for e in x["expect"]); E, Bc, Cc = set(exp.split()), set(b_.split()), set(c_.split())
    vals = [x["no"], x["kind"], x["q"], exp, b_, len(E & Bc), cnt("E", r), cnt("D", r), c_, len(E & Cc), cnt("I", r), f1, tt, ib, ic]
    for j, v in enumerate(vals):
        c = ws6.cell(row=r, column=j + 1, value=v); c.font = Font(name=FONT, color="0000FF" if j in (5, 9) else "000000"); c.alignment = Alignment(vertical="top", wrap_text=True); c.border = border
    for col in "LMNO": ws6[f"{col}{r}"].number_format = "0.00"
    ws6.conditional_formatting.add(f"F{r}:G{r}", FormulaRule(formula=[f"$G{r}>$F{r}"], fill=amber))
    ws6.conditional_formatting.add(f"J{r}:K{r}", FormulaRule(formula=[f"$K{r}>$J{r}"], fill=amber))
    ws6.conditional_formatting.add(f"D{r}", FormulaRule(formula=[f"OR($F{r}<$H{r},$J{r}<$H{r})"], fill=red))
last = top + len(QJ)
ws6[f"A{last+2}"] = "顏色：出了不該出的圖標黃；應該出的圖有漏掉（乙或丙）標紅。藍字「對幾張」是比對兩欄後填的。"; ws6.merge_cells(f"A{last+2}:O{last+2}")
for i, w in enumerate([6, 13, 40, 24, 30, 8, 8, 8, 30, 8, 8, 10, 10, 10, 10]): ws6.column_dimensions[chr(65 + i)].width = w
ws6.freeze_panes = f"A{top+1}"
def rng(c): return f"出圖明細!{c}{top+1}:{c}{last}"
ws4["A1"] = "出圖比較：M06 乙、丙兩種出圖方式的摘要（每題結果在「出圖明細」）"; ws4["A1"].font = Font(name=FONT, bold=True, size=13)
ws4["A2"] = "同一份 16 頁手冊、同 9 張圖、同 24 題（8 題有型號、8 題沒型號但相關、8 題無關），乙和丙各在畫面問一次。精準＝出的圖裡有幾成是對的；召回＝該出的圖有幾成出了。每題的結果在「出圖明細」頁。"
ws4.merge_cells("A2:H2"); ws4["A2"].alignment = Alignment(wrap_text=True, vertical="top")
SH = ["方式","怎麼來的","精準","召回","無關的 8 題有幾題亂出圖","出圖多花（中間值，秒）","出圖多花（最多，秒）","說明"]
for i, h in enumerate(SH):
    c = ws4.cell(row=4, column=i + 1, value=h); c.font = hdr_font; c.fill = hdr_fill; c.alignment = Alignment(vertical="center", wrap_text=True)
unrel = lambda col: f'=SUMPRODUCT((出圖明細!$B${top+1}:$B${last}="無關")*({rng(col)}>0))'
rowsS = [
 ("乙：型號或描述相近（門檻 60%）","在 Mac 畫面實測",f"=SUM({rng('F')})/SUM({rng('G')})",f"=SUM({rng('F')})/SUM({rng('H')})",unrel("G"),f"=MEDIAN({rng('N')})",f"=MAX({rng('N')})","該出的幾乎都出，但常多出同類的圖：問 cyan 墨水，4 色都出；回答裡提到別的型號也會出。幾乎不花時間。"),
 ("丙：交給回答模型（phi4-mini）選","在 Mac 畫面實測",f"=SUM({rng('J')})/SUM({rng('K')})",f"=SUM({rng('J')})/SUM({rng('H')})",unrel("K"),f"=MEDIAN({rng('O')})",f"=MAX({rng('O')})","小模型選圖不穩：題目明講 INK-003-C 也沒選到；韌體、錯誤碼這種無關題反而出了印表機的圖。每題多 0.4～2 秒。"),
 ("只看問題裡的型號＋描述門檻 70%","用乙那 24 題的回答重算",0.90,0.86,0,None,None,"我提議的，還沒做。"),
 ("只看問題裡的型號＋最像的那張（差 2% 內也算）","用乙那 24 題的回答重算",0.90,0.90,0,None,None,"我提議的，還沒做。幾張一樣像的（例如 4 色墨水）會一起出。"),
 ("只看問題裡的型號＋最像的那張（差 3% 內也算）","用乙那 24 題的回答重算",0.77,0.95,0,None,None,"我提議的，還沒做。"),
]
for k, row in enumerate(rowsS):
    r = 5 + k
    for j, v in enumerate(row):
        c = ws4.cell(row=r, column=j + 1, value=v); c.font = Font(name=FONT, color="0000FF" if (k >= 2 and j in (2, 3, 4)) else "000000"); c.alignment = Alignment(vertical="top", wrap_text=True); c.border = border
    for col in "CD": ws4[f"{col}{r}"].number_format = "0%"
    for col in "FG": ws4[f"{col}{r}"].number_format = "0.00"
ws4["A10"] = "藍字是重算出來、手動填的數字（不是在畫面實際跑的）；黑字是從「出圖明細」自動算的。"; ws4.merge_cells("A10:H10")
ws4["A12"] = "乙的門檻試算（同一批回答，只改門檻重算）"; ws4["A12"].font = Font(name=FONT, bold=True)
for i, h in enumerate(["門檻","怎麼來的","精準","召回","無關題亂出圖"]):
    c = ws4.cell(row=13, column=i + 1, value=h); c.font = hdr_font; c.fill = hdr_fill
SW = [(40,.211,.952,8),(45,.213,.952,8),(50,.26,.952,6),(55,.317,.952,1),(60,.37,.952,0),(65,.435,.952,0),(70,.731,.905,0),(75,.773,.81,0),(80,.773,.81,0),(85,.773,.81,0)]
for k, (th, pr, rc, fa) in enumerate(SW):
    r = 14 + k
    for j, v in enumerate((f"{th}%", "重算", pr, rc, fa)):
        c = ws4.cell(row=r, column=j + 1, value=v); c.font = Font(name=FONT, color="0000FF" if j >= 2 else "000000"); c.border = border
        if j in (2, 3): c.number_format = "0%"
ws4["A25"] = "門檻調到 75% 以上，精準就停在 77%：剩下多出來的圖是「回答裡提到型號」造成的，不是相近度。"; ws4.merge_cells("A25:H25")
for i, w in enumerate([34, 18, 8, 8, 12, 12, 12, 56]): ws4.column_dimensions[chr(65 + i)].width = w
# ---------- M08：出圖單句 ----------
Q2 = _json.load(open("/home/claude/macllm/測試資料/出圖測試/題目.json"))
DL = _json.load(open("/home/claude/macllm/測試資料/出圖測試/對話.json"))
YI = {1:"show INK-004-C",2:"show TN-710",3:"show PX-3600",4:"show NS-16",5:"show PX-3400",6:"show PX-6200",7:"show INK-005-Y",8:"show TN-580 PX-7100",9:"show PX-5800",10:"show NS-8",
 11:"ask PX-3400 PX-3250 PX-3600 PX-6200 PX-5800",12:"show NS-16",13:"show PX-7100",14:"show PX-6200",15:"show PX-3600",16:"show NS-8",
 17:"ask INK-004-M INK-004-Y INK-004-C INK-003-Y INK-004-BK",18:"ask INK-003-M INK-005-M INK-004-M",19:"ask INK-005-BK INK-003-BK INK-004-BK",20:"ask TN-580 TN-620 TN-710",
 21:"ask PX-6200 PX-5800 PX-7100 TN-580 TN-710",22:"ask NS-16 NS-8",23:"ask NS-16_rear_wiring NS-8_rear_wiring",24:"ask INK-003-C INK-005-C INK-004-C",
 25:"none",26:"none",27:"none",28:"none",29:"none",30:"none",31:"none",32:"none",33:"none",34:"show PX-7100"}
BING = {1:"none",2:"show TN-620",3:"show PX-3600 PX-3250 PX-5800 PX-6200",4:"show NS-16_rear_wiring",5:"show PX-3250 INK-004-M INK-004-Y INK-004-BK",6:"show TN-620",7:"show INK-005-Y",8:"none",9:"none",10:"show NS-8_rear_wiring",
 11:"show PX-3400 PX-6200",12:"show NS-16 NS-16_rear_wiring NS-8",13:"show PX-7100 PX-5800",14:"show PX-6200",15:"show PX-3250 INK-005-BK",16:"show NS-8",
 17:"none",18:"show INK-005-M INK-004-M INK-003-C",19:"show INK-003-BK INK-004-BK",20:"show TN-580",21:"none",22:"show NS-8 NS-8_rear_wiring",23:"show NS-8_rear_wiring NS-16",24:"show INK-003-C INK-004-C",
 25:"show NS-16",26:"none",27:"none",28:"show NS-8_rear_wiring NS-8",29:"none",30:"none",31:"none",32:"none",33:"none",34:"none"}
SP = {1:(1.12,1.62,0.01),2:(0.61,0.79,0),3:(0.35,0.77,0),4:(0.24,0.5,0),5:(0.85,2.22,0),6:(1.23,1.43,0),7:(0.24,0.77,0),8:(0.82,0.82,0),9:(0.47,1,0),10:(0.24,0.57,0),11:(0.43,1.65,0.01),12:(0.23,1.09,0.01),
 13:(0.32,0.54,0.01),14:(0.6,0.82,0.01),15:(0.44,0.93,0.01),16:(0.24,0.75,0.01),17:(0.97,0.97,0.01),18:(0.22,0.98,0.01),19:(0.22,2.05,0.01),20:(0.55,1.02,0.01),21:(0.47,1.12,0.01),22:(0.27,0.57,0.01),
 23:(0.13,0.42,0.01),24:(0.22,0.61,0.01),25:(0.32,0.63,0.01),26:(1.06,1.06,0.01),27:(1.11,1.11,0.01),28:(0.16,1.04,0.01),29:(0.61,1.01,0.01),30:(0.46,1.16,0.01),31:(0.23,0.74,0.01),32:(0.74,0.74,0.01),33:(0.88,0.89,0.01),34:(0.8,0.8,0)}
BINGT = [0.42,0.33,0.68,0.32,0.63,0.33,0.43,0.33,0.42,0.32,1.44,0.46,1.37,1.27,1.47,1.3,0.42,0.56,0.51,1.46,0.43,0.38,0.38,1.49,1.3,0.32,0.33,0.39,0.34,0.32,0.42,0.34,0.42,0.33]
WORD = {"show": "出圖", "ask": "問哪一款", "none": "不出也不問"}
def verdict(exp, targets, got):
    d, *lst = got.split(); T = set(targets); L = set(lst)
    if d != exp: return False
    if d == "show": return L == T
    if d == "ask": return len(L) >= 2 and L <= T
    return True
def fmt(got):
    d, *lst = got.split(); return WORD[d] + ("：" + "、".join(lst) if lst else "")
ws7 = wb.create_sheet("出圖單句")
ws7["A1"] = "出圖單句：M08 25 張圖（3 台噴墨各 4 色墨水、3 台雷射各 1 款碳粉、2 台交換器、2 張接線圖），34 題，每題開新對話"; ws7["A1"].font = Font(name=FONT, bold=True, size=13); ws7.merge_cells("A1:O1")
ws7["A2"] = "乙：問題有型號就出那張；只有一張明顯最像就出；好幾張差不多像就列候選請客戶選；都不夠像就不出也不問（最像要 60%、差 3% 內算差不多）。丙：交給 phi4-mini 選，對照用。"; ws7.merge_cells("A2:O2"); ws7["A2"].alignment = Alignment(wrap_text=True, vertical="top")
H7 = ["題號","類型","問題","應該","應出的圖或候選","乙的結果","乙對嗎","丙的結果","丙對嗎","第一個字（秒）","整段回答（秒）","乙出圖多花（秒）","丙出圖多花（秒）"]
SR = 4
for i, h in enumerate(["類型","題數","乙對幾題","丙對幾題"]):
    c = ws7.cell(row=SR, column=i + 1, value=h); c.font = hdr_font; c.fill = hdr_fill
kinds = ["有型號","沒型號但明確","該問哪一款","無關","中文"]
top7 = SR + 9
for k, kd in enumerate(kinds + ["合計"]):
    r = SR + 1 + k; ws7.cell(row=r, column=1, value=kd)
    if kd == "合計":
        ws7.cell(row=r, column=2, value=f"=SUM(B{SR+1}:B{r-1})"); ws7.cell(row=r, column=3, value=f"=SUM(C{SR+1}:C{r-1})"); ws7.cell(row=r, column=4, value=f"=SUM(D{SR+1}:D{r-1})")
    else:
        rg = f"$B${top7+1}:$B${top7+len(Q2)}"
        ws7.cell(row=r, column=2, value=f'=COUNTIF({rg},A{r})'); ws7.cell(row=r, column=3, value=f'=COUNTIFS({rg},A{r},$G${top7+1}:$G${top7+len(Q2)},"對")'); ws7.cell(row=r, column=4, value=f'=COUNTIFS({rg},A{r},$I${top7+1}:$I${top7+len(Q2)},"對")')
    for col in range(1, 5): ws7.cell(row=r, column=col).font = Font(name=FONT, bold=(kd == "合計")); ws7.cell(row=r, column=col).border = border
for i, h in enumerate(H7):
    c = ws7.cell(row=top7, column=i + 1, value=h); c.font = hdr_font; c.fill = hdr_fill; c.alignment = Alignment(vertical="center", wrap_text=True)
for k, x in enumerate(Q2):
    r = top7 + 1 + k; no = x["no"]; tg = [t[:-4] for t in x["targets"]]
    f1, tt, ib = SP[no]
    vals = [no, x["kind"], x["q"], WORD[x["expect"]], "、".join(tg), fmt(YI[no]), "對" if verdict(x["expect"], tg, YI[no]) else "錯", fmt(BING[no]), "對" if verdict(x["expect"], tg, BING[no]) else "錯", f1, tt, ib, BINGT[k]]
    for j, v in enumerate(vals):
        c = ws7.cell(row=r, column=j + 1, value=v); c.font = Font(name=FONT); c.alignment = Alignment(vertical="top", wrap_text=True); c.border = border
    for col in "JKLM": ws7[f"{col}{r}"].number_format = "0.00"
for col in "GI":
    rr = f"{col}{top7+1}:{col}{top7+len(Q2)}"
    ws7.conditional_formatting.add(rr, FormulaRule(formula=[f'{col}{top7+1}="對"'], fill=green)); ws7.conditional_formatting.add(rr, FormulaRule(formula=[f'{col}{top7+1}="錯"'], fill=red))
e7 = top7 + len(Q2)
ws7[f"A{e7+2}"] = "速度（乙）"; ws7[f"A{e7+2}"].font = Font(name=FONT, bold=True)
for k, (lab, f) in enumerate([("第一個字，中間值（秒）", f"=MEDIAN(J{top7+1}:J{e7})"), ("整段回答，中間值（秒）", f"=MEDIAN(K{top7+1}:K{e7})"), ("乙出圖多花，最多（秒）", f"=MAX(L{top7+1}:L{e7})"), ("丙出圖多花，中間值（秒）", f"=MEDIAN(M{top7+1}:M{e7})"), ("丙出圖多花，最多（秒）", f"=MAX(M{top7+1}:M{e7})")]):
    ws7[f"A{e7+3+k}"] = lab; ws7[f"C{e7+3+k}"] = f; ws7[f"C{e7+3+k}"].number_format = "0.00"
for i, w in enumerate([14, 14, 44, 12, 30, 40, 7, 40, 7, 10, 10, 10, 10]): ws7.column_dimensions[chr(65 + i)].width = w
ws7.freeze_panes = f"A{top7+1}"

# ---------- M08：出圖對話 ----------
DG = [  # 每一句：實際結果
 ["ask INK-004-M INK-004-Y INK-004-C INK-003-Y INK-004-BK", "show INK-004-M"],
 ["ask PX-6200 PX-5800 PX-7100 TN-580 TN-710", "show PX-7100"],
 ["show PX-3250", "ask INK-003-Y INK-003-M INK-003-C INK-003-BK"],
 ["show PX-5800", "ask TN-580 PX-5800"],
 ["ask TN-580 TN-620 TN-710", "show TN-620"],
 ["ask NS-16 NS-8", "show NS-16", "show NS-16_rear_wiring"],
 ["none", "show PX-6200"],
 ["ask PX-3400 PX-3250 PX-3600 PX-6200 PX-5800", "ask INK-005-BK INK-003-BK INK-004-BK"],
 ["ask INK-003-C INK-005-C INK-004-C", "show INK-005-C"],
 ["show PX-3400", "none"]]
DT = [[(0.92,0.92),(0.22,0.79)],[(0.34,1),(0.73,2.31)],[(0.64,1.98),(1.09,1.66)],[(0.19,1.43),(0.6,0.91)],[(0.48,0.95),(0.45,0.92)],[(0.25,0.56),(0.31,0.62),(0.33,0.81)],[(0.25,0.57),(0.34,0.85)],[(0.09,1.32),(0.26,0.77)],[(0.14,0.53),(0.45,0.94)],[(0.34,0.86),(0.72,1.51)]]
ws8 = wb.create_sheet("出圖對話")
H8 = ["組","這組在測什麼","第幾句","客戶做什麼","應該","應出的圖或候選","實際","對嗎","第一個字（秒）","整段回答（秒）"]
title(ws8, "出圖對話：M08 一來一回的 10 組對話，每一句的結果", len(H8))
for i, h in enumerate(H8):
    c = ws8.cell(row=2, column=i + 1, value=h); c.font = hdr_font; c.fill = hdr_fill; c.alignment = Alignment(vertical="center", wrap_text=True)
rows8 = []
for d, got, tms in zip(DL, DG, DT):
    for j, (tn, g, tm) in enumerate(zip(d["turns"], got, tms)):
        tg = [t[:-4] for t in tn["targets"]]
        act = ("點候選：" + tn["text"][:-4]) if tn["act"] == "click" else ("說：" + tn["text"])
        rows8.append((d["no"], d["name"] if j == 0 else "", j + 1, act, WORD[tn["expect"]], "、".join(tg), fmt(g), "對" if verdict(tn["expect"], tg, g) else "錯", tm[0], tm[1]))
rows8 = gap(rows8)
grey = PatternFill("solid", start_color="EEF0F2")
k8 = -1
for i, row in enumerate(rows8):
    r = 3 + i
    if row[0] is None: continue
    if row[1]: k8 += 1
    for j, v in enumerate(row):
        c = ws8.cell(row=r, column=j + 1, value=v); c.font = Font(name=FONT); c.alignment = Alignment(vertical="top", wrap_text=True); c.border = border
        if k8 % 2 == 0: c.fill = grey
    for col in "IJ": ws8[f"{col}{r}"].number_format = "0.00"
e8 = 2 + len(rows8)
ws8.conditional_formatting.add(f"H3:H{e8}", FormulaRule(formula=['H3="對"'], fill=green)); ws8.conditional_formatting.add(f"H3:H{e8}", FormulaRule(formula=['H3="錯"'], fill=red))
ws8[f"A{e8+2}"] = "合計"; ws8[f"A{e8+2}"].font = Font(name=FONT, bold=True)
ws8[f"D{e8+2}"] = f'=COUNTIF(H3:H{e8},"對")&" / "&COUNTA(H3:H{e8})&" 句對"'
for i, w in enumerate([5, 26, 7, 46, 11, 30, 40, 7, 10, 10]): ws8.column_dimensions[chr(65 + i)].width = w
ws8.freeze_panes = "A3"

# ---------- M08：乙的兩個數字試算 ----------
ws9 = wb.create_sheet("出圖試算")
ws9["A1"] = "出圖試算：M08 乙的兩個數字試算（34 題單句，只改數字重算，不再問模型）：格子裡是 34 題中判斷對幾題"; ws9["A1"].font = Font(name=FONT, bold=True); ws9.merge_cells("A1:G1")
SWP = {50: [26,25,24,24,21,16], 55: [31,30,29,29,26,21], 60: [32,31,30,30,27,22], 65: [31,30,30,30,27,22], 70: [29,28,28,28,26,22]}
gaps = [1,2,3,4,5,7]
ws9.cell(row=3, column=1, value="最像要幾 % ＼ 差幾 % 算差不多")
for j, g in enumerate(gaps):
    c = ws9.cell(row=3, column=2 + j, value=f"{g}%"); c.font = hdr_font; c.fill = hdr_fill
ws9["A3"].font = hdr_font; ws9["A3"].fill = hdr_fill
for i, (th, vals) in enumerate(SWP.items()):
    ws9.cell(row=4 + i, column=1, value=f"{th}%").font = Font(name=FONT, bold=True)
    for j, v in enumerate(vals):
        c = ws9.cell(row=4 + i, column=2 + j, value=v); c.font = Font(name=FONT, color="0000FF")
        if th == 60 and gaps[j] == 3: c.fill = amber
ws9.conditional_formatting.add("B4:G8", FormulaRule(formula=["B4=MAX($B$4:$G$8)"], fill=green))
ws9["A10"] = "黃底是現在的設定（60%、3%）；綠底是最多題對的組合。藍字是重算的結果（手動填）。"; ws9.merge_cells("A10:G10")
ws9["A11"] = "最好的組合（60%、1%）也只多對 2 題：差 1% 時，「照片印表機」會直接出、「雷射卡紙」的候選不混碳粉；但真的差不多的情況（例如三款碳粉 75.7%、75.7%、74.8%）還是會問。"; ws9.merge_cells("A11:G11")
ws9.column_dimensions["A"].width = 30
for j in range(6): ws9.column_dimensions[chr(66 + j)].width = 9

# ---------- M11：出圖單句、對話、試算（全部從結果檔讀）----------
def fmt2(d, lst): return WORD.get(d, d) + ("：" + "、".join(lst) if lst else "")   # d 也可能是「沒有這個候選可點」
def item_sheets(R, b, note):
    """一批出圖全面測試的三頁：單句、對話、試算（數字全部從結果檔讀）。"""
    ws10 = wb.create_sheet(f"出圖單句({b})")
    title(ws10, f"出圖單句({b})：{note}", 11)
    H10 = ["題號","類型","問題","應該","應出的圖或候選","實際結果","對嗎","答找不到嗎","第一個字（秒）","整段回答（秒）","出圖多花（秒）"]
    for i, h in enumerate(H10):
        c = ws10.cell(row=2, column=i + 1, value=h); c.font = hdr_font; c.fill = hdr_fill; c.alignment = Alignment(vertical="center", wrap_text=True)
    for k, (x, r) in enumerate(zip(Q2, R["single"])):
        no, got, lst, state, ok_, f1, tt, ib = r
        vals = [no, x["kind"], x["q"], WORD[x["expect"]], "、".join(t[:-4] for t in x["targets"]), fmt2(got, lst), "對" if ok_ else "錯", "是" if state == "notfound" else "", f1, tt, ib]
        for j, v in enumerate(vals):
            c = ws10.cell(row=3 + k, column=j + 1, value=v); c.font = Font(name=FONT); c.alignment = Alignment(vertical="top", wrap_text=True); c.border = border
        for col in "IJK": ws10[f"{col}{3+k}"].number_format = "0.00"
    e10 = 2 + len(Q2)
    ws10.conditional_formatting.add(f"G3:G{e10}", FormulaRule(formula=['G3="對"'], fill=green)); ws10.conditional_formatting.add(f"G3:G{e10}", FormulaRule(formula=['G3="錯"'], fill=red))
    ws10[f"A{e10+2}"] = "合計"; ws10[f"A{e10+2}"].font = Font(name=FONT, bold=True)
    ws10[f"C{e10+2}"] = f'=COUNTIF(G3:G{e10},"對")&" / "&COUNTA(G3:G{e10})&" 題對"'
    for k, (lab, f) in enumerate([("第一個字，中間值（秒）", f"=MEDIAN(I3:I{e10})"), ("整段回答，中間值（秒）", f"=MEDIAN(J3:J{e10})"), ("出圖多花，最多（秒）", f"=MAX(K3:K{e10})")]):
        ws10[f"A{e10+3+k}"] = lab; ws10[f"C{e10+3+k}"] = f; ws10[f"C{e10+3+k}"].number_format = "0.00"
    ws10[f"A{e10+7}"] = "「答找不到」是回答模型說手冊裡找不到；出圖和回答是分開判斷的，所以答找不到也可能出圖或列候選（例如問紅色墨水，手冊寫的是 magenta）。"; ws10.merge_cells(f"A{e10+7}:K{e10+7}"); ws10[f"A{e10+7}"].alignment = Alignment(wrap_text=True, vertical="top")
    for i, w in enumerate([6, 14, 44, 11, 30, 40, 7, 9, 10, 10, 10]): ws10.column_dimensions[chr(65 + i)].width = w
    ws10.freeze_panes = "A3"

    ws11 = wb.create_sheet(f"出圖對話({b})")
    title(ws11, f"出圖對話({b})：同樣 10 組一來一回的對話，每一句的結果", 10)
    for i, h in enumerate(H8):
        c = ws11.cell(row=2, column=i + 1, value=h); c.font = hdr_font; c.fill = hdr_fill; c.alignment = Alignment(vertical="center", wrap_text=True)
    rows11 = []
    for d, got in zip(DL, R["dialogues"]):
        for j, (tn, g) in enumerate(zip(d["turns"], got)):
            act = ("點候選：" + tn["text"][:-4]) if tn["act"] == "click" else ("說：" + tn["text"])
            rows11.append((d["no"], d["name"] if j == 0 else "", j + 1, act, WORD[tn["expect"]], "、".join(t[:-4] for t in tn["targets"]), fmt2(g[0], g[1]), "對" if g[3] else "錯", g[4], g[5]))
    rows11 = gap(rows11); k11 = -1
    for i, row in enumerate(rows11):
        r = 3 + i
        if row[0] is None: continue
        if row[1]: k11 += 1
        for j, v in enumerate(row):
            c = ws11.cell(row=r, column=j + 1, value=v); c.font = Font(name=FONT); c.alignment = Alignment(vertical="top", wrap_text=True); c.border = border
            if k11 % 2 == 0: c.fill = grey
        for col in "IJ": ws11[f"{col}{r}"].number_format = "0.00"
    e11 = 2 + len(rows11)
    ws11.conditional_formatting.add(f"H3:H{e11}", FormulaRule(formula=['H3="對"'], fill=green)); ws11.conditional_formatting.add(f"H3:H{e11}", FormulaRule(formula=['H3="錯"'], fill=red))
    ws11[f"A{e11+2}"] = "合計"; ws11[f"A{e11+2}"].font = Font(name=FONT, bold=True)
    ws11[f"D{e11+2}"] = f'=COUNTIF(H3:H{e11},"對")&" / "&COUNTA(H3:H{e11})&" 句對"'
    for i, w in enumerate([5, 26, 7, 46, 11, 30, 40, 7, 10, 10]): ws11.column_dimensions[chr(65 + i)].width = w
    ws11.freeze_panes = "A3"

    ws12 = wb.create_sheet(f"出圖試算({b})")
    title(ws12, f"出圖試算({b})：只改「最像要幾 %」和「差幾 % 算差不多」重算 34 題，格子裡是判斷對幾題", 7)
    ws12.cell(row=3, column=1, value="最像要幾 % ＼ 差幾 % 算差不多").font = hdr_font; ws12["A3"].fill = hdr_fill
    gaps12 = sorted({g for _, g, _ in R["sweep"]}); ths12 = sorted({t for t, _, _ in R["sweep"]})
    for j, g in enumerate(gaps12):
        c = ws12.cell(row=3, column=2 + j, value=f"{g}%"); c.font = hdr_font; c.fill = hdr_fill
    for i, th in enumerate(ths12):
        ws12.cell(row=4 + i, column=1, value=f"{th}%").font = Font(name=FONT, bold=True)
        for j, g in enumerate(gaps12):
            v = next(o for t, gg, o in R["sweep"] if t == th and gg == g)
            c = ws12.cell(row=4 + i, column=2 + j, value=v); c.font = Font(name=FONT, color="0000FF")
            if th == 60 and g == 1: c.fill = amber
    last12 = 3 + len(ths12)
    ws12.conditional_formatting.add(f"B4:{chr(65+len(gaps12))}{last12}", FormulaRule(formula=[f"B4=MAX($B$4:${chr(65+len(gaps12))}${last12})"], fill=green))
    ws12[f"A{last12+2}"] = "黃底是現在的設定（60%、1%）；綠底是最多題對的組合，兩個是同一格。藍字是測試程式重算後寫進結果檔的數字。"; ws12.merge_cells(f"A{last12+2}:G{last12+2}")
    ws12.column_dimensions["A"].width = 30
    for j in range(len(gaps12)): ws12.column_dimensions[chr(66 + j)].width = 9


    return ws10, ws11, ws12, e10

SH11 = item_sheets(R10, "M11", "同一批 25 張圖、34 題；規則加了照類別、照顏色、差不多改 1%（丙已拿掉）")
SH13 = item_sheets(R12, "M13", "同一批 25 張圖、34 題；這一輪加了連結功能，確認出圖沒有被改壞")
SH19 = item_sheets(R19, "M20", "同一批 34 題、12 組對話；這一輪拿掉 AI 換說法、改用對照表（調整用的題目，分數只當參考）")
SH23 = item_sheets(R23, "M24", "同一批 34 題、12 組對話；這一輪圖改成關鍵字＋意思一起排名、最符合的看不到就不出、接著型號問「它」時機器和耗材都列（調整用的題目，分數只當參考）")
SH28 = item_sheets(R28, "M29", "同一批 34 題、12 組對話；這一輪先去掉意思分數不到 60% 的再排名，客人的字指向其中一個就直接出（調整用的題目，分數只當參考）")
SH36 = item_sheets(R36, "M37", "同一批 34 題、12 組對話；這一輪回答模型換成會思考的 gemma4:e4b（調整用的題目，分數只當參考）")
SH52 = item_sheets(R55, "M52", "同一批 34 題、12 組對話；換成 AI 自己查手冊之後（調整用的題目，分數只當參考）")
SH31 = item_sheets(R31, "M32", "同一批 34 題、12 組對話；這一輪接著型號問「它」時，耗材和機器差 5% 內就一起列（調整用的題目，分數只當參考）")
SH16 = item_sheets(R15, "M16", "同一批 34 題、12 組對話；這一輪拿掉類別字和顏色表、型號接最後講的、AI 換標準說法（這是調整用的題目，分數只當參考）")

# ---------- M14：描述與連結 ----------
def desc_sheet(R, b, NOTES14):
    ws14 = wb.create_sheet(f"描述與連結({b})")
    title(ws14, f"描述與連結({b})：手冊＋25 張產品圖＋4 張只有描述的圖＋6 個連結，20 題各開新對話；圖和連結分開判斷", 13)
    H14 = ["題號","類型","問題","圖：應該","圖：應出","圖：實際","圖對嗎","連結：應該","連結：應出","連結：實際","連結對嗎","第一個字（秒）","出圖和連結多花（秒）"]
    for i, h in enumerate(H14):
        c = ws14.cell(row=2, column=i + 1, value=h); c.font = hdr_font; c.fill = hdr_fill; c.alignment = Alignment(vertical="center", wrap_text=True)
    LW = {"none": "不出", "show": "出", "ask": "列出來請選"}
    for k, (q, r) in enumerate(zip(DLQ, R["desc"]["rows"])):
        no, di, dgot, dok, dl, lgot, lok, state, f1, tt, ex = r
        vals = [no, q["kind"], q["q"], WORD[q["img"]], "、".join(t[:-4] for t in q["img_targets"]), fmt2(di, dgot), "對" if dok else "錯",
                LW[q["link"]], "\n".join(q["link_targets"]), LW[dl] + ("：\n" + "\n".join(lgot) if lgot else ""), "對" if lok else "錯", f1, ex]
        for j, v in enumerate(vals):
            c = ws14.cell(row=3 + k, column=j + 1, value=v); c.font = Font(name=FONT); c.alignment = Alignment(vertical="top", wrap_text=True); c.border = border
        for col in "LM": ws14[f"{col}{3+k}"].number_format = "0.00"
    e14 = 2 + len(DLQ)
    for col in "GK":
        ws14.conditional_formatting.add(f"{col}3:{col}{e14}", FormulaRule(formula=[f'{col}3="對"'], fill=green)); ws14.conditional_formatting.add(f"{col}3:{col}{e14}", FormulaRule(formula=[f'{col}3="錯"'], fill=red))
    ws14[f"A{e14+2}"] = "合計"; ws14[f"A{e14+2}"].font = Font(name=FONT, bold=True)
    ws14[f"C{e14+2}"] = f'="圖 "&COUNTIF(G3:G{e14},"對")&" / "&COUNTA(G3:G{e14})&" 題對；連結 "&COUNTIF(K3:K{e14},"對")&" / "&COUNTA(K3:K{e14})&" 題對"'
    for i, t_ in enumerate(NOTES14):
        c = ws14[f"A{e14+4+i}"]; c.value = t_; c.font = Font(name=FONT, bold=(i == 0)); ws14.merge_cells(f"A{e14+4+i}:M{e14+4+i}"); c.alignment = Alignment(wrap_text=True, vertical="top")
    for i, w in enumerate([6, 13, 40, 9, 16, 22, 7, 11, 34, 36, 7, 10, 11]): ws14.column_dimensions[chr(65 + i)].width = w
    ws14.freeze_panes = "A3"


    return ws14, e14

NOTES_M14 = ["錯的 4 個地方：",
 "・第 4 題「紅燈一直亮」沒出燈號圖：「紅色」被當成墨水顏色（紅色＝洋紅色），只在洋紅色墨水裡找，所以找不到燈號圖。",
 "・第 11 題「哪裡下載驅動程式」：連結只出 Windows 那個，沒有列出 Windows、Mac 兩個請客戶選（兩個相似度差超過 1%）；圖片還多問了控制面板和 PX-3250。",
 "・第 13 題「碳粉多少錢」：連結對了（價目表），但圖片也列出 3 款碳粉請客戶選。可以說是多餘，也可以說合理，要你判斷。",
 "・只有描述的圖：8 題對 7 題，換個說法問（例如「紙要怎麼放進去」）也叫得出來。"]
NOTES_M17 = ["這一輪拿掉了類別字和顏色表、加了「AI 換標準說法」，和 M14 比：",
 "・第 4 題「紅燈一直亮」這次對了（不再被當成墨水顏色）。",
 "・第 6 題「Wi-Fi 按鈕在哪」、第 8 題「有附 USB 線嗎」這次沒出圖（M14 有出）。",
 "・第 11 題「哪裡下載驅動程式」連結沒出、圖片多問了墨水和印表機；第 13 題「碳粉多少錢」跟 M14 一樣多列了碳粉；第 17、20 題（錯誤碼、溫度）這次多問了不相干的圖。",
 "・這是調整用的題目，分數只當參考；準不準看「盲測(M18)」。"]
SH14 = desc_sheet(R12, "M14", NOTES_M14)
SH17 = desc_sheet(R15, "M17", NOTES_M17)
NOTES_M21 = ["這一輪拿掉 AI 換說法、改用對照表，和 M17 比：",
 "・只有描述的圖 8 題全對（M17 錯 2 題）；不相干的 4 題也都沒亂出。",
 "・第 11 題「哪裡下載驅動程式」：連結只出 Windows 那個（沒把 Mac 一起列出來請選），圖片還多問了控制面板等。",
 "・第 13 題「碳粉多少錢」：連結對了（價目表），圖片也列了 3 款碳粉，跟 M14、M17 一樣。",
 "・這是調整用的題目，分數只當參考；準不準看「盲測(M22)」。"]
SH20_ = desc_sheet(R19, "M21", NOTES_M21)
NOTES_M25 = ["這一輪圖和連結改成關鍵字＋意思一起排名、最符合的看不到就不出、最符合的是連結就不出圖，和 M21 比：",
 "・只有描述的圖 8 題全對、不相干的 4 題沒亂出（和 M21 一樣）。bob 問驅動程式不再出控制面板的圖（修好）。",
 "・第 11 題「哪裡下載驅動程式」：圖不再多問控制面板等（修好）；連結還是只出 Windows 那個（Mac 那個意思分數差 2.7%，不算差不多）。",
 "・第 13 題「碳粉多少錢」：連結這次沒出（M21 有出價目表）。重算確認原因：關鍵字把「保固申請表」排第一，它的意思分數只有 46%，不到 60%，整個就不出；價目表意思分數 70% 卻排第二。這是這次改法的問題（見下一輪的修法）。",
 "・這是調整用的題目，分數只當參考；準不準看「盲測(M26)」。"]
SH25_ = desc_sheet(R23, "M25", NOTES_M25)
NOTES_M30 = ["這一輪先去掉意思分數不到 60% 的再排名，和 M25 比：",
 "・第 13 題「碳粉多少錢」：價目表連結又出來了（M25 沒出），修好。",
 "・第 11 題「哪裡下載驅動程式」：連結還是只出 Windows 那個（Mac 那個差 2.7%，不算差不多），和 M21、M25 一樣。",
 "・其餘 18 題全對；bob 的三題權限檢查都對。這一輪沒跑盲測（你說這次測少一點）。"]
SH30_ = desc_sheet(R28, "M30", NOTES_M30)
NOTES_M33 = ["這一輪只改了「接著型號問『它』」那一條，和 M30 比：",
 "・結果和 M30 一樣：19 題對；第 11 題「哪裡下載驅動程式」連結還是只出 Windows 那個（Mac 那個差 2.7%，不算差不多）。",
 "・bob 的三題權限檢查都對。這一輪沒跑盲測。"]
SH33_ = desc_sheet(R31, "M33", NOTES_M33)

NOTES_M38 = ["這一輪回答模型換成會思考的 gemma4:e4b，和 M33 比：",
 "・結果一樣：19 題對；第 11 題「哪裡下載驅動程式」連結還是只出 Windows 那個（Mac 那個差 2.7%，不算差不多）。",
 "・圖和連結是照問題找的，不看回答，所以換回答模型不影響；變的是時間。"]
SH38_ = desc_sheet(R36, "M38", NOTES_M38)
NOTES_M53 = ["換成 AI 自己查手冊之後，和 M38 比：", "・結果一樣：19 題對；第 11 題「哪裡下載驅動程式」連結還是只出 Windows 那個。", "・bob 的三題權限檢查都對。"]
SH53_ = desc_sheet(R55, "M53", NOTES_M53)

# ---------- M39：解決方法、修正 ----------
def text_sheet(name, head, H, rows, widths, okc):
    w = wb.create_sheet(name); title(w, head, len(H))
    for i, h in enumerate(H):
        c = w.cell(row=2, column=i + 1, value=h); c.font = hdr_font; c.fill = hdr_fill; c.alignment = Alignment(vertical="center", wrap_text=True)
    for k, row in enumerate(rows):
        for j, v in enumerate(row):
            c = w.cell(row=3 + k, column=j + 1, value=v); c.font = Font(name=FONT); c.alignment = Alignment(vertical="top", wrap_text=True); c.border = border
            if isinstance(v, float): c.number_format = "0.0"
    e_ = 2 + len(rows); L_ = chr(64 + okc)
    w.conditional_formatting.add(f"{L_}3:{L_}{e_}", FormulaRule(formula=[f'{L_}3="對"'], fill=green)); w.conditional_formatting.add(f"{L_}3:{L_}{e_}", FormulaRule(formula=[f'{L_}3="錯"'], fill=red))
    w[f"A{e_+2}"] = "合計"; w[f"A{e_+2}"].font = Font(name=FONT, bold=True); w[f"B{e_+2}"] = f'=COUNTIF({L_}3:{L_}{e_},"對")&" / "&COUNTA({L_}3:{L_}{e_})&" 題對"'
    for i, x in enumerate(widths): w.column_dimensions[chr(65 + i)].width = x
    w.freeze_panes = "A3"; return w, e_
WS39A, E39A = text_sheet("解決方法(M39)", "解決方法(M39)：問「出了什麼狀況」時，回答有沒有先講怎麼解決（紅燈、橘燈那 5 題看過結果後改過做法，其餘沒拿來調整）", ["類型", "問題", "模型回答原文", "對嗎", "再找一次用的字", "第一個字（秒）", "整段回答（秒）", "出處"],
    [(x["kind"], x["q"], x["text"], "對" if x["ok"] else "錯", x["more"] or "", x["ttft"], x["total"], "\n".join(x["cited"])) for x in R36["fix"]["solve"]], [16, 38, 70, 7, 20, 10, 10, 34], 4)
WS39A[f"A{E39A+3}"] = "整段回答，中間值（秒）"; WS39A[f"B{E39A+3}"] = f"=MEDIAN(G3:G{E39A})"; WS39A[f"B{E39A+3}"].number_format = "0.0"
WS39A[f"A{E39A+5}"] = "「再找一次用的字」：模型看完發現手冊那一段只寫了原因，就用這幾個字再找一次做法，再重新回答，所以那幾題比較久。"; WS39A.merge_cells(f"A{E39A+5}:H{E39A+5}")
WS39B, E39B = text_sheet("修正(M39)", "修正(M39)：按「答案不對」送出的修正，什麼時候會用到、什麼時候不會", ["測什麼", "問題", "應該", "模型回答原文", "對嗎", "有用到修正嗎", "整段回答（秒）"],
    [(x["name"], x["q"], x["want"], x["text"], "對" if x["ok"] else "錯", "有" if x["used"] else "沒有", x["total"]) for x in R36["fix"]["fix"]], [36, 42, 20, 60, 7, 10, 10], 5)

_solve = lambda R_: [(x["kind"], x["q"], x["text"], "對" if x["ok"] else "錯", x["more"] or "", x["ttft"], x["total"], "\n".join(x["cited"])) for x in R_["fix"]["solve"]]
WS42A, E42A = text_sheet("解決方法(M42)", "解決方法(M42)：和 M39 同樣 20 題；沒說型號、做法又因型號不同的 5 題，改成要先問是哪一台，6 台都要列到才算對", ["類型", "問題", "模型回答原文（或列出的型號）", "對嗎", "補找用的字", "第一個字（秒）", "整段回答（秒）", "出處"], _solve(R42), [16, 38, 70, 7, 20, 10, 10, 34], 4)
WS42P, E42P = text_sheet("點型號(M42)", "點型號(M42)：回答是哪一台之後，只能給那一台的步驟，提到別台就算錯", ["怎麼回答的", "一定要講到", "模型回答原文", "對嗎", "整段回答（秒）"], [(x["name"], x["want"], x["text"], "對" if x["ok"] else "錯", x["total"]) for x in R42["fix"]["pick"]], [40, 20, 80, 7, 10], 4)
WS42B, E42B = text_sheet("修正(M42)", "修正(M42)：和 M39 同樣的檢查，確認「答案不對」沒被改壞", ["測什麼", "問題", "應該", "模型回答原文", "對嗎", "有用到修正嗎", "整段回答（秒）"],
    [(x["name"], x["q"], x["want"], x["text"], "對" if x["ok"] else "錯", "有" if x["used"] else "沒有", x["total"]) for x in R42["fix"]["fix"]], [36, 42, 20, 60, 7, 10, 10], 5)

def self_sheet(R_, b_, more_=""):
    W_, E_ = text_sheet(f"自己查({b_})", f"自己查({b_})：" + more_ + "讓 AI 用工具自己查手冊。五本影印機手冊（Sharp 兩本、Konica Minolta 兩本、Ricoh 一本）＋一本洗衣機手冊", ["回答模型", "類型", "問題", "一定要講到", "模型回答原文", "對嗎", "整題（秒）", "查了幾次", "出處"],
        [(md_, x["t"], x["q"], ("要反問，按鈕剛好是 " + "、".join(x["ask"]) if x.get("ask") else "") + "、".join(" 或 ".join(g) if isinstance(g, list) else g for g in x["has"]) + ("；不能出現 " + "、".join(x["not"]) if x.get("not") else ""), x["text"][:900], "對" if x["ok"] else "錯", x["s"], x["looks"], "\n".join(x["src"][:6])) for md_, rs_ in R_["runs"].items() for x in rs_], [13, 13, 40, 28, 70, 7, 9, 8, 28], 6)
    for i_, md_ in enumerate(R_["runs"]):
        r_ = E_ + 3 + i_
        W_[f"A{r_}"] = md_; W_[f"B{r_}"] = f'=COUNTIFS(A3:A{E_},"{md_}",F3:F{E_},"對")&" / "&COUNTIF(A3:A{E_},"{md_}")&" 題對"'
        a_ = 3 + sum(len(v) for v in list(R_["runs"].values())[:i_]); b_ = a_ + len(R_["runs"][md_]) - 1
        W_[f"C{r_}"] = f'="整題中間值 "&TEXT(MEDIAN(G{a_}:G{b_}),"0.0")&" 秒，最久 "&TEXT(MAX(G{a_}:G{b_}),"0.0")&" 秒"'
    for i_, t_ in enumerate(R_["notes"]):
        W_[f"A{E_ + 6 + i_}"] = t_; W_.merge_cells(f"A{E_ + 6 + i_}:I{E_ + 6 + i_}"); W_[f"A{E_ + 6 + i_}"].alignment = Alignment(wrap_text=True, vertical="top"); W_.row_dimensions[E_ + 6 + i_].height = 34
    return W_, E_
WS51, E51 = self_sheet(R51, "M51")
WS55, E55 = self_sheet(R55["self"], "M55", "定案版，和 M51 同樣 45 題。")
WS56, E56 = self_sheet(R59_["self"], "M56", "M51 的 45 題＋新的五種題目 25 題。")
WS59, E59 = self_sheet(R59_["last"], "M59", "只重測跟最後一個修改有關的題目。")
WS57, E57 = text_sheet("解決方法(M57)", "解決方法(M57)：和 M54 同樣 20 題", ["類型", "問題", "模型回答原文（或列出的型號）", "對嗎", "補找用的字", "第一個字（秒）", "整段回答（秒）", "出處"], _solve(R59_), [16, 38, 70, 7, 20, 10, 10, 34], 4)
WS54A, E54A = text_sheet("解決方法(M54)", "解決方法(M54)：和 M39、M42 同樣 20 題，換成 AI 自己查手冊之後", ["類型", "問題", "模型回答原文（或列出的型號）", "對嗎", "補找用的字", "第一個字（秒）", "整段回答（秒）", "出處"], _solve(R55), [16, 38, 70, 7, 20, 10, 10, 34], 4)
WS54P, E54P = text_sheet("點型號(M54)", "點型號(M54)：回答是哪一台之後，只能給那一台的步驟，提到別台就算錯", ["怎麼回答的", "一定要講到", "模型回答原文", "對嗎", "整段回答（秒）"], [(x["name"], x["want"], x["text"], "對" if x["ok"] else "錯", x["total"]) for x in R55["fix"]["pick"]], [40, 20, 80, 7, 10], 4)
WS54B, E54B = text_sheet("修正(M54)", "修正(M54)：和 M39、M42 同樣的檢查，確認「答案不對」沒被改壞", ["測什麼", "問題", "應該", "模型回答原文", "對嗎", "有用到修正嗎", "整段回答（秒）"],
    [(x["name"], x["q"], x["want"], x["text"], "對" if x["ok"] else "錯", "有" if x["used"] else "沒有", x["total"]) for x in R55["fix"]["fix"]], [36, 42, 20, 60, 7, 10, 10], 5)

# ---------- 盲測（M18、M22）----------
def blind_sheet(R, b, note, EXPL, cmp_title, cmp_note, qcol):
    ws18 = wb.create_sheet(f"盲測({b})")
    title(ws18, f"盲測({b})：gemma4 照每張圖、每個連結的描述出的 130 題，沒拿來調整過；每題開新對話。{note}", 12)
    ws18["A3"] = "各類題目的結果"; ws18["A3"].font = Font(name=FONT, bold=True)
    H18s = ["類型", "題數", "對", "對的比例", "說明"]
    for i, h in enumerate(H18s):
        c = ws18.cell(row=4, column=i + 1, value=h); c.font = hdr_font; c.fill = hdr_fill; c.alignment = Alignment(vertical="center", wrap_text=True)
    ws18.merge_cells("E4:L4")
    kinds18 = list(dict.fromkeys(q["kind"] for q in BQ))
    top18 = 23
    for k, kd in enumerate(kinds18 + ["合計"]):
        r = 5 + k
        rg = f"$B${top18+1}:$B${top18+len(BQ)}"; ok_ = f"$E${top18+1}:$E${top18+len(BQ)}"
        if kd == "合計":
            vals = [kd, f"=SUM(B5:B{r-1})", f"=SUM(C5:C{r-1})", f"=C{r}/B{r}", ""]
        else:
            vals = [kd, f"=COUNTIF({rg},A{r})", f'=COUNTIFS({rg},A{r},{ok_},"對")', f"=C{r}/B{r}", EXPL.get(kd, "")]
        for j, v in enumerate(vals):
            c = ws18.cell(row=r, column=j + 1, value=v); c.font = Font(name=FONT, bold=(kd == "合計")); c.alignment = Alignment(vertical="top", wrap_text=True); c.border = border
        ws18[f"D{r}"].number_format = "0%"
        ws18.merge_cells(f"E{r}:L{r}"); ws18.row_dimensions[r].height = 34 if kd != "合計" else 18
    cmp_r = 5 + len(kinds18) + 2
    ws18[f"A{cmp_r}"] = cmp_title; ws18[f"A{cmp_r}"].font = Font(name=FONT, bold=True)
    OFF = R["blind"]["offline"]; labs = list(OFF)
    for i, h in enumerate(["類型"] + labs):
        c = ws18.cell(row=cmp_r + 1, column=i + 1, value=h); c.font = hdr_font; c.fill = hdr_fill
    for k, kd in enumerate(kinds18):
        r = cmp_r + 2 + k
        for j, v in enumerate((kd, OFF[labs[0]][kd], OFF[labs[1]][kd])):
            c = ws18.cell(row=r, column=j + 1, value=v); c.font = Font(name=FONT, color="0000FF" if j else "000000"); c.border = border
    rt = cmp_r + 2 + len(kinds18)
    ws18.cell(row=rt, column=1, value="合計").font = Font(name=FONT, bold=True)
    for j, col in enumerate("BC"):
        ws18[f"{col}{rt}"] = f"=SUM({col}{cmp_r+2}:{col}{rt-1})"; ws18[f"{col}{rt}"].font = Font(name=FONT, bold=True)
    ws18[f"A{rt+1}"] = cmp_note
    ws18.merge_cells(f"A{rt+1}:E{rt+1}"); ws18[f"A{rt+1}"].alignment = Alignment(wrap_text=True, vertical="top")
    assert rt + 3 <= top18, rt
    H18 = ["題號", "類型", "問題（gemma4 出的）", "應該出", "對嗎", "結果", "實際出的圖", "實際的候選", "連結數", qcol, "第一個字（秒）", "出圖和連結多花（秒）"]
    for i, h in enumerate(H18):
        c = ws18.cell(row=top18, column=i + 1, value=h); c.font = hdr_font; c.fill = hdr_fill; c.alignment = Alignment(vertical="center", wrap_text=True)
    for k, (q, r) in enumerate(zip(BQ, R["blind"]["rows"])):
        no, ok_, res, its, chs, nl, fq, f1, tt, ex, fs = r
        tg = q["target"][:-4] if q["target"] and q["target"].endswith(".png") else (q["target"] or "（不該出任何東西）")
        vals = [no, q["kind"], q["q"], tg, "對" if ok_ else "錯", res, "、".join(its), "、".join(chs), nl, fq, f1, ex]
        for j, v in enumerate(vals):
            c = ws18.cell(row=top18 + 1 + k, column=j + 1, value=v); c.font = Font(name=FONT); c.alignment = Alignment(vertical="top", wrap_text=True); c.border = border
        for col in "KL": ws18[f"{col}{top18+1+k}"].number_format = "0.00"
    e18 = top18 + len(BQ)
    ws18.conditional_formatting.add(f"E{top18+1}:E{e18}", FormulaRule(formula=[f'E{top18+1}="對"'], fill=green)); ws18.conditional_formatting.add(f"E{top18+1}:E{e18}", FormulaRule(formula=[f'E{top18+1}="錯"'], fill=red))
    for i, w in enumerate([22, 16, 40, 22, 6, 14, 20, 26, 7, 30, 10, 11]): ws18.column_dimensions[chr(65 + i)].width = w
    ws18.freeze_panes = f"A{top18+1}"


    return ws18, e18, rt

EXPL_M18 = {"產品（有講型號）": "問題裡有型號：該出的那張都有出（有時連問題裡提到的印表機一起出）。",
        "產品（沒講型號）": "沒講型號：有找到＝出那張，或列在「哪一款」的候選裡。很多題本身就沒有線索（例如「這個有現貨嗎？」），本來就分不出是哪一款。",
        "只有描述的圖": "只有描述、沒有型號的圖：換個說法問時，常常對不到。",
        "連結": "連結：Windows、Mac 驅動程式、保固、訂購單都對；問 HP 碳粉價格、「你們幾點開」沒出。",
        "不相干": "跟印表機無關的問題：2 題亂出（問「新的印表機紙」「辦公用品」時出了印表機的圖）。"}
EXPL_M22 = {"產品（有講型號）": "問題裡有型號：該出的那張都有出。",
        "產品（沒講型號）": "沒講型號：27 題找到。錯的多半是題目本身沒有線索（例如「這個有現貨嗎？」「能印幾頁？」），或把墨水、碳粉搞混。",
        "只有描述的圖": "只有描述的圖：比 M18 多對 2 題（電源線那兩題列在接線圖候選裡）。",
        "連結": "連結：10 題對；問 HP 碳粉價格、「你們幾點開」沒出。",
        "不相干": "不相干：1 題亂出（「新的印表機紙」出了印表機）。"}
SH18 = blind_sheet(R15, "M18", "這一輪用「AI 換標準說法」。", EXPL_M18, "「AI 換標準說法」有沒有幫忙：同一批 130 題、同一批資料，只差有沒有換說法重算",
                   "藍字是在 Mac 上用同一批資料重算的（換說法那欄和畫面上實際跑的結果一模一樣）。不換說法反而多對 7 題：phi4-mini 換說法時常編出不存在的型號（例如 XYZ123）或改錯字，讓比對變差。", "AI 換成的說法")
_cnt = lambda R_: {k: sum(1 for r, q in zip(R_["blind"]["rows"], BQ) if q["kind"] == k and r[1]) for k in dict.fromkeys(q["kind"] for q in BQ)}
R23["blind"]["offline"] = {"上一輪（M22）": _cnt(R19), "這一輪（M26）": _cnt(R23)}
EXPL_M26 = {"產品（有講型號）": "問題裡有型號：該出的那張都有出。",
        "產品（沒講型號）": "沒講型號：25 題找到（M22 是 27）。少的 2 題（第 52、56 題「這個碳粉有貨嗎」「這是原廠的嗎」）本身沒有線索，上次是剛好排進 5 個候選裡，這次排名換了就沒排進去。",
        "只有描述的圖": "只有描述的圖：6 題對，和 M22 一樣。",
        "連結": "連結：10 題對，和 M22 一樣；問 HP 碳粉價格、「你們幾點開」沒出。",
        "不相干": "不相干：1 題亂出（「新的印表機紙」出了印表機），和 M22 一樣。"}
SH26 = blind_sheet(R23, "M26", "這一輪圖和連結改成關鍵字＋意思一起排名、最符合的看不到就不出。", EXPL_M26, "和上一輪比：同一批 130 題、同一批資料",
                   "從兩輪的結果數出來的。合計少 2 題，都在「沒講型號、題目本身沒有線索」那類（例如「這個碳粉有貨嗎？」）：上次是剛好被排進 5 個候選裡。", "實際拿去找的句子（加上對照表的字）")
SH22 = blind_sheet(R19, "M22", "這一輪拿掉 AI 換說法，改用對照表（意思一樣的字綁一組）。", EXPL_M22, "對照表有沒有幫忙：同一批 130 題、同一批資料，只差有沒有對照表重算",
                   "藍字是在 Mac 上用同一批資料重算的（有對照表那欄和畫面上實際跑的結果一模一樣）。兩欄一樣：130 題裡只有 8 題用到對照表（都是 cyan、magenta 這種字），而這些題目本來就答對，所以分數沒變。對照表的用處在客人說「紅色」「藍色」這種跟資料不同的叫法（調整用的題目裡有，出題的 gemma4 沒這樣問）。", "實際拿去找的句子（加上對照表的字）")

EXPL_M40 = {"產品（有講型號）": "問題裡有型號：該出的那張都有出。", "產品（沒講型號）": "沒講型號：和 M26 每一題都一樣。錯的多半是題目本身沒有線索。",
        "只有描述的圖": "只有描述的圖：和 M26 一樣。", "連結": "連結：和 M26 一樣；問 HP 碳粉價格、「你們幾點開」沒出。", "不相干": "不相干：1 題亂出，和 M26 一樣。"}
R36["blind"]["offline"] = {"上一次（M26）": _cnt(R23), "這一次（M40）": _cnt(R36)}
SH40 = blind_sheet(R36, "M40", "這一輪回答模型換成會思考的 gemma4:e4b。", EXPL_M40, "和上一次盲測比：同一批 130 題，M26 用 phi4-mini 回答", "出圖和連結是照問題找的，不看回答，所以換回答模型幾乎不影響這個分數。", "實際拿去找的句子（加上對照表的字）")

# ---------- 推薦問題（M06）----------
ws5 = wb.create_sheet("推薦問題")
SG = [("M06", no, ch, rk) for no, ch, rk in [(1,10,3),(2,2,1),(3,6,1),(4,5,2),(5,5,1),(6,10,5),(7,3,1),(8,3,5),(9,10,4),(10,2,1),(11,10,2),(12,2,5),(13,3,2),(14,2,1),(15,3,1),(16,2,4),(17,2,5),(18,2,3),(19,2,4),(20,2,2),(21,2,3),(22,2,2),(23,2,1),(24,2,1)]]
SG8 = [(1,5,5),(2,5,2),(3,6,1),(4,2,5),(5,2,4),(6,6,3),(7,3,1),(8,2,1),(9,11,3),(10,3,3),(11,2,2),(12,6,3),(13,2,4),(14,2,3),(15,3,2),(16,3,5),(17,2,1),(18,10,5),(19,2,1),(20,2,1),(21,2,3),(22,2,1),(23,3,2),(24,3,1),(25,2,2),(26,10,2),(27,2,5),(28,2,2),(29,2,4),(30,10,4),(31,2,3),(32,2,1),(33,2,1),(34,2,1)]
QM06 = {x["no"]: x["q"] for x in QJ}; QM08 = {x["no"]: x["q"] for x in Q2}
rows5 = [(b, no, QM06[no], ch, rk) for b, no, ch, rk in SG] + [("M08", no, QM08[no], ch, rk) for no, ch, rk in SG8] + \
        [("M11", no, QM08[no], ch, rk if rk else "答找不到，不放進推薦") for no, ch, rk, skip in R10["suggest"]] + \
        [("M13", no, QM08[no], ch, rk if rk else "答找不到，不放進推薦") for no, ch, rk, skip in R12["suggest"]] + \
        [("M16", no, QM08[no], ch, rk if rk else "答找不到，不放進推薦") for no, ch, rk, skip in R15["suggest"]] + \
        [("M20", no, QM08[no], ch, rk if rk else "答找不到，不放進推薦") for no, ch, rk, skip in R19["suggest"]] + \
        [("M24", no, QM08[no], ch, rk if rk else "答找不到，不放進推薦") for no, ch, rk, skip in R23["suggest"]] + \
        [("M29", no, QM08[no], ch, rk if rk else "答找不到，不放進推薦") for no, ch, rk, skip in R28["suggest"]] + \
        [("M32", no, QM08[no], ch, rk if rk else "答找不到，不放進推薦") for no, ch, rk, skip in R31["suggest"]] + \
        [("M37", no, QM08[no], ch, rk if rk else "答找不到，不放進推薦") for no, ch, rk, skip in R36["suggest"]] + \
        [("M52", no, QM08[no], ch, rk if rk else "答找不到，不放進推薦") for no, ch, rk, skip in R55["suggest"]]
rows5 = gap(rows5)
H5 = ["批次","題號","問題","整題幾個字","打到第幾個字出現","出現時排第幾（共 5 個）","選了之後填進框","有沒有自己送出","省下幾成打字"]
title(ws5, "推薦問題：M06、M08、M11、M13、M16、M20、M24、M29、M32、M37、M52 的結果（批次欄分開）", len(H5))
for i, h in enumerate(H5):
    c = ws5.cell(row=2, column=i + 1, value=h); c.font = hdr_font; c.fill = hdr_fill; c.alignment = Alignment(vertical="center", wrap_text=True)
for k, row in enumerate(rows5):
    r = 3 + k
    if row[0] is None: continue
    b_, no, q, ch, rk = row
    skip = isinstance(rk, str)
    for j, v in enumerate((b_, no, q, f"=LEN(C{r})", ch, rk, "" if skip else "是", "" if skip else "沒有", "" if skip else f"=1-E{r}/D{r}")):
        c = ws5.cell(row=r, column=j + 1, value=v); c.font = Font(name=FONT, color="0000FF" if j in (4, 5) else "000000"); c.alignment = Alignment(vertical="top", wrap_text=True); c.border = border
        if b_ in ("M08", "M13", "M20", "M29"): c.fill = grey
    ws5[f"I{r}"].number_format = "0%"
e = 3 + len(rows5)
ws5[f"A{e+1}"] = "合計"; ws5[f"A{e+1}"].font = Font(name=FONT, bold=True)
for b_ in ("M06", "M08", "M11", "M13", "M16", "M20", "M24", "M29", "M32", "M37", "M52"):
    rr = e + 1 + ("M06", "M08", "M11", "M13", "M16", "M20", "M24", "M29", "M32", "M37", "M52").index(b_)
    ws5[f"B{rr}"] = b_
    ws5[f"E{rr}"] = f'=AVERAGEIF(A3:A{e-1},"{b_}",E3:E{e-1})'; ws5[f"E{rr}"].number_format = "0.0"
    ws5[f"F{rr}"] = f'=COUNTIFS(A3:A{e-1},"{b_}",F3:F{e-1},1)&" 題排第 1"'
    ws5[f"I{rr}"] = f'=AVERAGEIF(A3:A{e-1},"{b_}",I3:I{e-1})'; ws5[f"I{rr}"].number_format = "0%"
ws5[f"A{e+12}"] = "怎麼測的：題目先被問過（M06 每題 2 次；M08 每題 2～5 次），再一個字一個字打，看想問的那題第幾個字出現在推薦裡、排第幾，用上下鍵選它按 Enter。"
ws5[f"A{e+13}"] = "很多題都是 How do I… 或 What is… 開頭，所以要多打幾個字才分得出來；被問越多次的排越前面。"
for rr in (e + 12, e + 13): ws5.merge_cells(f"A{rr}:I{rr}")
for i, w in enumerate([7, 6, 52, 10, 12, 14, 12, 12, 12]): ws5.column_dimensions[chr(65 + i)].width = w
ws5.freeze_panes = "A3"
fit_rows(WS39A, 2); fit_rows(WS39B, 2); fit_rows(WS42A, 2); fit_rows(WS42P, 2); fit_rows(WS42B, 2); fit_rows(WS51, 2, E51); fit_rows(WS55, 2, E55); fit_rows(WS56, 2, E56); fit_rows(WS59, 2, E59); fit_rows(WS57, 2); fit_rows(WS54A, 2); fit_rows(WS54P, 2); fit_rows(WS54B, 2); fit_rows(ws4, 3, 25); fit_rows(ws6, 2); fit_rows(ws5, 2); fit_rows(ws7, 3); fit_rows(ws8, 2); fit_rows(ws9, 3); 
for w18, e18_, rt_ in (SH18, SH22, SH26, SH40):
    fit_rows(w18, 23, e18_); w18.row_dimensions[rt_ + 1].height = 48
for (w14, e14_), nts in ((SH14, NOTES_M14), (SH17, NOTES_M17), (SH20_, NOTES_M21), (SH25_, NOTES_M25), (SH30_, NOTES_M30), (SH33_, NOTES_M33), (SH38_, NOTES_M38), (SH53_, NOTES_M53)):
    fit_rows(w14, 2, e14_ + 2)
    for i in range(len(nts)): w14.row_dimensions[e14_ + 4 + i].height = 20 if i == 0 else 34
for w10, w11, w12, e10_ in (SH11, SH13, SH16, SH19, SH23, SH28, SH31, SH36, SH52):
    fit_rows(w10, 2, e10_ + 6); fit_rows(w11, 2); fit_rows(w12, 3); w10.row_dimensions[e10_ + 7].height = 34
ws7.row_dimensions[1].height = 20; ws7.row_dimensions[2].height = 34; ws9.row_dimensions[1].height = 20; ws9.row_dimensions[10].height = 18; ws9.row_dimensions[11].height = 34; ws6.row_dimensions[last+2].height = 20
ws4.row_dimensions[2].height = 50; ws4.row_dimensions[10].height = 18; ws4.row_dimensions[25].height = 18
for rr in (e + 12, e + 13): ws5.row_dimensions[rr].height = 34
for w_ in (ws4, ws5, ws6, ws7, ws8, ws9, SH14[0], SH17[0], SH20_[0], SH25_[0], SH30_[0], SH33_[0], SH38_[0], SH18[0], SH22[0], SH26[0], SH40[0], WS39A, WS39B, WS42A, WS42P, WS42B, WS51, WS55, WS56, WS57, WS59, WS54A, WS54P, WS54B, SH53_[0]) + SH11[:3] + SH13[:3] + SH16[:3] + SH19[:3] + SH23[:3] + SH28[:3] + SH31[:3] + SH36[:3] + SH52[:3]:
    w_.page_setup.orientation = "landscape"; w_.page_setup.fitToWidth = 1; w_.page_setup.fitToHeight = 0; w_.sheet_properties.pageSetUpPr.fitToPage = True

import re as _re
_fam = ["出圖單句(", "出圖對話(", "出圖試算("]
def _key(i_ws):
    i, w = i_ws; m = _re.match(r"(.+)\((M\d+)\)$", w.title)
    if not m: return (i, 0, 0)
    first = min(j for j, x in enumerate(wb._sheets) if _re.match(r"(.+)\((M\d+)\)$", x.title) and (x.title.split("(")[0] in m.group(1) or m.group(1) in x.title.split("(")[0] or (m.group(1) + "(" in _fam and x.title.split("(")[0] + "(" in _fam)))
    return (first, int(m.group(2)[1:]), _fam.index(m.group(1) + "(") if m.group(1) + "(" in _fam else 0)
wb._sheets = [w for _, w in sorted(enumerate(wb._sheets), key=_key)]
wb.save(OUT); print("saved", len(B), "batches", len(D), "items", len(Q), "questions")
