import { Panel, PanelHeader } from "@/components/ui/panel";
import { PluginCards } from "@/features/plugins";
import { saveSecretConnection, testSecretConnection } from "@/features/secrets/actions";
import { secretConnectionCards } from "@/features/secrets/load";

export const dynamic = "force-dynamic";

const ACTIONS = { save: saveSecretConnection, test: testSecretConnection };

export default async function SecretsPage() {
  const { plugins, canManage } = await secretConnectionCards();

  return (
    <>
      <p className="mb-5 text-sm text-secondary">Where the apps&apos; secret values live. The platform keeps only the names; each value is written straight to the default connection and read back from it at runtime.</p>
      <Panel>
        <PanelHeader title="Backends" description="Each backend is built into the platform or comes from a plugin; connect its account in its options and check it." />
        <div className="p-4">
          {plugins.length === 0 ? <p className="text-sm text-secondary">No secret backend is installed.</p> : <PluginCards plugins={plugins} canManage={canManage} actions={ACTIONS} />}
        </div>
      </Panel>
    </>
  );
}
