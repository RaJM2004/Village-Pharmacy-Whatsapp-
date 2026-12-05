import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { useAuth } from "@/context/AuthContext";

const registerSchema = z.object({
  full_name: z.string().min(2),
  email: z.string().email(),
  phone: z.string().min(8),
  password: z.string().min(8),
  pharmacy_name: z.string().min(2),
  drug_license_number: z.string().min(3),
  city: z.string().min(2),
  state: z.string().min(2),
});

type RegisterForm = z.infer<typeof registerSchema>;

export function RegisterPage() {
  const { register: registerUser } = useAuth();
  const navigate = useNavigate();
  const [error, setError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterForm>({ resolver: zodResolver(registerSchema) });

  const onSubmit = async (data: RegisterForm) => {
    setError(null);
    try {
      await registerUser({ ...data, role: "pharmacy_owner" });
      navigate("/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed");
    }
  };

  return (
    <div className="min-h-screen bg-cream flex items-center justify-center p-4">
      <div className="card-surface w-full max-w-lg p-6 sm:p-8">
        <h1 className="text-lg font-semibold text-ink">Onboard Your Pharmacy</h1>
        <p className="text-xs text-stone-500 mb-5">
          Create an isolated Village One pharmacy workspace with inventory, billing, and WhatsApp AI.
        </p>

        <form onSubmit={handleSubmit(onSubmit)} className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
          {error && (
            <div className="sm:col-span-2 rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-xs text-rose-700">
              {error}
            </div>
          )}

          <div>
            <label className="block text-xs font-medium mb-1">Owner Full Name</label>
            <input className="input-field" {...register("full_name")} />
            {errors.full_name && <p className="text-xs text-rose-600">{errors.full_name.message}</p>}
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Phone</label>
            <input className="input-field" placeholder="+919800000001" {...register("phone")} />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Email</label>
            <input type="email" className="input-field" {...register("email")} />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Password</label>
            <input type="password" className="input-field" {...register("password")} />
          </div>
          <div className="sm:col-span-2">
            <label className="block text-xs font-medium mb-1">Pharmacy Name</label>
            <input className="input-field" {...register("pharmacy_name")} />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Drug License No.</label>
            <input className="input-field" {...register("drug_license_number")} />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">City</label>
            <input className="input-field" {...register("city")} />
          </div>
          <div className="sm:col-span-2">
            <label className="block text-xs font-medium mb-1">State</label>
            <input className="input-field" {...register("state")} />
          </div>

          <button type="submit" disabled={isSubmitting} className="sm:col-span-2 btn-primary mt-2">
            {isSubmitting ? "Creating Workspace..." : "Create Pharmacy Workspace"}
          </button>
        </form>

        <p className="mt-4 text-center text-xs text-stone-500">
          Already registered?{" "}
          <Link to="/login" className="text-sage-700 font-medium hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
