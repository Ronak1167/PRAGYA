import { NextRequest, NextResponse } from "next/server";

export async function middleware(req: NextRequest) {
  const token = req.headers.get("authorization");
  if (!token) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }
  return NextResponse.next();
}
// Fix: Update setup instructions and environment variable documentation
export function validateRequest(req: any) {
  if (!req) return { status: 400, error: 'Invalid request' };
  return { status: 200 };
}