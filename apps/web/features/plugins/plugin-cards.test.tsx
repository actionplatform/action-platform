import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { PluginCards, type PluginCardData } from "./plugin-cards";

const savePluginOptions = vi.fn(async () => ({ ok: true as const, data: null }));
const testPluginConnection = vi.fn();
const connectionFixPrompt = vi.fn(async (slug: string) => ({ ok: true as const, data: `# Fix the ${slug} connection of acme\n` }));
vi.mock("./actions", () => ({
  savePluginOptions: (...args: unknown[]) => savePluginOptions(...(args as [])),
  testPluginConnection: (...args: unknown[]) => testPluginConnection(...args),
  connectionFixPrompt: (slug: string) => connectionFixPrompt(slug),
}));
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: vi.fn(), replace: vi.fn() }), usePathname: () => "/x", useSearchParams: () => new URLSearchParams() }));

const lambda: PluginCardData = {
  slug: "aws-lambda",
  name: "AWS Lambda",
  version: "0.3.4",
  description: "Deploy to AWS Lambda with SAM",
  error: null,
  options: [{ key: "role_arn", label: "AWS account", kind: "text", help: "", required: true, action_label: "Connect AWS", action_url: "https://console.aws.amazon.com/cloudformation/home#/stacks/quickcreate" }],
  values: {},
};

describe("PluginCards", () => {
  afterEach(cleanup);

  it("shows a required option as not configured until it has a value", () => {
    render(<PluginCards plugins={[lambda]} canManage />);
    expect(screen.getByText("Not configured")).toBeInTheDocument();
    cleanup();

    render(<PluginCards plugins={[{ ...lambda, values: { role_arn: "123456789012" } }]} canManage />);
    expect(screen.getByText("Configured")).toBeInTheDocument();
  });

  it("a stored secret counts as configured and is never put in the field", () => {
    const vault: PluginCardData = { ...lambda, slug: "vault", options: [{ key: "api_key", label: "API key", kind: "secret", help: "", required: true }], values: {}, secrets: ["api_key"] };
    render(<PluginCards plugins={[vault]} canManage />);
    expect(screen.getByText("Configured")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /configure/i }));
    const field = screen.getByLabelText("API key") as HTMLInputElement;
    expect(field.value).toBe("");
    expect(field.placeholder).toMatch(/Saved/);
    expect(screen.getByRole("button", { name: "Save" })).not.toBeDisabled();
  });

  it("a plugin without options is just installed, with no button", () => {
    render(<PluginCards plugins={[{ ...lambda, options: [] }]} canManage />);
    expect(screen.getByText("Installed")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /configure/i })).toBeNull();
  });

  it("saves the form through the action", async () => {
    render(<PluginCards plugins={[lambda]} canManage />);
    fireEvent.click(screen.getByRole("button", { name: /configure/i }));
    fireEvent.change(screen.getByLabelText("AWS account"), { target: { value: "123456789012" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => expect(savePluginOptions).toHaveBeenCalledWith("aws-lambda", { role_arn: "123456789012" }));
  });

  it("an option with an action copies its command and opens its page from a button", async () => {
    const open = vi.spyOn(window, "open").mockImplementation(() => null);
    const writeText = vi.fn(async () => undefined);
    Object.assign(navigator, { clipboard: { writeText } });
    const withCopy = { ...lambda, options: [{ ...lambda.options[0], action_copy: "aws cloudformation deploy" }] };
    render(<PluginCards plugins={[withCopy]} canManage />);
    fireEvent.click(screen.getByRole("button", { name: /configure/i }));
    fireEvent.click(screen.getByRole("button", { name: "Connect AWS" }));

    await waitFor(() => expect(open).toHaveBeenCalledWith("https://console.aws.amazon.com/cloudformation/home#/stacks/quickcreate", "_blank", "noopener,noreferrer"));
    expect(writeText).toHaveBeenCalledWith("aws cloudformation deploy");
    await waitFor(() => expect(screen.getByText(/Command copied/)).toBeInTheDocument());
  });

  it("an optional field shows the default the plugin falls back to", () => {
    const withDefault = { ...lambda, options: [{ key: "url", label: "Sentry URL", kind: "url", help: "", required: false, default: "https://sentry.io" }] };
    render(<PluginCards plugins={[withDefault]} canManage />);
    fireEvent.click(screen.getByRole("button", { name: /configure/i }));
    const field = screen.getByLabelText("Sentry URL (optional)") as HTMLInputElement;
    expect(field.value).toBe("");
    expect(field.placeholder).toBe("https://sentry.io");
  });

  it("a plugin that failed to load says why", () => {
    render(<PluginCards plugins={[{ ...lambda, error: "ImportError: boto3" }]} canManage />);
    expect(screen.getByText("Failed to load")).toBeInTheDocument();
    expect(screen.getByText("ImportError: boto3")).toBeInTheDocument();
  });

  const configuredLambda: PluginCardData = { ...lambda, values: { role_arn: "123456789012" }, checks: true };
  const fresh = new Date(Date.now() - 5 * 60_000).toISOString();

  it("a target that can be checked is not green until the check says connected", () => {
    render(<PluginCards plugins={[configuredLambda]} canManage />);
    expect(screen.getByText("Not tested yet")).toBeInTheDocument();
    expect(screen.queryByText("Configured")).toBeNull();
    cleanup();

    const check = { status: "connected", detail: "ok", facts: {}, checked_at: fresh };
    render(<PluginCards plugins={[{ ...configuredLambda, check }]} canManage />);
    expect(screen.getByText("Connected · checked 5 min ago")).toBeInTheDocument();
  });

  it("an unauthorized AWS role says so and shows the organization's trust condition to copy", () => {
    const check = { status: "unauthorized", detail: "AccessDenied", facts: {}, checked_at: fresh };
    render(<PluginCards plugins={[{ ...configuredLambda, check }]} canManage organization="acme" issuerHost="platform.example.com" />);
    expect(screen.getByText("Not authorized for this organization")).toBeInTheDocument();
    expect(screen.getByText("AccessDenied")).toBeInTheDocument();
    const condition = screen.getByText(/platform\.example\.com:sub/);
    expect(condition.textContent).toContain('"org:acme:*"');
    expect(condition.textContent).toContain('"ap-acme-*"');
    expect(screen.getByRole("button", { name: "Copy condition" })).toBeInTheDocument();
  });

  it("an error shows the reason and a plugin without checks keeps saying Configured", () => {
    const check = { status: "error", detail: "dokploy unreachable", facts: {}, checked_at: fresh };
    render(<PluginCards plugins={[{ ...configuredLambda, check }]} canManage />);
    expect(screen.getByText("Error")).toBeInTheDocument();
    expect(screen.getByText("dokploy unreachable")).toBeInTheDocument();
    cleanup();

    render(<PluginCards plugins={[{ ...lambda, values: { role_arn: "1" } }]} canManage />);
    expect(screen.getByText("Configured")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Test" })).toBeNull();
  });

  it("a card not authorized or in error offers the fix prompt of its connection", async () => {
    const check = { status: "unauthorized", detail: "AccessDenied", facts: {}, checked_at: fresh };
    render(<PluginCards plugins={[{ ...configuredLambda, check }]} canManage organization="acme" />);
    fireEvent.click(screen.getByRole("button", { name: "Copy prompt" }));

    await waitFor(() => expect(connectionFixPrompt).toHaveBeenCalledWith("aws-lambda"));
    expect(await screen.findByLabelText("Prompt preview")).toHaveTextContent("# Fix the aws-lambda connection of acme");
    cleanup();

    render(<PluginCards plugins={[{ ...configuredLambda, check: { ...check, status: "error" } }]} canManage />);
    expect(screen.getByRole("button", { name: "Copy prompt" })).toBeInTheDocument();
  });

  it("a connected or untested card has no fix prompt", () => {
    render(<PluginCards plugins={[{ ...configuredLambda, check: { status: "connected", detail: "", facts: {}, checked_at: fresh } }]} canManage />);
    expect(screen.queryByRole("button", { name: "Copy prompt" })).toBeNull();
    cleanup();

    render(<PluginCards plugins={[configuredLambda]} canManage />);
    expect(screen.queryByRole("button", { name: "Copy prompt" })).toBeNull();
  });

  it("Test asks for a new check and shows its answer", async () => {
    testPluginConnection.mockResolvedValue({ ok: true, data: { status: "connected", detail: "ok", facts: { version: "v0.26.1", projects: "3" }, checked_at: new Date().toISOString() } });
    render(<PluginCards plugins={[configuredLambda]} canManage />);
    fireEvent.click(screen.getByRole("button", { name: "Test" }));

    await waitFor(() => expect(testPluginConnection).toHaveBeenCalledWith("aws-lambda"));
    expect(await screen.findByText(/^Connected · checked/)).toBeInTheDocument();
    expect(screen.getByText("v0.26.1 · 3 projects")).toBeInTheDocument();
  });

  it("a failed Test says why and keeps the old state", async () => {
    testPluginConnection.mockResolvedValue({ ok: false, error: "The platform took too long" });
    render(<PluginCards plugins={[configuredLambda]} canManage />);
    fireEvent.click(screen.getByRole("button", { name: "Test" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("took too long");
  });

  it("a member who cannot manage sees the status but no Test button", () => {
    const check = { status: "connected", detail: "", facts: {}, checked_at: fresh };
    render(<PluginCards plugins={[{ ...configuredLambda, check }]} canManage={false} />);
    expect(screen.getByText(/^Connected/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Test" })).toBeNull();
  });

  it("the connection's own warning is shown on a connected card", () => {
    const check = { status: "connected", detail: "", facts: { warning: "the key travels unencrypted over plain http" }, checked_at: fresh };
    render(<PluginCards plugins={[{ ...configuredLambda, check }]} canManage />);
    expect(screen.getByText(/travels unencrypted/)).toBeInTheDocument();
  });

  it("says an update is available only when the index has a newer version", () => {
    render(<PluginCards plugins={[{ ...lambda, version: "1.3.1", latest: "1.5.1", update_available: true }]} canManage />);
    expect(screen.getByText("Update available · v1.5.1")).toBeInTheDocument();
    cleanup();

    render(<PluginCards plugins={[{ ...lambda, version: "1.5.1", latest: "1.5.1", update_available: false }]} canManage />);
    expect(screen.queryByText(/Update available/)).toBeNull();
  });

  const dokploy: PluginCardData = {
    slug: "dokploy",
    name: "Dokploy",
    version: "0.7.0",
    description: "",
    error: null,
    options: [
      { key: "url", label: "Dokploy URL", kind: "url", help: "", required: true },
      { key: "api_key", label: "API key", kind: "secret", help: "", required: true, action_label: "Generate key in Dokploy", action_url: "{url}/dashboard/settings/profile" },
    ],
    values: {},
  };

  it("Generate key opens the API keys page of the URL typed in the form", () => {
    const open = vi.spyOn(window, "open").mockImplementation(() => null);
    render(<PluginCards plugins={[dokploy]} canManage />);
    fireEvent.click(screen.getByRole("button", { name: /configure/i }));
    const generate = screen.getByRole("button", { name: "Generate key in Dokploy" });
    expect(generate).toBeDisabled();

    fireEvent.change(screen.getByLabelText("Dokploy URL"), { target: { value: "https://deploy.acme.dev/" } });
    expect(generate).not.toBeDisabled();
    fireEvent.click(generate);

    expect(open).toHaveBeenCalledWith("https://deploy.acme.dev/dashboard/settings/profile", "_blank", "noopener,noreferrer");
    open.mockRestore();
  });

  it("warns on a plain http URL and on an IP with a port, not on an https domain", () => {
    render(<PluginCards plugins={[dokploy]} canManage />);
    fireEvent.click(screen.getByRole("button", { name: /configure/i }));
    const url = screen.getByLabelText("Dokploy URL");

    fireEvent.change(url, { target: { value: "http://177.7.40.226:3000" } });
    expect(screen.getByText(/unencrypted/)).toBeInTheDocument();

    fireEvent.change(url, { target: { value: "https://177.7.40.226:3000" } });
    expect(screen.getByText(/IP address with a port/)).toBeInTheDocument();

    fireEvent.change(url, { target: { value: "https://deploy.acme.dev" } });
    expect(screen.queryByText(/unencrypted|IP address/)).toBeNull();
  });
});

describe("PluginCards with its own actions", () => {
  afterEach(cleanup);

  const ssm: PluginCardData = {
    ...lambda,
    slug: "aws-ssm",
    name: "AWS SSM Parameter Store",
    options: [{ key: "role", label: "Role ARN", kind: "text", help: "", required: true }],
    values: { role: "arn:aws:iam::123456789012:role/x" },
    checks: true,
  };

  it("saves and tests through the actions it was given and shows each check step", async () => {
    const save = vi.fn(async () => ({ ok: true as const, data: null }));
    const steps = [
      { step: "assume role", ok: true },
      { step: "write", ok: true },
      { step: "read", ok: true },
      { step: "delete", ok: false },
    ];
    const test = vi.fn(async () => ({ ok: true as const, data: { status: "error", detail: "delete refused", facts: {}, checked_at: null, steps } }));
    render(<PluginCards plugins={[ssm]} canManage actions={{ save, test }} />);

    fireEvent.click(screen.getByRole("button", { name: /test/i }));

    await waitFor(() => expect(test).toHaveBeenCalledWith("aws-ssm"));
    const list = await screen.findByRole("list", { name: "Check steps" });
    expect(list.querySelectorAll("li")).toHaveLength(4);
    expect(screen.getByText("delete refused")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /prompt/i })).toBeNull();
    expect(testPluginConnection).not.toHaveBeenCalledWith("aws-ssm");

    fireEvent.click(screen.getByRole("button", { name: /configure/i }));
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => expect(save).toHaveBeenCalledWith("aws-ssm", { role: "arn:aws:iam::123456789012:role/x" }));
  });
});
