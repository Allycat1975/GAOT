# SKILL: watch
## Watch a Video and Answer Questions About It
### Version: 1.0 | Date: 2026-05-30
### Warehouse: genesis_holdings/_warehouse/skills/watch/
### Status: ACTIVE — installed at ~/.claude/skills/watch/

---

## WHAT THIS SKILL DOES

The `watch` skill gives Claude the ability to analyse any video — YouTube, Vimeo, TikTok, local files, and most yt-dlp-supported sources. It:

1. Downloads the video via `yt-dlp`
2. Extracts auto-scaled frames as JPEGs via `ffmpeg` (capped at 100 frames, ≤2 fps)
3. Pulls a timestamped transcript from native captions (free) or Whisper API fallback
4. Hands frames + transcript to Claude, which then reads the images and answers questions

Claude sees both what is on screen (frames) and what is said (transcript), grounded in timestamps throughout.

**This skill exists because:** Video is increasingly the medium for legal hearings, depositions, instructional content, evidence, investment pitches, and regulatory filings. The ability to watch and analyse video without manual transcription is a material capability advantage across every Genesis Holdings venture.

---

## WHEN TO USE THIS SKILL

Invoke `/watch` when:
- **Legal / LEX:** Deposition recordings, hearing clips, video evidence in a matter (Chinese Wall rules still apply — process only the matter you are walled into)
- **Research:** Lecture recordings, conference presentations, expert interviews
- **IP / ARIA:** Product demonstration videos, competitor demonstrations, patent walkthroughs
- **Business intelligence:** Earnings calls, press conferences, investor pitches
- **Training:** Instructional videos, onboarding content
- **General:** Any time a user says "watch this" or pastes a video URL with a question

---

## INVOCATION

```
/watch <video-url-or-path> [question]
```

**Examples:**
```
/watch https://youtu.be/abc123 what are the key claims made?
/watch C:\Users\Laurien\Downloads\deposition.mp4 summarise the witness testimony
/watch https://youtu.be/abc123 --start 5:30 --end 8:00 what is shown at this section?
```

The skill is invoked via the Claude Code `/watch` command. It is user-invocable (listed as a skill in the Claude Code UI).

---

## WINDOWS-SPECIFIC NOTES

**Critical:** On Windows, use `python` not `python3`. The `python3` command on Windows is the Microsoft Store stub.

The setup script handles this by detecting `platform.system() == "Windows"` and printing winget install instructions for missing binaries.

**Dependencies (all installed on this machine as of 2026-05-30):**
| Binary | Status | Install command if missing |
|--------|--------|---------------------------|
| `ffmpeg` | ✅ Installed | `winget install Gyan.FFmpeg` |
| `ffprobe` | ✅ Installed | `winget install Gyan.FFmpeg` |
| `yt-dlp` | ✅ Installed | `winget install yt-dlp.yt-dlp` |

**Config file:** `C:\Users\Laurien\.config\watch\.env`

The `chmod 600` warning on Windows is cosmetic — Windows uses ACLs, not Unix permissions. Ignore it.

---

## WHISPER API KEY (SETUP REQUIRED)

Whisper is the transcription fallback for videos without native captions (local files, platforms that don't provide subs). Without a key the skill still works for captioned videos (YouTube etc.), returning frames-only for others.

**Config file path:** `C:\Users\Laurien\.config\watch\.env`

Set one of:
```
GROQ_API_KEY=...    ← preferred: cheaper, faster (Whisper Large v3 via Groq)
OPENAI_API_KEY=...  ← fallback
```

Get a Groq key at: `https://console.groq.com/keys` (free tier available)

---

## PIPELINE ARCHITECTURE

```
User input (URL or path)
        │
        ▼
scripts/download.py    ← yt-dlp: downloads video + pulls native captions (.vtt)
        │
        ├──► scripts/frames.py      ← ffmpeg: extracts auto-scaled JPEGs
        │                               Budget: ≤100 frames, ≤2 fps
        │
        └──► scripts/transcribe.py  ← parses .vtt captions if available
                │
                └──► scripts/whisper.py  ← Groq/OpenAI fallback if no captions
                                             Audio: mono 16kHz, ~0.5 MB/min
        │
        ▼
watch.py (entry point) ← prints markdown report with frame paths + transcript
        │
        ▼
Claude reads frames (Read tool, parallel) + transcript → answers user
```

---

## TOKEN COST ESTIMATES

| Scenario | Approx tokens |
|----------|--------------|
| 80 frames @ 512px | 50–80k image tokens |
| 10-min transcript | ~3k text tokens |
| Focused section (30s) | ~5–15k total |

Use `--max-frames 40` to halve image token cost when full detail is not needed. Only bump `--resolution 1024` when the user needs to read on-screen text.

---

## LIMITS AND FAILURE MODES

| Situation | Handling |
|-----------|----------|
| Video >10 minutes | Script prints a warning; offer `--start`/`--end` to focus |
| No captions + no Whisper key | Frames-only — tell the user |
| Login-required / geo-locked video | yt-dlp error to stderr — tell user plainly |
| Whisper API fails | Try `--whisper openai` if Groq failed (or vice versa) |
| Follow-up question same session | Do NOT re-run — frames/transcript already in context |

---

## SECURITY AND CHINESE WALL

- Video is downloaded and processed **locally** — nothing uploaded except audio to Whisper API (when no captions)
- Audio goes only to the configured Whisper endpoint (Groq or OpenAI) — never to any other service
- Working files live in a system temp dir; delete with `rm -rf <workdir>` when done
- **LEX Chinese Wall:** When processing video evidence for a matter, treat the content as matter-specific. Do not allow frame or transcript content to migrate to another matter context. The wall rules apply to video content exactly as they apply to documents.

---

## INSTALLATION STATUS

The skill is installed system-wide for this machine at `C:\Users\Laurien\.claude\skills\watch\`. It is automatically available as `/watch` in every Claude Code session.

To use in a new Claude Code session: type `/watch <url>` — the skill registers itself from `~/.claude/skills/watch/SKILL.md`.

---

## USE CASES BY GENESIS VENTURE

| Venture | Use case |
|---------|----------|
| **LEX** | Video depositions, hearing recordings, video evidence (wall enforced) |
| **IP ACCESS** | Patent demonstration videos, competitor product demos |
| **ARIA** | Research lectures, conference talks, expert video interviews |
| **XAIRU EQUINE** | Training videos, facility walkthroughs, instructional content |
| **Paperclip** | Sprint demos, stakeholder update recordings |

---

*watch skill | v1.0 | Genesis Holdings Warehouse | 2026-05-30*
*Upstream: github.com/bradautomates/claude-video | License: MIT*
