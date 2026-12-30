import { NextRequest, NextResponse } from "next/server";
import { checkStudioAdminRequest } from "@/lib/studioAuth";
import {
  STUDIO_FIVE_CHANNELS,
  isAutoPublishEnabledServer,
  mintChannelAccessTokenServer,
} from "@/lib/youtubeChannels";

export const dynamic = "force-dynamic";

interface InitBody {
  target_channel_slug?: string;
  title?: string;
  description?: string;
  tags?: string[];
  category_id?: string;
  made_for_kids?: boolean;
  contains_synthetic_media?: boolean;
  privacy_status?: string;
  scheduled_for?: string | null;
  file_name?: string;
  file_size_bytes?: number;
  content_type?: string;
  human_approved?: boolean;
  licensing_cleared?: boolean;
}

export async function POST(req: NextRequest) {
  try {
    const auth = checkStudioAdminRequest(req);
    if (!auth.authorized) {
      return NextResponse.json({ detail: auth.detail }, { status: auth.status });
    }
    const body = (await req.json()) as InitBody;
    const slug = String(body.target_channel_slug || "").trim();
    const channel = STUDIO_FIVE_CHANNELS.find((c) => c.slug === slug);
    if (!channel) {
      return NextResponse.json({ detail: `Unknown channel slug '${slug}'.` }, { status: 404 });
    }
    if (!body.human_approved) {
      return NextResponse.json(
        { detail: "APPROVAL_ONLY_REQUIRED: Explicit human approval is required before initiating upload." },
        { status: 403 }
      );
    }
    if (!body.licensing_cleared) {
      return NextResponse.json(
        { detail: "LICENSING_REQUIRED: Confirm commercial rights / attribution clearance first." },
        { status: 403 }
      );
    }
    const autoPub = isAutoPublishEnabledServer();
    const reqPrivacy = String(body.privacy_status || "private").toLowerCase();
    if (!autoPub && reqPrivacy !== "private") {
      return NextResponse.json(
        { detail: "PUBLIC_PUBLISHING_DISABLED: Approval-only policy locks uploads to 'private'." },
        { status: 403 }
      );
    }
    const fileSize = Number(body.file_size_bytes || 0);
    if (!Number.isFinite(fileSize) || fileSize <= 0) {
      return NextResponse.json({ detail: "Invalid MP4 file_size_bytes." }, { status: 400 });
    }

    const { accessToken, channelId, channelTitle } = await mintChannelAccessTokenServer(channel.credential_env_prefix);
    if (
      channel.youtube_channel_ref &&
      !channel.youtube_channel_ref.startsWith("UNBOUND_") &&
      channelId &&
      channelId !== channel.youtube_channel_ref
    ) {
      return NextResponse.json(
        { detail: `CHANNEL_ID_MISMATCH: expected ${channel.youtube_channel_ref}, authorized ${channelId}` },
        { status: 403 }
      );
    }

    const effectivePrivacy = autoPub ? reqPrivacy : "private";
    const ytPayload = {
      snippet: {
        title: String(body.title || body.file_name || "Untitled Episode").slice(0, 98),
        description: String(body.description || "").slice(0, 4900),
        tags: (body.tags || []).map((t) => String(t).trim()).filter(Boolean).slice(0, 25),
        categoryId: String(body.category_id || channel.category_id || "22"),
      },
      status: {
        privacyStatus: effectivePrivacy,
        selfDeclaredMadeForKids: Boolean(body.made_for_kids ?? channel.made_for_kids_default),
        containsSyntheticMedia: Boolean(body.contains_synthetic_media ?? true),
        ...(body.scheduled_for && effectivePrivacy === "private" ? { publishAt: body.scheduled_for } : {}),
      },
    };

    const headers: Record<string, string> = {
      Authorization: `Bearer ${accessToken}`,
      "Content-Type": "application/json; charset=UTF-8",
      "X-Upload-Content-Length": String(fileSize),
      "X-Upload-Content-Type": String(body.content_type || "video/mp4"),
    };
    const origin = req.headers.get("origin");
    if (origin) {
      headers.Origin = origin;
    }

    const ytRes = await fetch(
      "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
      {
        method: "POST",
        headers,
        body: JSON.stringify(ytPayload),
        cache: "no-store",
      }
    );
    if (!ytRes.ok) {
      const errTxt = await ytRes.text();
      return NextResponse.json(
        { detail: `YouTube resumable init error (${ytRes.status}): ${errTxt.slice(0, 260)}` },
        { status: 502 }
      );
    }
    const sessionUri = ytRes.headers.get("location") || "";
    if (!sessionUri) {
      return NextResponse.json({ detail: "YouTube did not return a resumable Location URI." }, { status: 502 });
    }

    return NextResponse.json({
      session_uri: sessionUri,
      verified_channel_id: channelId,
      verified_channel_title: channelTitle || channel.name,
      privacy_status: effectivePrivacy,
    });
  } catch (err) {
    return NextResponse.json({ detail: err instanceof Error ? err.message : String(err) }, { status: 400 });
  }
}
