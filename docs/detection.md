# How the detector finds a cut

[繁體中文](detection.zh-Hant.md) · [Quick start](../README.md) · [Full sample report](example.json)

A title sequence can follow a different amount of story in every episode. Search for matching content first. Use the timestamp on each episode's own timeline to position the skip.

For example, in the generated demo, episode 1 starts its opening at 8 seconds. Episode 2 starts at 14. Matching audio is six seconds later in the second episode. The end credits move by five seconds instead. A single offset applied to the entire episode would be wrong for at least one of the two cuts.

## 1. Choose comparable episodes

[Media input](../src/intro_outro/media.py) accepts 2–12 unique episode IDs and sources. Group by show, season, edit, provider and language mix before calling `scan`. The label `edition` travels with the results. The detector has no external catalogue and cannot infer whether two URLs point to the same cut. It rejects exact duplicate non-silent audio windows of equal-length episodes.

FFprobe reads the duration. For duration `D`, the detector decodes `W = min(420 s, 0.45 × D)` at each end. It searches the first window only for an opening and the last only for an ending. These windows cannot overlap. Content in the middle is outside the search.

For each seek the decoder preserves presentation timestamps, shifts the media origin to zero and starts up to eight seconds early. It trims the decoded data to the requested interval on that clock. This keeps a transport stream’s nonzero starting timestamp out of the cut times.

Local input uses a file-only protocol list. Network input uses FFmpeg's HTTP, HTTPS, TCP and TLS protocols. Use a finished, seekable HLS media playlist with stable timestamps. For adaptive streams, pass one rendition per episode. Streams without a known duration are rejected. HLS segment boundaries, audio encoder delay and initial timestamps can shift the reported time relative to another container. Treat a remux as a different edition until you check it.

## 2. Build the audio fingerprint

[Sound matching](../src/intro_outro/sound.py) decodes the first audio track to mono at 4,000 samples a second. It produces a sequence of local descriptors, without querying a song-recognition service.

- Apply a Hann window over 800 samples every 400 samples. The windows are 200 ms wide and advance by 100 ms.
- Compute the power spectrum with a real FFT. Pool energy into 32 bands from roughly 60 to 2,000 Hz, take the logarithm and subtract each frame's mean.
- Compare the current spectral shape with the one 300 ms earlier. Normalize both the shape and the difference, weight the difference by 0.85 and normalize the concatenated 64 values. Quiet frames below mean square `1e-8` get zero vectors.

The shape carries information about the balance of frequencies. Its change distinguishes two moments with a similar overall sound. The vector dot product measures cosine similarity. It is a ranking signal, never a probability of a correct skip.

## 3. Find the best repeated interval

Every fourth descriptor in episode A votes for its closest descriptor in B when similarity exceeds 0.65. A vote is the difference between the two frame indices. An aligned title sequence contributes many votes for the same difference.

The detector considers the eight most popular shifts with at least six votes. Along each alignment it averages similarity over 11 descriptors. It keeps sustained matches above 0.62, joining interior gaps up to five seconds for a later mix check. For example, a brief line of dialogue should reach review rather than splitting a theme into two apparently clean parts.

It ranks candidate runs of at least six seconds and mean similarity of at least 0.63 by duration times similarity. The strongest candidate per pair and per window continues. Candidates outside **8–300 seconds**, or within one second of the interior search boundary, go to review. A pair can contain two different recurring sequences. Only one gets examined in each window.

## 4. Check for a changed mix

The audio fingerprint locates the region coarsely. A cross-correlation search within ±200 ms then finds one sample offset for the whole region. Quarter-second blocks are compared using absolute normalized waveform correlation. This tolerates gain changes and polarity inversion while retaining evidence of an inserted sound.

The outer half-second on either side is left to the picture check. Three consecutive blocks below 0.86, or more than 3.5% weak blocks, trigger `changed_mix`. Dubbed audio, drift, edits and added dialogue can all cause this. A quiet voice, very short interjection or identical dialogue in both episodes may pass. The tool does not transcribe speech.

## 5. Verify video on each timeline

[Picture verification](../src/intro_outro/vision.py) requests the candidate and up to three seconds of surrounding video. FFmpeg reduces each decoded frame to 32 × 18 grayscale pixels and retains presentation timestamps. The detector finds the closest neighboring frames within 85 ms of the audio alignment. It repeats this check with the episodes reversed.

A frame needs visible contrast and a mean absolute brightness difference under 14 on a 0–255 scale. At least three consecutive matching frames establish a stable run. From the first stable frame to the end of the last run, more than 7% unmatched frames or a continuous gap of at least 0.6 seconds triggers review. A motion check rejects near-static title cards. The picture edges must stay within two seconds of the audio estimate. The boundary times from both directions must agree with the audio offset within 0.2 seconds.

The detector also checks each end separately. Anchored to the audio alignment, it compares frames 0.25, 0.50 and 0.75 seconds inside each audio edge. This catches changed shots that would otherwise shorten the matching picture run. If it found a verified run, it also compares its first and last included frames on each video's own clock. A mean difference of 14 or more counts as `different`. If a sample is missing or either image has brightness standard deviation below 9, the pair cannot establish a match. Differences take precedence over uncertainty. `similar` means all samples passed, not pixel identity. Recompression, fades or an edit very close to the boundary can change the result.

Times are seconds from the start of the corresponding playable file. `start` is the first retained matching frame. `end` is exclusive, the first frame after the retained run, or the media duration at the end of the file. Millisecond formatting does not guarantee millisecond accuracy. A 24 fps frame alone spans about 42 ms.

## 6. Combine evidence and review

[Decision logic](../src/intro_outro/detector.py) evaluates all distinct pairs. Each proposed interval must pass against **every other video in that batch**. A partial match goes to review. When none of the other videos share audio, the state is `no_match`. Separate batches help when a series changes its theme. If verified starts or ends differ by more than 0.5 seconds, the detector also withholds the suggestion. Otherwise it selects an observed pair of boundaries closest to the median.

| JSON field | Interpretation |
|---|---|
| `schema`, `unit`, `edition` | Format version 1, seconds and the caller's version label |
| `episodes[].id`, `duration` | The stable ID or generated ordinal, and the source's duration |
| `opening`, `ending` | Independent objects with `state` and a `checks` list |
| `start`, `end` | Only present on `proposed` entries. Review the half-open interval `[start, end)` before use |
| `checks[].peer`, `audio`, `similarity` | Comparison episode, rough audio interval and mean descriptor similarity |
| `checks[].boundaries.start` and `.end` | Separate `similar`, `different` or `uncertain` results at the two ends. Omitted if video comparison was never reached. A rejected run may still have audio-aligned samples |
| `checks[].frames` or `reason` | Frame boundaries for a passing pair, or why the check failed |
| `reasons` | All reasons for a `review` state. A `no_match` has no checks |

Inside previews show the first included frame and the last before the exclusive end. Outside previews show the previous and following frames when available. The audio envelope is display-only. It stays out of the exported report, as do the thumbnails. The two scanned windows are magnified when each covers less than 35% of a video. A break in the line marks omitted time.

The browser displays an audio estimate from the first matching pair for a review row. Do not use `checks[].audio` as a fallback skip. Store reviewed markers separately, keyed by edition and episode. When updating a library, keep existing manual decisions and compare new reports before replacing anything.

## Testing and costs

After installation, run `python -m unittest discover -s tests -v`. [The tests](../tests/test_detector.py) generate clips locally using deterministic, filtered random noise and moving landscapes. The local HLS server remuxes the same files to verify the stream path. [Browser service checks](../tests/test_web.py) cover temporary file cleanup, interrupted uploads and rejection of cross-origin submissions.

| Test case | Expected behavior |
|---|---|
| Different cold opens, three episodes | Recover each episode's own opening and ending |
| 12-second title and 165-second credits | Detect both durations without assuming a 90-second theme |
| First frame and end of file | Keep zero and the media duration as valid boundaries |
| Same sound, different picture | Flag the opening and retain the independent ending |
| Only the opening or closing shot changes, with 3.5 seconds of offset | Flag the changed end and withhold the suggestion |
| Added layer of sound | Hold the affected section for review |
| Silence or unrelated noise | No shared interval |
| Missing frame data, conflicting peers or a static picture | Withhold the proposed skip |

The synthetic checks are regression tests. They cannot establish precision on a real series. To evaluate a new library, reserve unseen episodes. Mark the first and first-after frames on each edition by hand. Keep missing cues, harmful skips into story, review rate and the distribution of start/end errors separate. A low error on the easy cases can hide a high review rate.

For `N` episodes the detector checks `N × (N − 1) / 2` pairs. Twelve episodes mean 66 pairs. Audio descriptors are reused within one run. Video is read again for matching pairs, and the UI requests extra previews. Network usage depends on seek support, keyframes and playlist layout. Start with a small local batch. Use a fixed rendition or a local copy if the source is expensive to seek.

## Further reading

- [FFmpeg filters](https://ffmpeg.org/ffmpeg-filters.html) covers the `showinfo` and `trim` filters used to retain presentation times.
- [NumPy real FFT](https://numpy.org/doc/stable/reference/generated/numpy.fft.rfft.html) describes the transform used for fingerprints and waveform alignment.
- [Intro Skipper](https://github.com/intro-skipper/intro-skipper) integrates intro and credit detection into Jellyfin. This standalone tool exposes a Python function, CLI and local review interface.
