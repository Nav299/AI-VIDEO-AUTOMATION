import { NextRequest, NextResponse } from "next/server";
import { checkStudioAdminRequest } from "@/lib/studioAuth";
import { STUDIO_FIVE_CHANNELS, mintChannelAccessTokenServer } from "@/lib/youtubeChannels";

export const dynamic = "force-dynamic";

export async function POST(req: NextRequest) {
  try {
    const auth = checkStudioAdminRequest(req);
    if (!auth.authorized) {
      return NextResponse.json({ detail: auth.detail }, { status: auth.status });
    }
    const channelSlug = String(req.nextUrl.searchParams.get("channel_slug") || "").trim();
    const videoId = String(req.nextUrl.searchParams.get("video_id") || "").trim();
    const channel = STUDIO_FIVE_CHANNELS.find((c) => c.slug === channelSlug);
    if (!channel) {
      return NextResponse.json({ detail: `Unknown channel '${channelSlug}'.` }, { status: 404 });
    }
    if (!videoId) {
      return NextResponse.json({ detail: "video_id query parameter is required." }, { status: 400 });
    }

    const buf = await req.arrayBuffer();
    if (buf.byteLength === 0 || buf.byteLength > 2 * 1024 * 1024) {
      return NextResponse.json({ detail: "Thumbnail must be between 1 byte and 2 MB." }, { status: 400 });
    }

    const { accessToken } = await mintChannelAccessTokenServer(channel.credential_env_prefix);
    const ctype = req.headers.get("content-type") || "image/jpeg";

    const ytRes = await fetch(
      `https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId=${encodeURIComponent(videoId)}&uploadType=media`,
      {
        method: "POST",
        headers: {
          Authorization: `Bearer ${accessToken}`,
          "Content-Type": ctype,
        },
        body: buf,
        cache: "no-store",
      }
    );
    const resText = await ytRes.text();
    if (!ytRes.ok) {
      return NextResponse.json({ detail: `Thumbnail upload failed (${ytRes.status}): ${resText.slice(0, 220)}` }, { status: 502 });
    }
    return NextResponse.json({ ok: true, video_id: videoId, bytes: buf.byteLength });
  } catch (err) {
    return NextResponse.json({ detail: err instanceof Error ? err.message : String(err) }, { status: 400 });
  }
}
