export interface StudioChannelSpec {
  id: string;
  slug: string;
  name: string;
  niche: string;
  tagline: string;
  credential_env_prefix: string;
  category_id: string;
  audience_classification: "general" | "made_for_kids";
  made_for_kids_default: boolean;
  default_language: string;
  primary_color: string;
  youtube_handle: string;
  youtube_channel_ref: string;
  tags: string[];
  playlists: string[];
  oauth_configured: boolean;
  meta_oauth_configured?: boolean;
  facebook_connected?: boolean;
  instagram_connected?: boolean;
  is_active: boolean;
}

interface ChannelSeed {
  id: string;
  slug: string;
  name: string;
  niche: string;
  tagline: string;
  credential_env_prefix: string;
  category_id: string;
  audience_classification: "general" | "made_for_kids";
  made_for_kids_default: boolean;
  default_language: string;
  primary_color: string;
  youtube_handle: string;
  youtube_channel_ref: string;
  tags: string[];
  playlists: string[];
}

export const STUDIO_FIVE_CHANNELS: ChannelSeed[] = [
  {
    id: "24b975b2-4dc6-4e66-b011-2c2ea3236297",
    slug: "knowledgestream_ai",
    name: "KnowledgeStream AI",
    niche: "AI Systems, Local Voice Engineering & Autonomous Production",
    tagline: "Zero-budget open-weight AI engineering and transparent workflows.",
    credential_env_prefix: "YT_KNOWLEDGESTREAM",
    category_id: "28",
    audience_classification: "general",
    made_for_kids_default: false,
    default_language: "en",
    primary_color: "#38BDF8",
    youtube_handle: "@KnowledgeStreamAI",
    youtube_channel_ref: "UCzlPK5nO_Vvk1DKzxHVu0cQ",
    tags: ["ai engineering", "nexus ai studio", "onnx", "open source ai"],
    playlists: [
      "Season 1: Autonomous AI Architecture",
      "Local ONNX Voice & Audio Engineering",
      "Zero-Cost Open-Source GPU Workflows",
    ],
  },
  {
    id: "ec9fa45f-5164-4ec1-8b17-2777a87d5fb8",
    slug: "nexus_cinema",
    name: "NEXUS Cinema",
    niche: "Cinematic Short Films, Animal Fables & Visual Storytelling",
    tagline: "Heartfelt cinema crafted with open-weight visual consistency.",
    credential_env_prefix: "YT_NEXUS_CINEMA",
    category_id: "1",
    audience_classification: "general",
    made_for_kids_default: false,
    default_language: "en",
    primary_color: "#F59E0B",
    youtube_handle: "@NEXUSCinema-i4h",
    youtube_channel_ref: "UCtmzkJd3iYgi3gQ6cPMeZ7g",
    tags: ["nexus cinema", "animated short film", "the little hero", "ai cinema"],
    playlists: [
      "Season 1: Crossroad Letters",
      "60-Second Emotional Short Films",
      "The Little Hero — Animated Series",
    ],
  },
  {
    id: "85c556ec-93b2-49a6-bcf5-78f45d667286",
    slug: "origins_uncovered",
    name: "Origins Uncovered",
    niche: "History, Ancient Inventions & Human Evolution",
    tagline: "Evidence-first documentary stories of how civilization began.",
    credential_env_prefix: "YT_ORIGINS_UNCOVERED",
    category_id: "27",
    audience_classification: "general",
    made_for_kids_default: false,
    default_language: "en",
    primary_color: "#10B981",
    youtube_handle: "@OriginsUncovered-v9l",
    youtube_channel_ref: "UCjJ74zFB1FI_qiTHiswtIdg",
    tags: ["history shorts", "origins uncovered", "ancient inventions", "documentary"],
    playlists: [
      "Season 1: Sparks Before Empires",
      "Human Evolution & Prehistory",
      "Ancient Inventions & Science Milestones",
    ],
  },
  {
    id: "fc9c94e0-ee9e-434b-8795-b33e6c4425b1",
    slug: "wildheart_stories",
    name: "WildHeart Tales",
    niche: "Family-Safe 3D Animated Woodland Adventures",
    tagline: "Gentle animated stories about friendship, kindness, and courage.",
    credential_env_prefix: "YT_WILDHEART",
    category_id: "15",
    audience_classification: "made_for_kids",
    made_for_kids_default: true,
    default_language: "en",
    primary_color: "#34D399",
    youtube_handle: "@WildHeartTales-f2j",
    youtube_channel_ref: "UCE_Y9rFcNG4QaI9elDbJf6Q",
    tags: ["wildheart tales", "bedtime story", "animated animals", "family friendly"],
    playlists: [
      "Season 1: Lanterns of Cedar Hollow",
      "Tiki & Leo Woodland Adventures",
      "Heartwarming Bedtime & Family Tales",
    ],
  },
  {
    id: "d930296a-885f-4c67-94e6-c0ddbab80053",
    slug: "beyond_reality",
    name: "Beyond Reality Studio",
    niche: "Hypothetical Science, Astrophysics & Speculative Scenarios",
    tagline: "Exploring the edge of known physics and imagined worlds.",
    credential_env_prefix: "YT_BEYOND_REALITY",
    category_id: "28",
    audience_classification: "general",
    made_for_kids_default: false,
    default_language: "en",
    primary_color: "#8B5CF6",
    youtube_handle: "@beyondrealitystudio-w5h",
    youtube_channel_ref: "UC283Zw61g5iM-pAtRoeG7Zw",
    tags: ["what if", "hypothetical science", "astrophysics", "beyond reality studio"],
    playlists: [
      "Season 1: What-If Physics Scenarios",
      "Speculative Space Horizons",
      "Hypothetical Earth Experiments",
    ],
  },
];

export function isAutoPublishEnabledServer(): boolean {
  const raw = (process.env.NEXUS_AUTO_PUBLISH_ENABLED || "false").trim().toLowerCase();
  return raw === "1" || raw === "true" || raw === "yes";
}

export function getIsolatedChannelCredentialsServer(prefix: string): {
  clientId: string;
  clientSecret: string;
  refreshToken: string;
} | null {
  const p = prefix.trim().toUpperCase();
  const clientId = (process.env[`${p}_CLIENT_ID`] || "").trim();
  const clientSecret = (process.env[`${p}_CLIENT_SECRET`] || "").trim();
  const refreshToken = (process.env[`${p}_REFRESH_TOKEN`] || "").trim();
  if (!clientId || !clientSecret || !refreshToken) {
    return null;
  }
  return { clientId, clientSecret, refreshToken };
}

export function getIsolatedMetaStatusServer(ytPrefix: string): {
  meta_oauth_configured: boolean;
  facebook_connected: boolean;
  instagram_connected: boolean;
} {
  const metaPrefix = ytPrefix.trim().toUpperCase().replace(/^YT_/, "META_");
  const appId = (process.env[`${metaPrefix}_APP_ID`] || process.env.META_APP_ID || "").trim();
  const appSecret = (process.env[`${metaPrefix}_APP_SECRET`] || process.env.META_APP_SECRET || "").trim();
  const pageToken = (process.env[`${metaPrefix}_PAGE_ACCESS_TOKEN`] || "").trim();
  const pageId = (process.env[`${metaPrefix}_PAGE_ID`] || "").trim();
  const igId = (process.env[`${metaPrefix}_IG_USER_ID`] || "").trim();
  const configured = Boolean(appId && appSecret && pageToken && (pageId || igId));
  return {
    meta_oauth_configured: configured,
    facebook_connected: Boolean(configured && pageId),
    instagram_connected: Boolean(configured && igId),
  };
}

export function getStudioChannelsSafeStatus(): StudioChannelSpec[] {
  return STUDIO_FIVE_CHANNELS.map((ch) => ({
    ...ch,
    oauth_configured: getIsolatedChannelCredentialsServer(ch.credential_env_prefix) !== null,
    ...getIsolatedMetaStatusServer(ch.credential_env_prefix),
    is_active: ch.slug !== "nexus_cinema",
  }));
}

export async function mintChannelAccessTokenServer(prefix: string): Promise<{
  accessToken: string;
  channelId: string;
  channelTitle: string;
}> {
  const creds = getIsolatedChannelCredentialsServer(prefix);
  if (!creds) {
    throw new Error(
      `Channel OAuth env vars (${prefix}_CLIENT_ID, ${prefix}_CLIENT_SECRET, ${prefix}_REFRESH_TOKEN) are not configured on this Vercel deployment.`
    );
  }
  const form = new URLSearchParams({
    client_id: creds.clientId,
    client_secret: creds.clientSecret,
    refresh_token: creds.refreshToken,
    grant_type: "refresh_token",
  });
  const tokRes = await fetch("https://oauth2.googleapis.com/token", {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: form.toString(),
    cache: "no-store",
  });
  const tokJson = (await tokRes.json().catch(() => ({}))) as { access_token?: string; error_description?: string; error?: string };
  if (!tokRes.ok || !tokJson.access_token) {
    throw new Error(
      `Google OAuth token refresh failed (${tokRes.status}): ${tokJson.error_description || tokJson.error || "invalid_grant"}`
    );
  }

  const chRes = await fetch("https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true", {
    headers: { Authorization: `Bearer ${tokJson.access_token}` },
    cache: "no-store",
  });
  const chJson = (await chRes.json().catch(() => ({}))) as {
    items?: Array<{ id?: string; snippet?: { title?: string } }>;
  };
  const first = chJson.items?.[0];
  const channelTitle = String(first?.snippet?.title || "");
  if (channelTitle.toLowerCase().includes("naveen roman")) {
    throw new Error("PERSONAL_CHANNEL_BLOCKED: Refusing personal channel token in multi-channel uploader.");
  }
  return {
    accessToken: tokJson.access_token,
    channelId: String(first?.id || ""),
    channelTitle,
  };
}
