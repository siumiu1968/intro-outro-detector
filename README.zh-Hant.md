<p align="right"><a href="README.md">English</a></p>

<img src="docs/intro-outro-zh.svg" width="100%" alt="Intro / Outro Detector。同一段片頭，第一條影片在 00:08 至 00:48 播放，第二條則在 00:14 至 00:54。">

# Intro / Outro Detector 片頭片尾偵測工具

為電視劇、紀錄片、錄播課程、網上節目、動畫 OP／ED 和其他長影片找出**跳過片頭、片尾**的時間。只要有兩條或以上含重複片段的影片，就可以先找相似的聲音，再分別核對開始與結束畫面。即使每集開場劇情長度不同，也會用各自的時間軸計算。

[試用示範](#第一次試用) · [接入網頁播放器](#接入網頁播放器) · [偵測原理](docs/detection.zh-Hant.md) · [JSON 範例](docs/example.json) · [下載 ZIP](https://github.com/siumiu1968/intro-outro-detector/archive/refs/heads/main.zip)

[![測試](https://github.com/siumiu1968/intro-outro-detector/actions/workflows/test.yml/badge.svg)](https://github.com/siumiu1968/intro-outro-detector/actions/workflows/test.yml)
[![授權](https://img.shields.io/badge/license-MIT-70dfff)](LICENSE)

## 第一次試用

先安裝 **Python 3.10 或以上** 及 **FFmpeg**，確保命令列可執行 `ffmpeg` 和 `ffprobe`。建議使用 FFmpeg 6 或以上，示範另需 `libx264` 和 AAC 編碼器。安裝工具時會一併安裝 NumPy，無需 GPU、帳號或下載模型。

已安裝 [uv](https://docs.astral.sh/uv/) 和 Git 的使用者可用一行指令開啟本機介面。

```sh
uvx --from git+https://github.com/siumiu1968/intro-outro-detector intro-outro ui
```

也可以[下載原始碼](https://github.com/siumiu1968/intro-outro-detector/archive/refs/heads/main.zip)，解壓後進入專案目錄，在 Python 虛擬環境執行以下兩行。

```sh
python -m pip install .
intro-outro ui
```

1. 在瀏覽器右上角選「繁體中文」，再按「試用示範」。程式會在本機產生兩集風景畫面及測試噪音。
2. 珊瑚紅為片頭，冰藍為片尾。按「並排比對」可逐條查看四個分界。切換「片段內」與「片段外」，確認跳過前後有沒有漏掉內容。
3. 按「匯出 JSON」保存結果。完成後在終端按 Ctrl+C 關閉服務。

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/review-zh.webp">
  <img src="docs/demo-zh.webp" width="100%" alt="本機示範比對兩條影片，珊瑚紅為片頭，冰藍為片尾。每條影片都有四個分界預覽。">
</picture>

[查看核對畫面的靜態截圖](docs/review-zh.webp)

| 合成示範 | 片頭 | 片尾 |
|---|---|---|
| E01 | 00:08–00:48 | 02:06–02:48 |
| E02 | 00:14–00:54 | 02:11–02:53 |

這些分界由示範程式預先設定，方便驗證工具。真實節目仍要核對，尤其是音樂先響起、角色還在說話的場景。

## 分析自己的節目

每次選 **2 至 12 條不同的影片**，例如幾集電視劇或幾堂有固定開場的錄播課程。請按片頭片尾、剪輯版本和聲軌分組。電視播出版及網上版要分開分析。版本名稱只用於記錄，程式無法替你辨別所有剪輯差異。

| 來源 | 使用方式 |
|---|---|
| MP4、MOV、MKV、WebM、TS | 拖放至本機介面，工具依檔名的數字順序排列。大型檔案可直接使用命令列，省去暫存副本。 |
| HTTP(S) 影片、HLS 隨選串流 | 每行貼一個可信的媒體網址。優先使用固定畫質及聲軌的播放清單。一般播放網頁和直播頻道無法直接使用。 |
| 自家片庫或播放器 | 透過 Python 或 JSON 清單指定集數 ID。將建議時間和已確認時間分開儲存。 |

### 命令列

```sh
intro-outro demo
intro-outro scan --edition S01-web ep01.mkv ep02.mkv ep03.mkv -o cuts.json
intro-outro scan --manifest season.json -o stream-cuts.json
```

省略 `-o` 時，程式將 JSON 寫到標準輸出，進度另寫到標準錯誤。輸出檔案必須使用新檔名。找不到 `intro-outro` 指令時可用 `python -m intro_outro` 代替。

每份[清單](docs/season.example.json)只放一個版本。請將範例網址換成自己的媒體網址。本機相對路徑以清單所在目錄為準。

```json
{
  "edition": "S01-web",
  "episodes": [
    {"id": "S01E01", "source": "https://media.example.org/01/index.m3u8"},
    {"id": "S01E02", "source": "https://media.example.org/02/index.m3u8"}
  ]
}
```

### Python 整合

```python
from intro_outro import Episode, scan

report = scan([Episode("E01", "01.mp4"), Episode("E02", "02.mp4")], edition="S01-web")
for episode in report["episodes"]:
    for part in ("opening", "ending"):
        cue = episode[part]
        if cue["state"] == "proposed":
            print(episode["id"], part, cue["start"], cue["end"])
```

## 接入網頁播放器

在自己的後端用命令列或 Python 分析可信的片源。`episodes[].id` 可以使用網站原有的影片短 ID。為不同系列、剪輯及聲軌設定獨立的 `edition`。串流平台、片庫和其他網站都可以讀取同一種 [JSON 報告](docs/example.json)，無需指定平台的帳戶或外掛。

[HTML 影片範例](examples/skip-button.mjs)不依賴框架。將模組複製到專案，讓播放器載入相應的影片，再用 JavaScript 模組執行以下程式。示範只核准測試片 E01 已知的第 8 至 48 秒片頭。

```html
<video id="player" controls></video>
<button id="skip" type="button" hidden>跳過片頭</button>
```

```js
import { approvedCues, bindSkip } from "./examples/skip-button.mjs";

const report = await (await fetch("./docs/example.json")).json();
const key = { edition: "demo", id: "E01" };
const approvals = [{ ...key, part: "opening", start: 8, end: 48 }];
const video = document.querySelector("#player");
const button = document.querySelector("#skip");
const detach = bindSkip(video, button, approvedCues(report, key, approvals), {
  opening: "跳過片頭", ending: "跳過片尾"
});
```

接入自己的網站時，換成實際報告和獨立保存的人手核准紀錄。影片 ID、版本、片段類型和時間都要一致。未核准、時間有變、不能跳至目標位置或仍屬 `review` 的項目不會顯示按鈕。觀眾按下按鈕才會跳過。切換影片前先執行 `detach()`，再綁定下一條影片。其他播放器可單獨使用 `approvedCues`。[查看接入測試](tests/skip-button.test.mjs)

## 如何判斷

工具先從每集頭尾擷取音訊指紋，找出相同聲音在各集相隔多少秒。再對齊波形，檢查混音或對白差異，最後逐格核對畫面。片頭和片尾獨立判斷，分別比對片段首尾畫格及聲音分界附近的樣本。其他影片有任何一條不符或缺少證據，該片段就不會獲得建議時間。

每條影片都使用自己的時間軸，波形顯示實際讀取範圍的音量，長片中段會收合。`start` 是片段的第一格，`end` 是跳過後繼續播放的位置。按「片段外」可查看緊鄰分界的畫格。

| 結果 | 處理方式 |
|---|---|
| `proposed` | 證據吻合，提供 `start` 和 `end` 秒數作人手確認。 |
| `review` | 有疑點。斜紋位置為音訊估算，請勿直接用來跳過。 |
| `no_match` | 未找到可用的重複片段。該集仍可能有片頭或片尾。 |

[詳閱比對原理、門檻、JSON 欄位與限制](docs/detection.zh-Hant.md)。工具不會修改影片、寫入播放器資料庫或自行排程。

## 適用範圍

- 影片須可定位，片長已知且至少一分鐘。頭尾各分析最多 7 分鐘或片長的 45%，取較短者。太遲出現的片頭、換歌及極短台徽都可能漏判。
- 重複的上集回顧、贊助商廣告或相同對白可能被誤認。每集名單不同的滾動字幕、不同畫面幀率和混音也可能讓系統保留結果。
- 聲音比對只能發現混音差異，無法聽懂每句對白。請特別留意特別篇、片尾彩蛋及預告。
- 只分析第一條視訊及音訊軌道。直播、DRM、登入流程及途中改變剪輯版本的串流不在支援範圍。

## 私隱與操作

只分析你有權處理的影片。本機介面只監聽 `127.0.0.1`，供個人使用。每次上傳合計最多 12 GiB，暫存副本會在正常完成或分析失敗後清理。瀏覽器在重新分析或關閉頁面前保留預覽圖。命令列直接讀取原檔。

只貼可信的串流。FFmpeg 可能多次存取影片主機、重新導向及清單內的其他主機，包括本機可以連接的內部網絡。請勿將服務公開至互聯網，或代陌生人處理網址。帶有簽名的網址請放在私人清單，避免留在終端歷史或 Git。系統工具仍可能讀到 FFmpeg 啟動參數。報告只有版本、集數標籤和判斷依據，不包含片源路徑、網址或預覽圖。

## 測試與回報

安裝後在專案目錄執行 `python -m unittest discover -s tests -v`。測試會產生短片頭、長片尾、不同畫面及疊加聲音的樣本，並以本機 HTTP 伺服器實測 HLS。網頁播放器範例可用 Node.js 20 或以上執行 `node --test tests/skip-button.test.mjs`。

[回報問題](https://github.com/siumiu1968/intro-outro-detector/issues/new)時，請附作業系統、Python 與 FFmpeg 版本、格式、預期分界和去除敏感資料的結果。請勿上傳私人網址、帳號資料或受版權保護的影片。

本工具採用 [MIT 授權](LICENSE)。FFmpeg 需另行安裝。使用 Jellyfin 的讀者也可參考 [Intro Skipper](https://github.com/intro-skipper/intro-skipper)。
