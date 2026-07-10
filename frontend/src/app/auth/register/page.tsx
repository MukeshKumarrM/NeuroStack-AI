"use client";
import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { motion } from "framer-motion";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { Zap, Eye, EyeOff } from "lucide-react";
import { useAuthStore } from "@/lib/store";
import toast from "react-hot-toast";

const schema = z.object({
  full_name: z.string().min(2, "Enter your full name"),
  username: z.string().min(3, "Username must be at least 3 characters").regex(/^[a-z0-9_]+$/, "Lowercase letters, numbers, underscores only"),
  email: z.string().email("Enter a valid email"),
  password: z.string().min(8, "Password must be at least 8 characters"),
});
type FormData = z.infer<typeof schema>;

export default function RegisterPage() {
  const [showPass, setShowPass] = useState(false);
  const router = useRouter();
  const { register: authRegister, isLoading } = useAuthStore();
  const { register, handleSubmit, formState: { errors } } = useForm<FormData>({
    resolver: zodResolver(schema),
  });

  const onSubmit = async (data: FormData) => {
    try {
      await authRegister(data);
      toast.success("Account created! Welcome to NeuroStack.");
      router.push("/dashboard");
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || "Registration failed");
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-8 bg-background">
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className="w-full max-w-md"
      >
        <Link href="/" className="flex items-center gap-2 mb-10 justify-center">
          <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-brand-600 to-violet-500 flex items-center justify-center">
            <Zap className="w-4 h-4 text-white" />
          </div>
          <span className="font-bold">NeuroStack <span className="text-brand-500">AI</span></span>
        </Link>

        <div className="glass-card p-8">
          <h1 className="text-2xl font-black mb-2">Create your account</h1>
          <p className="text-muted-foreground text-sm mb-6">Free forever. No credit card required.</p>

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div>
              <label className="text-sm font-medium mb-1.5 block">Full Name</label>
              <input {...register("full_name")} placeholder="Aarav Kumar" className="input-field" />
              {errors.full_name && <p className="text-xs text-rose-500 mt-1">{errors.full_name.message}</p>}
            </div>
            <div>
              <label className="text-sm font-medium mb-1.5 block">Username</label>
              <input {...register("username")} placeholder="aarav_ml" className="input-field" />
              {errors.username && <p className="text-xs text-rose-500 mt-1">{errors.username.message}</p>}
            </div>
            <div>
              <label className="text-sm font-medium mb-1.5 block">Email</label>
              <input {...register("email")} type="email" placeholder="aarav@company.com" className="input-field" />
              {errors.email && <p className="text-xs text-rose-500 mt-1">{errors.email.message}</p>}
            </div>
            <div>
              <label className="text-sm font-medium mb-1.5 block">Password</label>
              <div className="relative">
                <input {...register("password")} type={showPass ? "text" : "password"} placeholder="Min 8 characters" className="input-field pr-10" />
                <button type="button" onClick={() => setShowPass(!showPass)} className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground">
                  {showPass ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
              {errors.password && <p className="text-xs text-rose-500 mt-1">{errors.password.message}</p>}
            </div>
            <button type="submit" disabled={isLoading} className="btn-primary w-full py-2.5 mt-2">
              {isLoading ? "Creating account..." : "Create free account"}
            </button>
          </form>

          <p className="text-center text-xs text-muted-foreground mt-4">
            By registering, you agree to our{" "}
            <a href="#" className="text-brand-500">Terms</a> and{" "}
            <a href="#" className="text-brand-500">Privacy Policy</a>.
          </p>

          <p className="text-center text-sm text-muted-foreground mt-4">
            Already have an account?{" "}
            <Link href="/auth/login" className="text-brand-500 font-medium">Sign in</Link>
          </p>
        </div>
      </motion.div>
    </div>
  );
}
