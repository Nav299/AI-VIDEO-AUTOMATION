import { NextRequest, NextResponse } from "next/server";
import { checkStudioAdminRequest } from "@/lib/studioAuth";
import {
  STUDIO_FIVE_CHANNELS,
  isAutoPublishEnabledServer,
  mintChannelAccessTokenServer,
} from "@/lib/youtubeChannels";

export const dynamic = "force-dynamic";

interface MetadataPatchBody {
  channel_slug?: string;
  video_id?: string;
  title?: string;
  description?: string;
  tags?: string[];
  category_id?: string;
  made_for_kids?: boolean;
  contains_synthetic_media?: boolean;
  privacy_status?: string;
}

export async function PATCH(req: NextRequest) {
  try {
    const auth = checkStudioAdminRequest(req);
    if (!auth.authorized) {
      return NextResponse.json({ detail: auth.detail }, { status: auth.status });
    }
    const body = (await req.json()) as MetadataPatchBody;
    const channel = STUDIO_FIVE_CHANNELS.find((c) => c.slug === String(body.channel_slug || "").trim());
    if (!channel) {
      return NextResponse.json({ detail: "Unknown channel_slug." }, { status: 404 });
    }
    const videoId = String(body.video_id || "").trim();
    if (!videoId) {
      return NextResponse.json({ detail: "video_id is required to sync live YouTube metadata." }, { status: 400 });
    }
    const autoPub = isAutoPublishEnabledServer();
    const reqPriv = String(body.privacy_status || "private").toLowerCase();
    if (!autoPub && reqPriv !== "private") {
      return NextResponse.json(
        { detail: "PUBLIC_PUBLISHING_DISABLED: Cannot change privacy out of 'private' without authorization." },
        { status: 403 }
      );
    }

    const { accessToken } = await mintChannelAccessTokenServer(channel.credential_env_prefix);
    const ytRes = await fetch("https://www.googleapis.com/youtube/v3/videos?part=snippet,status", {
      method: "PUT",
      headers: {
        Authorization: `Bearer ${accessToken}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        id: videoId,
        snippet: {
          title: String(body.title || "Untitled").slice(0, 98),
          description: String(body.description || "").slice(0, 4900),
          tags: (body.tags || []).map((t) => String(t).trim()).filter(Boolean).slice(0, 25),
          categoryId: String(body.category_id || channel.category_id || "22"),
        },
        status: {
          privacyStatus: autoPub ? reqPriv : "private",
          selfDeclaredMadeForKids: Boolean(body.made_for_kids ?? channel.made_for_kids_default),
          containsSyntheticMedia: Boolean(body.contains_synthetic_media ?? true),
        },
      }),
      cache: "no-store",
    });
    if (!ytRes.ok) {
      const txt = await ytRes.text();
      return NextResponse.json({ detail: `YouTube videos.update failed (${ytRes.status}): ${txt.slice(0, 240)}` }, { status: 502 });
    }
    return NextResponse.json({ ok: true, video_id: videoId, privacy_status: autoPub ? reqPriv : "private" });
  } catch (err) {
    return NextResponse.json({ detail: err instanceof Error ? err.message : String(err) }, { status: 400 });
  }
}
