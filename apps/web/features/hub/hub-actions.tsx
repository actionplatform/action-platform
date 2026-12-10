import Link from "next/link";
import { Button } from "@/components/ui/button";

export function HubActions() {
  return (
    <>
      <Link href="/hub/lint"><Button variant="outline">Lint a folder</Button></Link>
      <Link href="/hub/publish"><Button>Publish</Button></Link>
    </>
  );
}

export function PublishVersionButton({ item }: { item: { id: string } }) {
  return <Link href={`/hub/${item.id}/publish`}><Button>Publish version</Button></Link>;
}
