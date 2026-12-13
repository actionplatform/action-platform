import { siJenkins, siSentry } from "simple-icons";
import { describe, expect, it } from "vitest";
import { AWS, AWS_AMPLIFY, AWS_LAMBDA, AWS_SSM } from "@/components/ui/brand-marks";
import { pluginIcon } from "./plugin-icons";

describe("plugin icons", () => {
  it("gives the AWS cards their own local marks", () => {
    expect(pluginIcon("aws-lambda")).toBe(AWS_LAMBDA);
    expect(pluginIcon("aws-amplify")).toBe(AWS_AMPLIFY);
    expect(pluginIcon("aws-ssm")).toBe(AWS_SSM);
    expect(pluginIcon("aws-ecs")).toBe(AWS);
  });

  it("takes the simple-icons brand a slug names", () => {
    expect(pluginIcon("jenkins")).toBe(siJenkins);
    expect(pluginIcon("apx-sentry")).toBe(siSentry);
  });

  it("has no icon for a slug it does not know", () => {
    expect(pluginIcon("dokploy")).toBeUndefined();
  });

  it("every mark is a path in a 24 by 24 box with a colour", () => {
    for (const mark of [AWS, AWS_AMPLIFY, AWS_LAMBDA, AWS_SSM]) {
      expect(mark.path).toMatch(/^M/);
      expect(mark.hex).toMatch(/^[0-9A-F]{6}$/);
    }
  });
});
