import { Trigger } from "deno-slack-sdk/mod.ts";
import { TriggerTypes } from "deno-slack-api/mod.ts";
import { RenderAppHomeFunction } from "../functions/render_app_home.ts";

const appHomeOpenedTrigger: Trigger<
  typeof RenderAppHomeFunction.definition
> = {
  type: TriggerTypes.Event,
  name: "App Home Opened Trigger",
  description: "Fires when a user opens the App Home tab",
  workflow: "#/functions/render_app_home",
  event: {
    event_type: "slack#/events/app_home_opened",
  },
  inputs: {
    user_id: { value: "{{data.user_id}}" },
  },
};

export default appHomeOpenedTrigger;
