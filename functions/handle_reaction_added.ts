import { DefineFunction, Schema, SlackFunction } from "deno-slack-sdk/mod.ts";
import ReactionsStore from "../datastores/reactions.ts";

export const HandleReactionAddedFunction = DefineFunction({
  callback_id: "handle_reaction_added",
  title: "Handle Reaction Added",
  source_file: "functions/handle_reaction_added.ts",
  input_parameters: {
    properties: {
      channel_id: { type: Schema.types.string },
      message_ts: { type: Schema.types.string },
      emoji_name: { type: Schema.types.string },
      user_id: { type: Schema.types.string },
    },
    required: ["channel_id", "message_ts", "emoji_name", "user_id"],
  },
  output_parameters: { properties: {}, required: [] },
});

export default SlackFunction(
  HandleReactionAddedFunction,
  async ({ inputs, client }) => {
    const { channel_id, message_ts, emoji_name, user_id } = inputs;
    const id = `${channel_id}_${message_ts}_${emoji_name}_${user_id}`;
    const timestamp = new Date().toISOString();

    const result = await client.apps.datastore.put({
      datastore: ReactionsStore.name,
      item: { id, channel_id, message_ts, emoji_name, user_id, timestamp },
    });

    if (!result.ok) {
      return { error: `Error saving reaction: ${result.error}` };
    }

    return { outputs: {} };
  },
);
