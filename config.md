# Blog LinkedIn Agent — Config

Fill this in during onboarding. The agent writes to this file automatically.
See `example-config.md` for a completed example.

---

## Your Blog

```
BLOG_URL: [Your blog URL, e.g. https://yourblog.com]
BLOG_FEED_URL: [RSS feed URL, e.g. https://yourblog.com/feed.xml]
BLOG_SEARCH_URL: [search.json URL if available — leave blank if not]
BLOG_SITE_NAME: [short slug, e.g. myblog — used in state file names]
BLOG_STRIP_PATTERN: [optional regex to strip site boilerplate — leave blank if none]
```

---

## Your LinkedIn

```
LINKEDIN_PROFILE: [Your LinkedIn profile URL or name]
```

---

## Your Voice on LinkedIn

```
LINKEDIN_VOICE: [Describe how you naturally write on LinkedIn.
LinkedIn is more personal and narrative than X. Are you reflective?
Practical? Do you share stories or data? Short punchy lines or longer
paragraphs? Write like you're describing yourself to a ghostwriter.]
```

---

## Your Topics

```
CORE_TOPICS:
  - [Topic 1]
  - [Topic 2]
  - [Topic 3]
```

---

## What to Avoid

```
AVOID:
  - [Format, topic, or tone you never want in a post]
  - [Another thing to avoid]
```

---

## Link Strategy

```
LINK_STRATEGY: [in post | first comment]
```

`in post` — link appears in the post body (simpler, small reach penalty from LinkedIn's algorithm)
`first comment` — agent reminds you to add the link as the first comment after posting (more reach)

---

## Delivery

```
DELIVERY_METHOD: [telegram | terminal]
TELEGRAM_CHAT_ID: [Your Telegram chat ID — required if DELIVERY_METHOD is telegram]
```
