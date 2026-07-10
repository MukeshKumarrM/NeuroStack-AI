"use client";
import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { motion } from "framer-motion";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { Zap, Eye, EyeOff, Github, Mail } from "lucide-react";
import { useAuthStore } from "@/lib/store";
import toast from "react-hot-toast";

const schema = z.object({
  email: z.string().email("Enter a valid email"),
  password: z.string().min(6, "Password must be at least 6 characters"),
});
type FormData = z.infer<typeof schema>;

export default function LoginPage() {
  const [showPass, setShowPass] = useState(false);
  const router = useRouter();
  const { login, isLoading } = useAuthStore();
  const { register, handleSubmit, formState: { errors } } = useForm<FormData>({
    resolver: zodResolver(schema),
  });

  const onSubmit = async (data: FormData) => {
    try {
      await login(data.email, data.password);
      toast.success("Welcome back!");
      router.push("/dashboard");
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || "Login failed");
    }
  };

  return (
    <div className="min-h-screen flex">
      {/* Left — form */}
      <div className="flex-1 flex items-center justify-center p-8">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="w-full max-w-md"
        >
          <Link href="/" className="flex items-center gap-2 mb-10">
            <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-brand-600 to-violet-500 flex items-center justify-center">
              <Zap className="w-4 h-4 text-white" />
            </div>
            <span className="font-bold">NeuroStack <span className="text-brand-500">AI</span></span>
          </Link>

          <h1 className="text-3xl font-black mb-2">Welcome back</h1>
          <p className="text-muted-foreground mb-8">Sign in to your workspace</p>

          <div className="space-y-3 mb-6">
            <button
              type="button"
              onClick={() => window.location.href = `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}/api/auth/oauth/github`}
              className="btn-secondary w-full flex items-center justify-center gap-3 py-2.5">
              <Github className="w-4 h-4" />
              Continue with GitHub
            </button>
            <button
              type="button"
              onClick={() => window.location.href = `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}/api/auth/oauth/google`}
              className="btn-secondary w-full flex items-center justify-center gap-3 py-2.5">
              <Mail className="w-4 h-4" />
              Continue with Google
            </button>
          </div>

          <div className="flex items-center gap-3 my-6">
            <div className="flex-1 h-px bg-border" />
            <span className="text-xs text-muted-foreground">or</span>
            <div className="flex-1 h-px bg-border" />
          </div>

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div>
              <label className="text-sm font-medium mb-1.5 block">Email</label>
              <input
                {...register("email")}
                type="email"
                placeholder="you@company.com"
                className="input-field"
              />
              {errors.email && <p className="text-xs text-rose-500 mt-1">{errors.email.message}</p>}
            </div>

            <div>
              <div className="flex justify-between mb-1.5">
                <label className="text-sm font-medium">Password</label>
                <Link href="/auth/forgot-password" className="text-xs text-brand-500 hover:text-brand-600">
                  Forgot password?
                </Link>
              </div>
              <div className="relative">
                <input
                  {...register("password")}
                  type={showPass ? "text" : "password"}
                  placeholder="••••••••"
                  className="input-field pr-10"
                />
                <button
                  type="button"
                  onClick={() => setShowPass(!showPass)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                >
                  {showPass ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
              {errors.password && <p className="text-xs text-rose-500 mt-1">{errors.password.message}</p>}
            </div>

            <button type="submit" disabled={isLoading} className="btn-primary w-full py-2.5">
              {isLoading ? "Signing in..." : "Sign in"}
            </button>
          </form>

          <p className="text-center text-sm text-muted-foreground mt-6">
            Don't have an account?{" "}
            <Link href="/auth/register" className="text-brand-500 hover:text-brand-600 font-medium">
              Create one free
            </Link>
          </p>
        </motion.div>
      </div>

      {/* Right — visual */}
      <div className="hidden lg:flex flex-1 bg-gradient-to-br from-brand-950 to-violet-950 relative overflow-hidden items-center justify-center p-12">
        <div className="absolute inset-0 bg-grid opacity-20" />
        <div className="absolute top-1/4 left-1/4 w-64 h-64 bg-brand-500/20 rounded-full blur-3xl" />
        <div className="absolute bottom-1/4 right-1/4 w-48 h-48 bg-violet-500/20 rounded-full blur-3xl" />
        <div className="relative text-center text-white max-w-md">
          <h2 className="text-3xl font-black mb-4">Your AI command center</h2>
          <p className="text-white/60 text-sm leading-relaxed mb-8">
            Train models 10x faster. Deploy in seconds. Monitor 24/7. Everything your team needs, nothing it doesn't.
          </p>
          <div className="grid grid-cols-2 gap-3">
            {["50+ Algorithms", "Real-time Training", "One-click Deploy", "Model Monitoring"].map((f) => (
              <div key={f} className="bg-white/5 border border-white/10 rounded-xl px-4 py-3 text-sm font-medium">
                {f}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
