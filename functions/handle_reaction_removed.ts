import { DefineFunction, Schema, SlackFunction } from "deno-slack-sdk/mod.ts";
import ReactionsStore from "../datastores/reactions.ts";

export const HandleReactionRemovedFunction = DefineFunction({
  callback_id: "handle_reaction_removed",
  title: "Handle Reaction Removed",
  source_file: "functions/handle_reaction_removed.ts",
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
  HandleReactionRemovedFunction,
  async ({ inputs, client }) => {
    const { channel_id, message_ts, emoji_name, user_id } = inputs;
    const id = `${channel_id}_${message_ts}_${emoji_name}_${user_id}`;

    const result = await client.apps.datastore.delete({
      datastore: ReactionsStore.name,
      id,
    });

    if (!result.ok) {
      return { error: `Error deleting reaction: ${result.error}` };
    }

    return { outputs: {} };
  },
);
