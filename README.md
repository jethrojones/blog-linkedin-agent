# Blog LinkedIn Agent

Turn your existing blog posts into daily LinkedIn content — automatically drafted, never auto-posted.

Every day, the agent picks a rotating post from your blog, writes a LinkedIn post in your voice,
and sends it to you for approval. You review, edit if needed, then post. Nothing goes live
without you saying so.

Built with [OpenClaw](https://openclaw.ai) or [Hermes](https://hermes.sh). Self-installs in under 5 minutes.

---

## What It Does

| System | What It Does |
|--------|-------------|
| 📖 Post Picker | Pulls from your blog's RSS feed or search index; rotates through posts so nothing repeats |
| ✍️ Draft Writer | Writes a LinkedIn post in your voice — hook, short paragraphs, hashtags |
| 👀 Approval Gate | Sends drafts to Telegram (or terminal) for your review before anything is posted |
| 💼 LinkedIn Posting | Posts the approved draft via browser automation when you give the go-ahead |
| 🔗 Link Strategy | Supports posting the link in the body or reminding you to drop it as the first comment |
| 🔄 Rotation State | Tracks which posts have been used; resets automatically when the full archive is cycled |
| 🧠 Learning Loop | Reads memory files before each session — gets sharper as you give feedback |

---

## Why Browser Automation

LinkedIn's API is technically available but effectively closed to independent developers —
app approval requires a partnership review that rarely succeeds for personal use.

This agent uses [Playwright](https://playwright.dev) to drive a real Chromium browser instead.
You log in once manually, the session is saved, and all subsequent posts run against that
saved session without needing credentials in the agent context.

---

## Requirements

- [OpenClaw](https://openclaw.ai) or [Hermes](https://hermes.sh) installed
- Python 3.9+
- A blog with an RSS feed (required) or `search.json` index (preferred)
- A LinkedIn account
- Telegram account (optional, but recommended for draft delivery)

---

## Installation — 2 Ways

### Option A: Send the repo link to your agent (easiest)

Tell your OpenClaw or Hermes agent:

```
Install this skill: https://github.com/YOUR_GITHUB_USERNAME/blog-linkedin-agent
```

The agent will clone the repo, install dependencies, and run onboarding automatically.

### Option B: Manual install

```bash
git clone https://github.com/YOUR_GITHUB_USERNAME/blog-linkedin-agent.git \
  ~/clawd/skills/blog-linkedin-agent

pip install -r ~/clawd/skills/blog-linkedin-agent/requirements.txt
playwright install chromium
```

Then tell your agent:
```
Install blog-linkedin-agent
```

---

## One-Time Auth Setup

Before the agent can post, you need to log in once manually. This is done outside the agent
so your credentials never touch the LLM context.

Run this in your terminal:

```bash
python3 ~/clawd/skills/blog-linkedin-agent/linkedin-post.py auth
```

A real browser window will open. Log in to LinkedIn normally (including any 2FA). Once you
can see your feed, switch back to the terminal and press Enter. The session is saved to
`~/.linkedin-session/state.json`.

You will not need to do this again unless:
- LinkedIn forces a re-login (IP change, long inactivity, security check)
- You switch LinkedIn accounts

To check if your session is still valid at any time:

```bash
python3 ~/clawd/skills/blog-linkedin-agent/linkedin-post.py check
```

---

## Onboarding

First time you run the skill, the agent asks 10 quick questions:

1. Your blog URL
2. Your RSS feed URL
3. Your search.json URL (optional — falls back to RSS)
4. A short slug for your site name (used in file names)
5. Your LinkedIn profile URL
6. How you naturally write on LinkedIn (voice description)
7. Your 3–5 core topics
8. What to avoid (formats, tones, topics you hate)
9. Link strategy: in post, or in first comment
10. Draft delivery method + any site boilerplate to strip

Takes about 3 minutes. Answers get saved to `config.md`. You never do this again.

---

## How to Use It

After setup, just talk to it:

```
Generate today's LinkedIn draft
```
```
Preview what post would be picked next
```
```
Post the approved draft
```
```
Update my voice description
```

Or let the cron job run it automatically on weekday mornings. See **Cron Setup** below.

---

## Cron Setup (Automated Daily Drafts)

A cron template is included in `jobs.json`. Edit two things:

1. Replace `YOUR_TELEGRAM_ID` with your actual Telegram chat ID
2. Set the `BLOG_*` env var values in the message to your real URLs

Then import:

```bash
openclaw jobs import ~/clawd/skills/blog-linkedin-agent/jobs.json
```

The default schedule runs at 7:00 AM PT on weekdays (`0 7 * * 1-5`).
Edit `"expr"` in `jobs.json` to change the time or days.

---

## The Link-in-Comment Strategy

LinkedIn's algorithm gives less reach to posts that contain external links in the body.
If you want maximum reach, set `LINK_STRATEGY: first comment` in `config.md`.

When this is set, the agent drafts the post without a link. After you approve and it posts,
the agent will remind you to add the blog URL as the first comment on your own post.
That comment gets the link in front of engaged readers without the feed-level penalty.

If you'd rather keep it simple and just include the link, use `LINK_STRATEGY: in post`.
The reach difference is real but modest — it matters more at scale.

---

## How the Draft Format Works

LinkedIn posts follow a specific structure that the agent enforces:

```
[Hook line — shows before "see more", under 150 chars, no "I" opener]

[Short paragraph — 1-3 lines]

[Short paragraph — 1-3 lines]

[Short paragraph — 1-3 lines]

[Closing line — question, reframe, or one-line takeaway]

[Blog URL — if LINK_STRATEGY is "in post"]

#hashtag1 #hashtag2 #hashtag3
```

Total length: 800–1500 characters. The agent counts before it sends — you will never
receive a draft that exceeds the target range.

---

## The Source Picker (`blog-source.py`)

The included Python script handles post selection:

- Tries `search.json` first (richer content), falls back to RSS
- Skips stub posts (under 280 chars of content)
- Tracks used posts in a local state file; resets when the archive is fully cycled
- Favors the 80 most recent posts while still picking unpredictably

Configure via environment variables:

| Variable | Description |
|----------|-------------|
| `BLOG_FEED_URL` | RSS feed URL |
| `BLOG_SEARCH_URL` | search.json URL (optional) |
| `BLOG_SITE_NAME` | short site slug (used in state file name) |
| `BLOG_STRIP_PATTERN` | regex to strip boilerplate from post bodies |
| `STATE_FILE` | override the full state file path |

---

## The Posting Script (`linkedin-post.py`)

```bash
# One-time login (opens headed browser)
python3 linkedin-post.py auth

# Check session status
python3 linkedin-post.py check

# Post text (passed directly)
python3 linkedin-post.py post "Your post text here"

# Post text (from stdin — useful for multiline posts)
python3 linkedin-post.py post --stdin < post.txt

# Post and save a screenshot for verification
python3 linkedin-post.py post --screenshot "Your post text here"
```

Screenshots on error are saved automatically to `~/.linkedin-session/screenshots/`.

---

## File Structure

```
blog-linkedin-agent/
├── SKILL.md              agent instructions
├── blog-source.py        post picker script
├── linkedin-post.py      LinkedIn browser automation script
├── requirements.txt      Python dependencies (playwright)
├── jobs.json             cron job template
├── config.md             your config (filled during onboarding)
├── example-config.md     reference example
├── README.md
└── memory/               agent feedback and learning log
```
