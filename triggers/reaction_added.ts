import { Trigger } from "deno-slack-sdk/mod.ts";
import { TriggerTypes } from "deno-slack-api/mod.ts";
import { HandleReactionAddedFunction } from "../functions/handle_reaction_added.ts";

const reactionAddedTrigger: Trigger<
  typeof HandleReactionAddedFunction.definition
> = {
  type: TriggerTypes.Event,
  name: "Reaction Added Trigger",
  description: "Fires when a user adds a reaction to a message",
  workflow: "#/functions/handle_reaction_added",
  event: {
    event_type: "slack#/events/reaction_added",
    channel_ids: [],        // empty = all channels the bot is in
    all_resources: true,    // listen across all accessible channels
  },
  inputs: {
    channel_id: { value: "{{data.channel_id}}" },
    message_ts: { value: "{{data.message_ts}}" },
    emoji_name: { value: "{{data.reaction}}" },
    user_id: { value: "{{data.user_id}}" },
  },
};

export default reactionAddedTrigger;
