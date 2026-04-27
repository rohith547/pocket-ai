# 🤖 Pocket AI

> **The most powerful free AI assistant on Telegram.**
> Voice · Images · Web search · Reminders · 8 Expert modes · Multi-provider · Open source.

[![Python](https://img.shields.io/badge/Python-3.12-blue?logo=python)](https://python.org)
[![Telegram](https://img.shields.io/badge/Telegram-Bot-2CA5E0?logo=telegram)](https://t.me/BotFather)
[![Groq](https://img.shields.io/badge/Groq-Free%20AI-orange)](https://groq.com)
[![License](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Deploy on Railway](https://railway.app/button.svg)](https://railway.app/template/pocket-ai)

---

## ✨ What it does

Send a message to the bot — text, voice, or image — and get an instant, intelligent reply powered by **Groq (free)**, OpenAI, Anthropic, or Ollama.

| Feature | Description |
|---|---|
| 💬 **Smart chat** | Full conversation memory per user, context-aware replies |
| 🎙️ **Voice in + voice out** | Send a voice note → AI transcribes and replies (optionally speaks back) |
| 📸 **Image understanding** | Send any photo → AI describes, reads text, or analyses it |
| 🔗 **URL summariser** | Paste any link → get a clean summary |
| 🧠 **Permanent memory** | Tell the bot facts about yourself — it remembers forever |
| ⏰ **Reminders** | `/remind 30m Take medicine` → bot messages you on time |
| 🎭 **8 Expert modes** | Doctor · Teacher · Lawyer · Coach · Coder · Chef · Finance · General |
| 📄 **PDF export** | Download your full chat history as a formatted PDF |
| 🌍 **Any language** | Auto-detects and replies in your language |
| 👥 **Group support** | Add to any Telegram group |
| 🔒 **Private** | Each user's memory is completely isolated |

---

## 🚀 Try it free

Message our hosted demo bot → **[@PocketAIBot](https://t.me/PocketAIBot)**

> ⚠️ The demo bot has a shared rate limit (20 msgs/hour). Clone your own for unlimited use.

---

## ⚡ Clone & run your own (10 minutes, $0)

### What you need
| Tool | Where | Cost |
|---|---|---|
| Groq API key | [groq.com](https://groq.com) → sign up | **Free** |
| Telegram Bot token | Message [@BotFather](https://t.me/BotFather) → `/newbot` | **Free** |
| Railway account | [railway.app](https://railway.app) | **Free tier** |

### Setup

```bash
# 1. Clone
git clone https://github.com/rohith547/pocket-ai.git
cd pocket-ai

# 2. Install
pip install -r requirements.txt

# 3. Configure
cp .env.example .env
# Edit .env — paste your TELEGRAM_BOT_TOKEN and GROQ_API_KEY

# 4. Run
python main.py
```

### Deploy to Railway (one click)

[![Deploy on Railway](https://railway.app/button.svg)](https://railway.app/template/pocket-ai)

Add your two env vars in Railway dashboard → deploy → done.

---

## 🧠 AI Providers

Switch provider in `.env` — no code changes needed.

```env
AI_PROVIDER=groq        # Free, fast (default)
AI_PROVIDER=openai      # GPT-4o
AI_PROVIDER=anthropic   # Claude 3.5
AI_PROVIDER=ollama      # Local, 100% private
```

| Provider | Free? | Best for |
|---|---|---|
| **Groq** | ✅ Yes | Speed + free usage |
| **OpenAI** | ❌ Paid | GPT-4o quality |
| **Anthropic** | ❌ Paid | Claude's reasoning |
| **Ollama** | ✅ Yes (local) | Full privacy, offline |

---

## 💬 Commands

| Command | What it does |
|---|---|
| `/start` | Welcome + quick guide |
| `/help` | Full command list |
| `/mode doctor` | Switch to Medical Guide mode |
| `/modes` | List all 8 modes |
| `/memory I am diabetic` | Save a personal fact |
| `/memories` | See what the bot knows about you |
| `/forget` | Clear all your memories |
| `/remind 30m Take medicine` | Set a reminder |
| `/reminders` | See upcoming reminders |
| `/voiceon` | Enable voice replies |
| `/voiceoff` | Disable voice replies |
| `/export` | Download chat history as PDF |
| `/clear` | Clear conversation history |

---

## 🗂️ Project structure

```
pocket-ai/
├── main.py                    # Entry point + reminder scheduler
├── bot/
│   ├── ai/
│   │   └── provider.py        # Multi-provider AI factory
│   ├── memory/
│   │   └── database.py        # SQLite — conversations, settings, reminders
│   ├── handlers/
│   │   ├── commands.py        # All /commands
│   │   ├── message.py         # Text handler
│   │   ├── voice.py           # Voice handler
│   │   └── photo.py           # Image handler
│   ├── features/
│   │   ├── modes.py           # 8 AI expert modes
│   │   ├── voice_reply.py     # gTTS text-to-speech
│   │   ├── url_summary.py     # URL fetch + summarise
│   │   └── export.py          # PDF chat export
│   └── utils/
│       └── rate_limit.py      # Per-user rate limiting
├── requirements.txt
├── .env.example
├── Dockerfile
└── railway.json
```

---

## 🤝 Contributing

PRs welcome! Ideas for new features:
- [ ] Daily briefings (proactive morning message)
- [ ] Document/PDF upload and chat
- [ ] Multi-language voice output
- [ ] Plugin system for custom modes

---

## 📄 License

MIT — free to use, fork, and deploy.

---

*Built by [@rohith547](https://github.com/rohith547) — one of 50+ AI projects built with GitHub Copilot.*
