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
    const language = String(req.nextUrl.searchParams.get("language") || "en").trim() || "en";
    const name = String(req.nextUrl.searchParams.get("name") || `${language.toUpperCase()} Subtitles`).slice(0, 150);

    const channel = STUDIO_FIVE_CHANNELS.find((c) => c.slug === channelSlug);
    if (!channel) {
      return NextResponse.json({ detail: `Unknown channel '${channelSlug}'.` }, { status: 404 });
    }
    if (!videoId) {
      return NextResponse.json({ detail: "video_id query parameter is required." }, { status: 400 });
    }

    const srtBytes = await req.arrayBuffer();
    if (srtBytes.byteLength === 0 || srtBytes.byteLength > 2 * 1024 * 1024) {
      return NextResponse.json({ detail: "Caption SRT payload must be between 1 byte and 2 MB." }, { status: 400 });
    }

    const { accessToken } = await mintChannelAccessTokenServer(channel.credential_env_prefix);

    const boundary = `nexus_cap_${Date.now().toString(16)}`;
    const metaJson = JSON.stringify({
      snippet: {
        videoId,
        language,
        name,
        isDraft: false,
      },
    });
    const prefixPart = Buffer.from(
      `--${boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n${metaJson}\r\n--${boundary}\r\nContent-Type: application/x-subrip\r\n\r\n`,
      "utf-8"
    );
    const suffixPart = Buffer.from(`\r\n--${boundary}--\r\n`, "utf-8");
    const multipartBody = Buffer.concat([prefixPart, Buffer.from(srtBytes), suffixPart]);

    const ytRes = await fetch(
      "https://www.googleapis.com/upload/youtube/v3/captions?uploadType=multipart&part=snippet",
      {
        method: "POST",
        headers: {
          Authorization: `Bearer ${accessToken}`,
          "Content-Type": `multipart/related; boundary=${boundary}`,
        },
        body: multipartBody,
        cache: "no-store",
      }
    );
    const resText = await ytRes.text();
    if (!ytRes.ok) {
      return NextResponse.json(
        { detail: `Caption upload failed (${ytRes.status}): ${resText.slice(0, 240)}` },
        { status: 502 }
      );
    }
    return NextResponse.json({ ok: true, video_id: videoId, language, bytes: srtBytes.byteLength });
  } catch (err) {
    return NextResponse.json({ detail: err instanceof Error ? err.message : String(err) }, { status: 400 });
  }
}
