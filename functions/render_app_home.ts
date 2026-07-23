import { DefineFunction, Schema, SlackFunction } from "deno-slack-sdk/mod.ts";
import ReactionsStore from "../datastores/reactions.ts";

export const RenderAppHomeFunction = DefineFunction({
  callback_id: "render_app_home",
  title: "Render App Home",
  source_file: "functions/render_app_home.ts",
  input_parameters: {
    properties: {
      user_id: { type: Schema.types.string },
    },
    required: ["user_id"],
  },
  output_parameters: { properties: {}, required: [] },
});

type ReactionItem = {
  id: string;
  channel_id: string;
  message_ts: string;
  emoji_name: string;
  user_id: string;
  timestamp: string;
};

type GroupedKey = string;
type GroupedReaction = {
  channel_id: string;
  message_ts: string;
  emoji_name: string;
  users: string[];
};

export default SlackFunction(
  RenderAppHomeFunction,
  async ({ inputs, client }) => {
    const { user_id } = inputs;

    // Fetch all reactions from the datastore
    const queryResult = await client.apps.datastore.query({
      datastore: ReactionsStore.name,
    });

    if (!queryResult.ok) {
      await client.views.publish({
        user_id,
        view: {
          type: "home",
          blocks: [
            {
              type: "section",
              text: {
                type: "mrkdwn",
                text: ":warning: Could not load reactions. Please try again.",
              },
            },
          ],
        },
      });
      return { outputs: {} };
    }

    const items: ReactionItem[] = queryResult.items ?? [];
    const blocks = buildHomeBlocks(items);

    await client.views.publish({ user_id, view: { type: "home", blocks } });

    return { outputs: {} };
  },
);

function buildHomeBlocks(items: ReactionItem[]) {
  const blocks: Record<string, unknown>[] = [
    {
      type: "header",
      text: {
        type: "plain_text",
        text: ":star: ReactionHub",
        emoji: true,
      },
    },
    {
      type: "section",
      text: {
        type: "mrkdwn",
        text:
          "Track every emoji reaction across your workspace. React to any message in a public channel and it will appear here.",
      },
    },
    { type: "divider" },
  ];

  if (items.length === 0) {
    blocks.push({
      type: "section",
      text: {
        type: "mrkdwn",
        text:
          ":desert: *No reactions tracked yet.*\nGo ahead and react to any message in a channel — it will show up here!",
      },
    });
    return blocks;
  }

  // Group by channel + message_ts + emoji_name
  const grouped = new Map<GroupedKey, GroupedReaction>();

  for (const item of items) {
    const key: GroupedKey =
      `${item.channel_id}__${item.message_ts}__${item.emoji_name}`;
    if (!grouped.has(key)) {
      grouped.set(key, {
        channel_id: item.channel_id,
        message_ts: item.message_ts,
        emoji_name: item.emoji_name,
        users: [],
      });
    }
    grouped.get(key)!.users.push(item.user_id);
  }

  // Group entries further by channel for section headers
  const byChannel = new Map<string, GroupedReaction[]>();
  for (const reaction of grouped.values()) {
    if (!byChannel.has(reaction.channel_id)) {
      byChannel.set(reaction.channel_id, []);
    }
    byChannel.get(reaction.channel_id)!.push(reaction);
  }

  // Sort channels for deterministic output
  const sortedChannels = [...byChannel.keys()].sort();

  for (const channelId of sortedChannels) {
    const reactions = byChannel.get(channelId)!;

    // Channel section header
    blocks.push({
      type: "section",
      text: {
        type: "mrkdwn",
        text: `*:hash: <#${channelId}>*`,
      },
    });

    // Sort by message_ts descending (newest first)
    reactions.sort((a, b) => b.message_ts.localeCompare(a.message_ts));

    // Group by message_ts to collapse multiple emojis per message
    const byMessage = new Map<string, GroupedReaction[]>();
    for (const r of reactions) {
      if (!byMessage.has(r.message_ts)) byMessage.set(r.message_ts, []);
      byMessage.get(r.message_ts)!.push(r);
    }

    for (const [ts, msgReactions] of byMessage.entries()) {
      // Format timestamp as human-readable date
      const date = tsToDate(ts);

      // Build per-emoji summary lines
      const emojiLines = msgReactions.map((r) => {
        const userList = r.users.map((u) => `<@${u}>`).join(", ");
        return `:${r.emoji_name}: ×${r.users.length}  —  ${userList}`;
      });

      blocks.push({
        type: "section",
        text: {
          type: "mrkdwn",
          text: `*Message* \`${ts}\`  _(${date})_\n${emojiLines.join("\n")}`,
        },
        accessory: {
          type: "button",
          text: { type: "plain_text", text: "View message", emoji: false },
          url: `https://slack.com/archives/${channelId}/p${ts.replace(".", "")}`,
          action_id: `view_msg_${ts}`,
        },
      });
    }

    blocks.push({ type: "divider" });
  }

  // Footer with total count
  const totalReactions = items.length;
  const totalEmojis = grouped.size;
  blocks.push({
    type: "context",
    elements: [
      {
        type: "mrkdwn",
        text:
          `:bar_chart: *${totalReactions}* reaction${totalReactions !== 1 ? "s" : ""} tracked across *${totalEmojis}* unique emoji+message combination${totalEmojis !== 1 ? "s" : ""}.`,
      },
    ],
  });

  return blocks;
}

function tsToDate(ts: string): string {
  const ms = parseFloat(ts) * 1000;
  if (isNaN(ms)) return ts;
  const d = new Date(ms);
  return d.toLocaleString("en-US", {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}
