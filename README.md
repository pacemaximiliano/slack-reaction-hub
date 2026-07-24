# :star: ReactionHub

A Slack app that tracks emoji reactions across your workspace and displays a visual summary in the App Home tab.

Built with **Python** and **Slack Bolt**, running locally via Socket Mode — no public URL required.

---

## Features

- Tracks every `reaction_added` and `reaction_removed` event in real time
- Displays a summary in the **App Home** tab grouped by channel and message
- Shows a **preview of the message text** instead of raw timestamps
- Three filters: by **channel**, by **user**, and by **message**
- **Refresh button** to manually reload the view
- Detailed view when filtering by a specific message
- Logging to console for easy troubleshooting

---

## Requirements

- Python 3.10+
- A Slack workspace where you can install apps

---

## Setup

### 1. Create the Slack app

1. Go to [api.slack.com/apps](https://api.slack.com/apps) → **Create New App** → **From scratch**
2. Name it `ReactionHub` and select your workspace

### 2. Enable Socket Mode

**Settings → Socket Mode** → turn it on → generate an **App-Level Token** with scope `connections:write`

Save the token — it starts with `xapp-`

### 3. Subscribe to events

**Features → Event Subscriptions** → turn on → **Subscribe to bot events**, add:

- `reaction_added`
- `reaction_removed`
- `app_home_opened`

### 4. Add bot scopes

**Features → OAuth & Permissions → Bot Token Scopes**, add:

| Scope | Purpose |
|---|---|
| `reactions:read` | Receive reaction events |
| `channels:read` | Resolve channel IDs to names |
| `users:read` | Resolve user IDs to names |
| `channels:history` | Read message text previews |
| `groups:history` | Same for private channels |

### 5. Enable App Home

**Features → App Home** → enable **Home Tab**

### 6. Install the app

**Settings → Install App** → **Install to Workspace** → authorize

Copy the **Bot User OAuth Token** — it starts with `xoxb-`

Also copy the **Signing Secret** from **Settings → Basic Information → App Credentials**

### 7. Configure environment variables

Copy `.env.example` to `.env` and fill in your values:

```bash
cp .env.example .env
```

```env
SLACK_BOT_TOKEN=xoxb-...
SLACK_SIGNING_SECRET=...
SLACK_APP_TOKEN=xapp-...
```

> ⚠️ Never commit `.env` to version control — it's already in `.gitignore`

### 8. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 9. Run the app

```bash
python app.py
```

You should see:

```
⚡ ReactionHub is running! (Ctrl+C to stop)
```

### 10. Invite the bot to a channel

In Slack, go to any channel and run:

```
/invite @ReactionHub
```

The bot must be a member of a channel to receive reaction events from it.

---

## Usage

1. Open the **ReactionHub** app in Slack → **Home** tab
2. React to any message in a channel where the bot is invited
3. Click **Refresh** or reopen the Home tab to see the updated summary
4. Use the dropdowns to filter by channel, user, or specific message

---

## Project structure

```
slack-ReactionHub-app/
├── app.py               # Main application — events, filters, Block Kit rendering
├── requirements.txt     # Python dependencies
├── .env.example         # Environment variable template
└── .gitignore
```

---

## Troubleshooting

The app logs every event and API call to the console. Common issues:

| Log message | Fix |
|---|---|
| `resolve_channel FAILED: missing_scope` | Add `channels:read` scope and reinstall the app |
| `resolve_user FAILED: missing_scope` | Add `users:read` scope and reinstall the app |
| `resolve_message FAILED: missing_scope` | Add `channels:history` scope and reinstall the app |
| No reactions appearing | Run `/invite @ReactionHub` in the target channel |
| Names still showing as IDs | Reinstall the app after adding scopes (yellow banner in api.slack.com) |
