"use client";
// Only resolved in the disposable copy. Never compiled into the shipped app.
import type { ReactNode } from "react";

const auth = {
  isLoaded: true, isSignedIn: true, userId: "user_test_caregiver",
  sessionId: "synthetic", getToken: async () => "synthetic-caregiver",
};
export const useAuth = () => auth;
export const useUser = () => ({ user: { primaryEmailAddress: { emailAddress: "synthetic@example.invalid" } } });
export const useClerk = () => ({ signOut: async (_options: unknown) => {} });
export const ClerkProvider = ({ children }: { children: ReactNode; localization?: unknown; appearance?: unknown }) => children;
export const SignIn = (_props: Record<string, unknown>) => null;
export const SignUp = SignIn;
