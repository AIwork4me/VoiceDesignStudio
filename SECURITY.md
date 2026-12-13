# Security and responsible use · 安全与隐私

Please [report vulnerabilities privately](https://github.com/AIwork4me/VoiceDesignStudio/security/advisories/new). Include the commit, operating system, triggering action and an example using synthetic text. Remove credentials, personal paths, private scripts and recordings. Use public issues for ordinary, non-sensitive bugs.

- Keep the Studio on loopback and run it under a trusted OS account. It has no authentication. Do not expose it through port forwarding or a public reverse proxy.
- The first package installation and explicit model downloads require network access. Inference uses local weights. No API key is required for the public models.
- Workspaces, logs and archives may contain text, audio, review notes and hardware details. Keep them private. If you change `VDS_HOME` or `VDS_MODELS`, choose a location outside the checkout.
- Import only trusted voice packages. A checksum detects changed bytes but cannot establish the sender's identity or permission. Recheck the reference and its transcript after import.
- Create original voices. Obtain permission for every voice and text you use. Do not impersonate people or mislead listeners. Label synthetic narration clearly when sharing.

安全问题请通过上方链接私下报告。本机工作室没有账户认证，请勿暴露到公网。身份包内含可复用的声音和文案，请确认授权并妥善保管。提交公开问题时请使用虚构示例，删除用户名、路径、日志中的隐私信息和录音。
