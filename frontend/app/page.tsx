"use client";

import dynamic from "next/dynamic";

const AuthenticatedApp = dynamic(
  () => import("@/components/AuthenticatedApp").then((module) => module.AuthenticatedApp),
  { ssr: false },
);

export default function Home() {
  return <AuthenticatedApp />;
}
