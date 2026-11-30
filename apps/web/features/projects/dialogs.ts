"use client";

import dynamic from "next/dynamic";

export const MoveAppDialog = dynamic(() => import("./move-app-dialog").then((m) => m.MoveAppDialog), { ssr: false });

export const DeleteAppDialog = dynamic(() => import("./delete-app-dialog").then((m) => m.DeleteAppDialog), { ssr: false });
