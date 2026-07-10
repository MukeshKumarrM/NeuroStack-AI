"use client";
import { useEffect, Suspense } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useAuthStore } from "@/lib/store";
import api from "@/lib/api";
import { Loader2 } from "lucide-react";

function OAuthCallback() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { fetchMe } = useAuthStore();

  useEffect(() => {
    const access_token = searchParams.get("access_token");
    const refresh_token = searchParams.get("refresh_token");
    const error = searchParams.get("error");

    if (error) {
      router.replace(`/auth/login?error=${encodeURIComponent(error)}`);
      return;
    }

    if (access_token && refresh_token) {
      localStorage.setItem("ns_access_token", access_token);
      localStorage.setItem("ns_refresh_token", refresh_token);
      fetchMe().then(() => router.replace("/dashboard"));
    } else {
      router.replace("/auth/login?error=oauth_failed");
    }
  }, []);

  return (
    <div className="min-h-screen flex items-center justify-center">
      <div className="text-center space-y-4">
        <div className="w-12 h-12 bg-brand-500/20 rounded-2xl flex items-center justify-center mx-auto">
          <Loader2 className="w-6 h-6 text-brand-500 animate-spin" />
        </div>
        <h2 className="text-lg font-semibold">Completing sign in...</h2>
        <p className="text-sm text-muted-foreground">You'll be redirected shortly.</p>
      </div>
    </div>
  );
}

export default function OAuthCallbackPage() {
  return (
    <Suspense fallback={
      <div className="min-h-screen flex items-center justify-center">
        <Loader2 className="w-6 h-6 animate-spin" />
      </div>
    }>
      <OAuthCallback />
    </Suspense>
  );
}
