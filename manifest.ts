import { Manifest } from "deno-slack-sdk/mod.ts";
import ReactionsStore from "./datastores/reactions.ts";
import { HandleReactionAddedFunction } from "./functions/handle_reaction_added.ts";
import { HandleReactionRemovedFunction } from "./functions/handle_reaction_removed.ts";
import { RenderAppHomeFunction } from "./functions/render_app_home.ts";

export default Manifest({
  name: "ReactionHub",
  description:
    "Track emoji reactions across your workspace and visualize them in App Home",
  icon: "assets/icon.png",
  functions: [
    HandleReactionAddedFunction,
    HandleReactionRemovedFunction,
    RenderAppHomeFunction,
  ],
  datastores: [ReactionsStore],
  botScopes: [
    "reactions:read",
    "channels:history",
    "groups:history",
    "datastore:read",
    "datastore:write",
  ],
  features: {
    appHome: {
      homeTabEnabled: true,
      messagesTabEnabled: false,
      messagesTabReadOnlyEnabled: false,
    },
  },
});
