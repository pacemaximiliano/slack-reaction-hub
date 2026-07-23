import { Trigger } from "deno-slack-sdk/mod.ts";
import { TriggerTypes } from "deno-slack-api/mod.ts";
import { HandleReactionRemovedFunction } from "../functions/handle_reaction_removed.ts";

const reactionRemovedTrigger: Trigger<
  typeof HandleReactionRemovedFunction.definition
> = {
  type: TriggerTypes.Event,
  name: "Reaction Removed Trigger",
  description: "Fires when a user removes a reaction from a message",
  workflow: "#/functions/handle_reaction_removed",
  event: {
    event_type: "slack#/events/reaction_removed",
    channel_ids: [],
    all_resources: true,
  },
  inputs: {
    channel_id: { value: "{{data.channel_id}}" },
    message_ts: { value: "{{data.message_ts}}" },
    emoji_name: { value: "{{data.reaction}}" },
    user_id: { value: "{{data.user_id}}" },
  },
};

export default reactionRemovedTrigger;
