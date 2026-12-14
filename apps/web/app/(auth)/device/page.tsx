import { requireSession } from "@/lib/session";
import { DeviceApprove } from "./approve";

export default async function DevicePage() {
  await requireSession();

  return <DeviceApprove />;
}
