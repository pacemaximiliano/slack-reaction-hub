import { DefineDatastore, Schema } from "deno-slack-sdk/mod.ts";

const ReactionsStore = DefineDatastore({
  name: "reactions_store",
  primary_key: "id",
  attributes: {
    id: { type: Schema.types.string },
    channel_id: { type: Schema.types.string },
    message_ts: { type: Schema.types.string },
    emoji_name: { type: Schema.types.string },
    user_id: { type: Schema.types.string },
    timestamp: { type: Schema.types.string },
  },
});

export default ReactionsStore;
