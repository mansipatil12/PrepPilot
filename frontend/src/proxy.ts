import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

const SESSION_COOKIE = "aso_session";

/**
 * Optimistic check only: bounce visitors with no session cookie away from app pages before
 * rendering. The backend still validates the session on every API call, and the app layout
 * redirects to /login if that validation fails (e.g. an expired cookie).
 */
export function proxy(request: NextRequest) {
  if (!request.cookies.has(SESSION_COOKIE)) {
    return NextResponse.redirect(new URL("/login", request.url));
  }
  return NextResponse.next();
}

export const config = {
  matcher: [
    "/dashboard/:path*",
    "/onboarding/:path*",
    "/planner/:path*",
    "/syllabus/:path*",
    "/assessments/:path*",
    "/mistakes/:path*",
    "/revision/:path*",
    "/resources/:path*",
    "/learn/:path*",
    "/materials/:path*",
    "/ask/:path*",
    "/handwritten/:path*",
    "/rescue/:path*",
    "/mock-tests/:path*",
    "/past-papers/:path*",
    "/weekly/:path*",
    "/analytics/:path*",
    "/model-lab/:path*",
    "/exams/:path*",
    "/settings/:path*",
    "/account/:path*",
  ],
};
