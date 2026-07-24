import os
import logging
from collections import defaultdict
from dotenv import load_dotenv
from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler

load_dotenv()

# ── Logging ───────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("reactionhub")

app = App(token=os.environ["SLACK_BOT_TOKEN"])

# ── In-memory stores ──────────────────────────────────────────────────────────

reactions_store: dict[str, dict] = {}

# { viewer_id: { "channel": ALL|channel_id, "reactor": ALL|user_id, "message": ALL|"chid:ts" } }
user_filters: dict[str, dict] = {}

channel_name_cache: dict[str, str] = {}   # channel_id → "#general"
user_name_cache: dict[str, str] = {}      # user_id    → "John Doe"
message_cache: dict[str, str] = {}        # "chid:ts"  → "Hey team…"

ALL = "ALL"
MSG_PREVIEW_LEN = 60


# ── Name / content resolution ─────────────────────────────────────────────────

def resolve_channel(client, channel_id: str) -> str:
    if channel_id in channel_name_cache:
        return channel_name_cache[channel_id]
    try:
        resp = client.conversations_info(channel=channel_id)
        if not resp["ok"]:
            raise Exception(resp.get("error", "unknown error"))
        name = "#" + resp["channel"]["name"]
        channel_name_cache[channel_id] = name
        logger.info(f"Resolved channel {channel_id} → {name}")
    except Exception as e:
        logger.error(f"[!] resolve_channel FAILED for {channel_id}: {e} — check scope 'channels:read'")
        channel_name_cache[channel_id] = f"#{channel_id}"
    return channel_name_cache[channel_id]


def resolve_user(client, user_id: str) -> str:
    if user_id in user_name_cache:
        return user_name_cache[user_id]
    try:
        resp = client.users_info(user=user_id)
        if not resp["ok"]:
            raise Exception(resp.get("error", "unknown error"))
        profile = resp["user"]["profile"]
        name = profile.get("display_name") or profile.get("real_name") or user_id
        user_name_cache[user_id] = name
        logger.info(f"Resolved user {user_id} → {name}")
    except Exception as e:
        logger.error(f"[!] resolve_user FAILED for {user_id}: {e} — check scope 'users:read'")
        user_name_cache[user_id] = user_id
    return user_name_cache[user_id]


def resolve_message(client, channel_id: str, message_ts: str) -> str:
    key = f"{channel_id}:{message_ts}"
    if key in message_cache:
        return message_cache[key]
    try:
        resp = client.conversations_history(
            channel=channel_id,
            latest=message_ts,
            limit=1,
            inclusive=True,
        )
        if not resp["ok"]:
            raise Exception(resp.get("error", "unknown error"))
        messages = resp.get("messages", [])
        if messages:
            text = messages[0].get("text", "").strip().replace("\n", " ")
            preview = text[:MSG_PREVIEW_LEN] + ("…" if len(text) > MSG_PREVIEW_LEN else "")
        else:
            preview = f"[ts: {message_ts}]"
        message_cache[key] = preview or f"[ts: {message_ts}]"
        logger.info(f"Resolved message {key} → \"{message_cache[key]}\"")
    except Exception as e:
        logger.error(f"[!] resolve_message FAILED for {key}: {e} — check scope 'channels:history'")
        message_cache[key] = f"[ts: {message_ts}]"
    return message_cache[key]


def warm_caches(client):
    """Resolve names for every entry currently in the store that isn't cached yet."""
    missing_channels = {r["channel_id"] for r in reactions_store.values()} - channel_name_cache.keys()
    missing_users = {r["user_id"] for r in reactions_store.values()} - user_name_cache.keys()
    missing_messages = {
        f"{r['channel_id']}:{r['message_ts']}" for r in reactions_store.values()
    } - message_cache.keys()

    for cid in missing_channels:
        resolve_channel(client, cid)
    for uid in missing_users:
        resolve_user(client, uid)
    for key in missing_messages:
        cid, ts = key.split(":", 1)
        resolve_message(client, cid, ts)


# ── Filter helpers ────────────────────────────────────────────────────────────

def get_filter(user_id: str) -> dict:
    return user_filters.setdefault(
        user_id, {"channel": ALL, "reactor": ALL, "message": ALL}
    )


def filtered_reactions(viewer_id: str) -> list[dict]:
    f = get_filter(viewer_id)
    result = list(reactions_store.values())
    if f["channel"] != ALL:
        result = [r for r in result if r["channel_id"] == f["channel"]]
    if f["reactor"] != ALL:
        result = [r for r in result if r["user_id"] == f["reactor"]]
    if f["message"] != ALL:
        ch, ts = f["message"].split(":", 1)
        result = [r for r in result if r["channel_id"] == ch and r["message_ts"] == ts]
    return result


def visible_message_keys(viewer_id: str) -> list[str]:
    """Keys visible under active channel+reactor filters (ignoring message filter)."""
    f = get_filter(viewer_id)
    result = list(reactions_store.values())
    if f["channel"] != ALL:
        result = [r for r in result if r["channel_id"] == f["channel"]]
    if f["reactor"] != ALL:
        result = [r for r in result if r["user_id"] == f["reactor"]]
    seen: dict[str, str] = {}
    for r in result:
        key = f"{r['channel_id']}:{r['message_ts']}"
        seen[key] = r["message_ts"]
    return sorted(seen.keys(), key=lambda k: seen[k], reverse=True)


# ── Block Kit builder ─────────────────────────────────────────────────────────

def build_home_blocks(viewer_id: str) -> list:
    f = get_filter(viewer_id)
    reactions = filtered_reactions(viewer_id)

    blocks: list = [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": ":star: ReactionHub", "emoji": True},
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": "Invite the bot to a channel with `/invite @ReactionHub` and reactions will appear here.",
            },
            "accessory": {
                "type": "button",
                "text": {"type": "plain_text", "text": ":arrows_counterclockwise: Refresh", "emoji": True},
                "action_id": "refresh_home",
                "style": "primary",
            },
        },
        {"type": "divider"},
    ]

    # ── Filter bar ────────────────────────────────────────────────────────────
    if reactions_store:
        channel_ids = sorted({r["channel_id"] for r in reactions_store.values()})
        reactor_ids = sorted({r["user_id"] for r in reactions_store.values()})
        msg_keys = visible_message_keys(viewer_id)

        channel_options = [
            {"text": {"type": "plain_text", "text": "All channels"}, "value": ALL}
        ] + [
            {
                "text": {"type": "plain_text", "text": channel_name_cache.get(cid, f"#{cid}")},
                "value": cid,
            }
            for cid in channel_ids
        ]

        reactor_options = [
            {"text": {"type": "plain_text", "text": "All users"}, "value": ALL}
        ] + [
            {
                "text": {"type": "plain_text", "text": user_name_cache.get(uid, uid)},
                "value": uid,
            }
            for uid in reactor_ids
        ]

        message_options = [
            {"text": {"type": "plain_text", "text": "All messages"}, "value": ALL}
        ] + [
            {
                "text": {
                    "type": "plain_text",
                    "text": message_cache.get(k, k)[:75],
                },
                "value": k,
            }
            for k in msg_keys
        ]

        current_channel = next(
            (o for o in channel_options if o["value"] == f["channel"]),
            channel_options[0],
        )
        current_reactor = next(
            (o for o in reactor_options if o["value"] == f["reactor"]),
            reactor_options[0],
        )
        current_message = next(
            (o for o in message_options if o["value"] == f["message"]),
            message_options[0],
        )

        blocks.append({
            "type": "actions",
            "block_id": "filter_bar",
            "elements": [
                {
                    "type": "static_select",
                    "action_id": "filter_channel",
                    "placeholder": {"type": "plain_text", "text": "Filter by channel"},
                    "options": channel_options,
                    "initial_option": current_channel,
                },
                {
                    "type": "static_select",
                    "action_id": "filter_reactor",
                    "placeholder": {"type": "plain_text", "text": "Filter by user"},
                    "options": reactor_options,
                    "initial_option": current_reactor,
                },
                {
                    "type": "static_select",
                    "action_id": "filter_message",
                    "placeholder": {"type": "plain_text", "text": "Filter by message"},
                    "options": message_options,
                    "initial_option": current_message,
                },
            ],
        })
        blocks.append({"type": "divider"})

    # ── Empty state ───────────────────────────────────────────────────────────
    if not reactions:
        msg = (
            ":desert: *No reactions tracked yet.*\n"
            "Make sure to `/invite @ReactionHub` to a channel, then react to any message."
            if not reactions_store
            else ":mag: *No reactions match the current filters.*"
        )
        blocks.append({"type": "section", "text": {"type": "mrkdwn", "text": msg}})
        return blocks

    # ── Single message detail view ────────────────────────────────────────────
    if f["message"] != ALL:
        ch_id, ts = f["message"].split(":", 1)
        ch_label = channel_name_cache.get(ch_id, f"#{ch_id}")
        msg_preview = message_cache.get(f["message"], f"[ts: {ts}]")

        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*{ch_label}*  ·  `{ts}`\n\n> {msg_preview}",
            },
            "accessory": {
                "type": "button",
                "text": {"type": "plain_text", "text": "Open message"},
                "url": f"https://slack.com/archives/{ch_id}/p{ts.replace('.', '')}",
                "action_id": f"view_msg_{ts}",
            },
        })
        blocks.append({"type": "divider"})

        emoji_groups: dict[str, list[str]] = defaultdict(list)
        for r in reactions:
            emoji_groups[r["emoji_name"]].append(r["user_id"])

        for emoji, users in sorted(emoji_groups.items()):
            names = "  ".join(user_name_cache.get(u, f"<@{u}>") for u in users)
            blocks.append({
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f":{emoji}:  *{len(users)}*\n{names}",
                },
            })

    # ── Grouped view: channel → message → emoji ───────────────────────────────
    else:
        grouped: dict[str, dict[str, dict[str, list[str]]]] = defaultdict(
            lambda: defaultdict(lambda: defaultdict(list))
        )
        for r in reactions:
            grouped[r["channel_id"]][r["message_ts"]][r["emoji_name"]].append(r["user_id"])

        for channel_id in sorted(grouped):
            ch_label = channel_name_cache.get(channel_id, f"#{channel_id}")
            blocks.append({
                "type": "section",
                "text": {"type": "mrkdwn", "text": f"*:hash: {ch_label}*"},
            })

            for message_ts in sorted(grouped[channel_id], reverse=True):
                msg_key = f"{channel_id}:{message_ts}"
                msg_preview = message_cache.get(msg_key, f"[ts: {message_ts}]")
                emojis = grouped[channel_id][message_ts]

                lines = []
                for emoji, users in emojis.items():
                    names = "  ".join(user_name_cache.get(u, f"<@{u}>") for u in users)
                    lines.append(f":{emoji}: ×{len(users)}  —  {names}")

                blocks.append({
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": f"> {msg_preview}\n" + "\n".join(lines),
                    },
                    "accessory": {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "View"},
                        "url": f"https://slack.com/archives/{channel_id}/p{message_ts.replace('.', '')}",
                        "action_id": f"view_msg_{message_ts}",
                    },
                })

            blocks.append({"type": "divider"})

    total = len(reactions_store)
    shown = len(reactions)
    blocks.append({
        "type": "context",
        "elements": [{
            "type": "mrkdwn",
            "text": f":bar_chart: Showing *{shown}* of *{total}* total reaction{'s' if total != 1 else ''}.",
        }],
    })
    return blocks


def publish_home(client, user_id: str):
    try:
        client.views_publish(
            user_id=user_id,
            view={"type": "home", "blocks": build_home_blocks(user_id)},
        )
        logger.info(f"Home published for user {user_id}")
    except Exception as e:
        logger.error(f"Failed to publish home for {user_id}: {e}")


# ── Event listeners ───────────────────────────────────────────────────────────

@app.event("reaction_added")
def handle_reaction_added(event, client):
    item = event.get("item", {})
    channel_id = item.get("channel", "")
    message_ts = item.get("ts", "")
    emoji_name = event.get("reaction", "")
    user_id = event.get("user", "")

    resolve_channel(client, channel_id)
    resolve_user(client, user_id)
    resolve_message(client, channel_id, message_ts)

    entry_id = f"{channel_id}:{message_ts}:{emoji_name}:{user_id}"
    reactions_store[entry_id] = {
        "id": entry_id,
        "channel_id": channel_id,
        "message_ts": message_ts,
        "emoji_name": emoji_name,
        "user_id": user_id,
    }
    logger.info(
        f"[+] reaction_added  emoji=:{emoji_name}:  "
        f"user={user_name_cache.get(user_id, user_id)}  "
        f"channel={channel_name_cache.get(channel_id, channel_id)}  "
        f"msg=\"{message_cache.get(f'{channel_id}:{message_ts}', message_ts)[:40]}\"  "
        f"|  store={len(reactions_store)} entries"
    )


@app.event("reaction_removed")
def handle_reaction_removed(event):
    item = event.get("item", {})
    channel_id = item.get("channel", "")
    message_ts = item.get("ts", "")
    emoji_name = event.get("reaction", "")
    user_id = event.get("user", "")

    entry_id = f"{channel_id}:{message_ts}:{emoji_name}:{user_id}"
    removed = reactions_store.pop(entry_id, None)
    if removed:
        logger.info(
            f"[-] reaction_removed  emoji=:{emoji_name}:  "
            f"user={user_name_cache.get(user_id, user_id)}  "
            f"channel={channel_name_cache.get(channel_id, channel_id)}"
        )
    else:
        logger.warning(f"[?] reaction_removed — entry not found: {entry_id}")


@app.event("app_home_opened")
def handle_app_home_opened(event, client):
    if event.get("tab") != "home":
        return
    user_id = event.get("user", "")
    logger.info(f"[~] app_home_opened  user={user_id}")
    warm_caches(client)
    publish_home(client, user_id)


# ── Actions ───────────────────────────────────────────────────────────────────

@app.action("refresh_home")
def handle_refresh_home(ack, body, client):
    ack()
    user_id = body["user"]["id"]
    logger.info(f"[~] refresh_home  user={user_id}")
    warm_caches(client)
    publish_home(client, user_id)


@app.action("filter_channel")
def handle_filter_channel(ack, action, body, client):
    ack()
    user_id = body["user"]["id"]
    selected = action["selected_option"]["value"]
    f = get_filter(user_id)
    f["channel"] = selected
    f["message"] = ALL  # reset message filter when channel changes
    logger.info(f"[~] filter_channel  user={user_id}  value={channel_name_cache.get(selected, selected)}")
    publish_home(client, user_id)


@app.action("filter_reactor")
def handle_filter_reactor(ack, action, body, client):
    ack()
    user_id = body["user"]["id"]
    selected = action["selected_option"]["value"]
    get_filter(user_id)["reactor"] = selected
    logger.info(f"[~] filter_reactor  user={user_id}  value={user_name_cache.get(selected, selected)}")
    publish_home(client, user_id)


@app.action("filter_message")
def handle_filter_message(ack, action, body, client):
    ack()
    user_id = body["user"]["id"]
    selected = action["selected_option"]["value"]
    get_filter(user_id)["message"] = selected
    label = message_cache.get(selected, selected)[:40] if selected != ALL else "All messages"
    logger.info(f"[~] filter_message  user={user_id}  value=\"{label}\"")
    publish_home(client, user_id)


@app.action({"action_id": {"startswith": "view_msg_"}})
def handle_view_msg(ack):
    ack()


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    logger.info("Starting ReactionHub...")
    handler = SocketModeHandler(app, os.environ["SLACK_APP_TOKEN"])
    logger.info("⚡ ReactionHub is running! (Ctrl+C to stop)")
    handler.start()
