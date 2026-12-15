# 工作原理 · Code map

[首页](../README.md) · [开发环境](../CONTRIBUTING.md) · [验证记录](verification.md)

The Studio is a single-user Python service. The browser renders native HTML, CSS and JavaScript directly from the repository. No Node build step is needed.

```mermaid
flowchart LR
  UI[Browser] -->|loopback| API[FastAPI]
  API --> Rules[Review and revision rules]
  API -->|job request| Worker[GPU subprocess]
  Worker -->|WAV and metadata| Media[(Local media)]
  API -->|collect| Media
  API --> State[(Workspace JSON)]
  API --> Archive[Portable ZIP]
```

| Start here | Responsibility |
| --- | --- |
| [voice_design.py](../voice_design.py) · [server.py](../studio/server.py) | Launch, loopback checks, action dispatch, job collection and recovery |
| [web/](../studio/web/) | Five-step workflow, audition controls, progress, local library and import |
| [example.json](../studio/example.json) | F01 prompt, original script, dictionary v1.8.0 and validation scripts |
| [domain.py](../studio/domain.py) | Revision state, input ranges, stale readings and per-occurrence review |
| [engine.py](../studio/engine.py) · [runtime.py](../studio/runtime.py) | Model IDs, pinned revisions, pronunciation, inference, GPU checks and WAV verification |
| [narration.py](../studio/narration.py) · [gallery.py](../studio/gallery.py) | Paragraph selection, fixed reference, curated 90-second example and separate joined WAV export |
| [qtt_runtime/](../qtt_runtime/) | Pinned acceleration code and platform checks for fresh installations |
| [assets.py](../studio/assets.py) | Snapshot, checksums, export and import as an unapproved draft |

### Trace a change

- UI reads `GET /state` and posts actions to `POST /do`. The server restricts Host, Origin and a custom header. This is a local application with no user authentication.
- A job runs in a fresh process, one model per batch. The child reads `jobs/<id>/request.json` and publishes each result independently. The parent collects finished items. Cancellation is cooperative between items. Closing a browser tab does not cancel a job.
- `display_text` stays readable. `spoken_text` applies the pronunciation map once with longer matches first. A changed reading expires its prior review. A new reference or corrected transcript requires revalidation.
- VoiceDesign calls `generate_voice_design`. Base calls `create_voice_clone_prompt` with reference audio and transcript, then `generate_voice_clone` with that context. The runtime applies a binary attention-mask conversion at the RoPE boundary only on the tested Windows gfx1151 stack. Upstream package files remain unchanged.
- An approved version is immutable in the editor. Keep both `workspace.json` and `media/` when moving a workspace. Portable identity packages bundle the original reference, texts, generation settings, dictionary, reviews, samples and a manifest. Import checks paths, revisions and hashes, then requires fresh listening.

### Origins

The independent repository derives from [Studio implementation 56e86e1](https://github.com/AIwork4me/ROCm-Visual-Lab/tree/56e86e14c36b4ab9299132b977a232edd88e98e8). The [original product brief](https://github.com/AIwork4me/ROCm-Visual-Lab/blob/667c2d112b6ac7c64ff431d12d451d4c97fa47cf/VoiceDesignPRD.md) documents the five-step experience. This checkout is self-contained and uses its own workspace and port.
