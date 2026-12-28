# Intro / Outro Detector 片頭片尾偵測工具

[English](README.md) · [演算法與時間格式](docs/detection.zh-Hant.md) · [JSON 範例](docs/example.json) · [下載 ZIP](https://github.com/siumiu1968/intro-outro-detector/archive/refs/heads/main.zip)

將同一季的兩集或以上影片放在一起，找出每集片頭、片尾及工作人員字幕的開始和結束時間。適合電視劇、動畫 OP／ED、紀錄片和網上節目，可讀取本機檔案或 HTTP(S) 與 HLS 隨選串流（M3U8）。

例如第 1 集播了 8 秒劇情才進片頭，第 2 集則播了 14 秒。工具會分別找出兩集的時間。遇到同一首歌配上不同劇情，畫面檢查會將有疑點的片段交給人手覆核。

![兩集開場長度不同，橙色代表片頭，青綠色代表片尾，下方可核對四個分界畫面](docs/review.png)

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
2. 橙色表示片頭，青綠色表示片尾。選取集數，切換「片段內」與「片段外」，比較跳過前後的畫面。
3. 按「匯出 JSON」保存結果。完成後在終端按 Ctrl+C 關閉服務。

| 合成示範 | 片頭 | 片尾 |
|---|---|---|
| E01 | 00:08–00:48 | 02:06–02:48 |
| E02 | 00:14–00:54 | 02:11–02:53 |

這些分界由示範程式預先設定，方便驗證工具。真實節目仍要核對，尤其是音樂先響起、角色還在說話的場景。

## 分析自己的節目

每次選 **2 至 12 集**，建議先選相鄰的 3 集。確保同一季、同一剪輯版本、同一聲軌及同一播放來源。電視播出版及網上版要分開分析。版本名稱只用於記錄，程式無法替你辨別所有剪輯差異。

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

## 如何判斷

工具先從每集頭尾擷取音訊指紋，找出相同聲音在各集相隔多少秒。再對齊波形，檢查混音或對白差異，最後逐格核對畫面。每集都使用本身的時間軸。預覽圖取自分界前後各 0.25 秒，匯出的是分界時間。

| 結果 | 處理方式 |
|---|---|
| `proposed` | 證據吻合，提供 `start` 和 `end` 秒數作人手確認。 |
| `review` | 有疑點。斜紋位置為音訊估算，請勿直接用來跳過。 |
| `no_match` | 未找到可用的重複片段。該集仍可能有片頭或片尾。 |

[詳閱比對原理、門檻、JSON 欄位與限制](docs/detection.zh-Hant.md)。工具不會修改影片、寫入播放器資料庫或自行排程。

## 適用範圍

- 影片長度須為 1 至 120 分鐘。頭尾各分析最多 7 分鐘或片長的 45%，取較短者。太遲出現的片頭、換歌及極短台徽都可能漏判。
- 重複的上集回顧、贊助商廣告或相同對白可能被誤認。每集名單不同的滾動字幕、不同畫面幀率和混音也可能讓系統保留結果。
- 聲音比對只能發現混音差異，無法聽懂每句對白。請特別留意特別篇、片尾彩蛋及預告。
- 只分析第一條視訊及音訊軌道。直播、DRM、登入流程及途中改變剪輯版本的串流不在支援範圍。

## 私隱與操作

只分析你有權處理的影片。本機介面只監聽 `127.0.0.1`，供個人使用。每次上傳合計最多 12 GiB，暫存副本會在正常完成或分析失敗後清理。瀏覽器在重新分析或關閉頁面前保留預覽圖。命令列直接讀取原檔。

只貼可信的串流。FFmpeg 可能多次存取影片主機、重新導向及清單內的其他主機，包括本機可以連接的內部網絡。請勿將服務公開至互聯網，或代陌生人處理網址。帶有簽名的網址請放在私人清單，避免留在終端歷史或 Git。系統工具仍可能讀到 FFmpeg 啟動參數。報告只有版本、集數標籤和判斷依據，不包含片源路徑、網址或預覽圖。

## 測試與回報

安裝後在專案目錄執行 `python -m unittest discover -s tests -v`。測試會產生短片頭、長片尾、不同畫面及疊加聲音的樣本，並以本機 HTTP 伺服器實測 HLS。

[回報問題](https://github.com/siumiu1968/intro-outro-detector/issues/new)時，請附作業系統、Python 與 FFmpeg 版本、格式、預期分界和去除敏感資料的結果。請勿上傳私人網址、帳號資料或受版權保護的影片。

本工具採用 [MIT 授權](LICENSE)。FFmpeg 需另行安裝。使用 Jellyfin 的讀者也可參考 [Intro Skipper](https://github.com/intro-skipper/intro-skipper)。
