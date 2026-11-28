import { NextRequest, NextResponse } from "next/server";
import type {
  ConfirmationRequestBody,
  ConfirmationResponseBody,
} from "@/lib/types";

export async function POST(req: NextRequest) {
  try {
    const body: ConfirmationRequestBody = await req.json();

    if (
      typeof body.confirmation_id !== "string" ||
      typeof body.approved !== "boolean"
    ) {
      return NextResponse.json({ error: "Invalid confirmation request" }, { status: 400 });
    }

    const apiRes = await fetch(`${process.env.FASTAPI_URL}/confirm`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(60_000),
    });

    if (!apiRes.ok) {
      const error = await apiRes.text();
      console.error("FastAPI confirmation error:", apiRes.status, error);
      const message = apiRes.status === 404
        ? "This confirmation expired or is no longer available. Ask the assistant to propose the event again."
        : "Could not complete the calendar confirmation. Please try again.";
      return NextResponse.json(
        { error: message },
        { status: apiRes.status },
      );
    }

    const data: ConfirmationResponseBody = await apiRes.json();
    return NextResponse.json(data);
  } catch (error) {
    console.error("assistant confirmation route error:", error);
    return NextResponse.json({ error: "Could not reach the assistant service" }, { status: 500 });
  }
}
